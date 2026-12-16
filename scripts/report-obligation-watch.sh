#!/usr/bin/env bash
# report-obligation-watch.sh - report-obligation watch (generalized).
#
# A host registers EVERY promised report in an obligations registry
# (JSON array): final reports, read-backs, verification results and
# follow-ups. Each entry carries a mandatory deadline:
#   {"session_id": "unit-...", "label": "...", "launched_at": <epoch|ISO>,
#    "deadline": <epoch|ISO>, "reported": false}
#
# This watch emits a wake decision REPEATEDLY (every poll) until the host
# acknowledges by setting reported=true, when:
#   - an obligated session reaches a terminal result in the mirror
#   - an obligation's deadline passes, whether or not any prerequisite
#     event (e.g. a unit closing) was ever observed
#   - an obligated session never appears in the mirror (launch did not land)
#   - the mirror goes stale while an obligated session is unreported
#   - a unit closed in the mirror but was never registered (registration gap)
# One-shot wakes can be lost; an unacknowledged obligation must not go silent.
# Detection is script-only; no LLM polling.
#
# Configuration is entirely through environment variables / a config file:
#   OBLIGATIONS_FILE   path to the registry JSON (required)
#   MIRROR_DIR         directory holding sessions.json and units/ (required)
#   PULL_OK_FILE       optional: mtime file written by the mirror puller on
#                      success; primary staleness signal when present
#   REGISTRY_START_EPOCH  only count registration gaps for units launched
#                      at/after this epoch (default 0)
#   DEFAULT_DEADLINE_SECS fallback deadline = launched_at + this (default 86400)
#   LAUNCH_LANDING_SECS   grace before "launch not landing" fires (default 600)
#   MIRROR_STALE_SECS     staleness threshold for the mirror (default 1800)
#   SESSION_ID_PATTERN    regex extracting the mirror key from a full unit
#                      id (default: ([A-Za-z0-9_-]+))
#   UNITS_GLOB            glob, relative to MIRROR_DIR, of unit directories
#                      (default: units/*)
#   WATCH_CONFIG          optional file with KEY=VALUE lines for the above
#
# Output: one line on stdout -
#   WATCH_RESULT:{"decision":"wake"|"silent","reason":"...","payload":{...}}
# The calling framework (cron, a hook runner, a supervisor loop) decides
# how to deliver the wake; this script only detects.
set -euo pipefail
if [ -n "${WATCH_CONFIG:-}" ] && [ -f "$WATCH_CONFIG" ]; then
  set -a; . "$WATCH_CONFIG"; set +a
fi
: "${OBLIGATIONS_FILE:?set OBLIGATIONS_FILE to the obligations registry JSON}"
: "${MIRROR_DIR:?set MIRROR_DIR to the mirror directory}"
export OBLIGATIONS_FILE MIRROR_DIR

python3 - <<'PYEOF'
import glob, json, os, re, time
from datetime import datetime

reg_path = os.environ["OBLIGATIONS_FILE"]
data = os.environ["MIRROR_DIR"]
now = time.time()

TERMINAL = ("pass", "fail", "recovered", "denied")
REG_START_EPOCH = int(os.environ.get("REGISTRY_START_EPOCH", "0"))
DEFAULT_DEADLINE_SECS = int(os.environ.get("DEFAULT_DEADLINE_SECS", "86400"))
LAUNCH_LANDING_SECS = int(os.environ.get("LAUNCH_LANDING_SECS", "600"))
MIRROR_STALE_SECS = int(os.environ.get("MIRROR_STALE_SECS", "1800"))
ID_PATTERN = os.environ.get("SESSION_ID_PATTERN", r"([A-Za-z0-9_-]+)")
UNITS_GLOB = os.environ.get("UNITS_GLOB", "units/*")


def parse_ts(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return datetime.fromisoformat(v.replace("Z", "+00:00")).timestamp()
        except Exception:
            return None
    return None


def core(sid):
    """Normalize a full unit id to the sessions.json key form using the
    configured pattern; ids that do not match are used as-is."""
    if not sid:
        return None
    m = re.search(ID_PATTERN, sid)
    return m.group(1) if m else sid


try:
    obligations = json.load(open(reg_path))
except Exception as e:
    print(f'WATCH_RESULT:{{"decision":"wake","reason":"obligations registry unreadable: {e}","payload":{{"kind":"obligation_registry_broken"}}}}')
    raise SystemExit

sessions = {}
try:
    sessions = json.load(open(os.path.join(data, "sessions.json"))).get("sessions", {})
except Exception:
    sessions = {}

mirror_mtime = 0
for root, _dirs, files in os.walk(data):
    for f in files:
        try:
            mt = os.path.getmtime(os.path.join(root, f))
            if mt > mirror_mtime:
                mirror_mtime = mt
        except OSError:
            pass

# The puller's own success record is the primary staleness signal:
# content mtimes alone cannot distinguish a broken pull path from a
# quiet-but-healthy mirror. Content mtime is an auxiliary confirmation,
# consulted only when the pull record is also old; when the record is
# absent, fall back to the content-mtime judgment alone.
pull_ok_path = os.environ.get("PULL_OK_FILE") or os.path.join(
    os.path.dirname(data.rstrip("/")), ".last-pull-ok")
try:
    pull_ok_mtime = os.path.getmtime(pull_ok_path)
except OSError:
    pull_ok_mtime = None

fires = []
pending = [o for o in obligations if not o.get("reported")]
for o in pending:
    sid_raw = o.get("session_id")
    c = core(sid_raw)
    s = sessions.get(c) if c else None
    launched = parse_ts(o.get("launched_at"))
    deadline = parse_ts(o.get("deadline"))
    if deadline is None and launched is not None:
        deadline = launched + DEFAULT_DEADLINE_SECS
    label = o.get("label", "")
    if s is not None and s.get("last_result") in TERMINAL:
        fires.append({"kind": "closed_unreported", "session_id": sid_raw or c,
                      "label": label, "result": s["last_result"]})
    elif deadline is not None and now > deadline:
        # Deadline rule: fires even when the prerequisite event was never
        # observed. A promise is due at its deadline, period.
        fires.append({"kind": "deadline_passed_unreported", "session_id": sid_raw or c,
                      "label": label, "overdue_secs": int(now - deadline)})
    elif s is None and sid_raw and launched is not None and now - launched > LAUNCH_LANDING_SECS:
        fires.append({"kind": "launch_not_landing", "session_id": sid_raw,
                      "label": label, "waited_secs": int(now - launched)})
    elif s is not None and mirror_mtime and now - mirror_mtime > MIRROR_STALE_SECS \
            and (pull_ok_mtime is None or now - pull_ok_mtime > MIRROR_STALE_SECS):
        fires.append({"kind": "mirror_stale_unreported", "session_id": sid_raw or c,
                      "label": label, "mirror_age_secs": int(now - mirror_mtime),
                      "pull_age_secs": (int(now - pull_ok_mtime)
                                        if pull_ok_mtime is not None else None)})

# Registration-gap check: units that closed in the mirror but were never
# registered as obligations. Unregistered closures are exactly how
# promised reports vanish.
regcores = {core(o.get("session_id")) for o in obligations if o.get("session_id")}
gap = []
for ud in glob.glob(os.path.join(data, UNITS_GLOB)):
    base = os.path.basename(ud)
    m = re.search(ID_PATTERN, base)
    if not m:
        continue
    c = m.group(1)
    epoch_m = re.search(r"-(\d{9,})-", base)
    epoch = int(epoch_m.group(1)) if epoch_m else 0
    if epoch < REG_START_EPOCH or c in regcores:
        continue
    s = sessions.get(c)
    if s and s.get("last_result") in TERMINAL:
        gap.append({"session_id": c, "result": s["last_result"], "launched_epoch": epoch})
if gap:
    fires.append({"kind": "unregistered_closed_units", "count": len(gap), "units": gap})

if fires:
    payload = json.dumps({"kind": "report_obligation", "fires": fires}, ensure_ascii=False)
    parts = []
    for f in fires:
        if f["kind"] == "unregistered_closed_units":
            parts.append(f"unregistered_closed_units:{f['count']}")
        else:
            parts.append(f"{f['kind']}:{f.get('session_id') or f.get('label', '')}")
    reason = "; ".join(parts)
    print(f'WATCH_RESULT:{{"decision":"wake","reason":{json.dumps(reason)},"payload":{payload}}}')
elif pending:
    print('WATCH_RESULT:{"decision":"silent","reason":"obligations pending but nothing due","payload":{}}')
else:
    print('WATCH_RESULT:{"decision":"silent","reason":"no unreported obligations","payload":{}}')
PYEOF
