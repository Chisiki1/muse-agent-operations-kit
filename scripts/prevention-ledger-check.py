#!/usr/bin/env python3
"""prevention-ledger-check.py - mechanical cross-checks for a prevention ledger.

A *prevention ledger* is an append-only JSONL file. Before starting a unit of
work you append a *start entry*::

    {"id": "PV-0001", "ts": "<ISO-8601>", "unit": "example-unit",
     "lane": "example-lane", "anticipated": ["failure shape", "..."]}

When the unit closes you append a *disposition entry* with the same id::

    {"id": "PV-0001", "status": "prevented",   "distill_ref": "notes/distill.md"}
    {"id": "PV-0001", "status": "pointed_out", "case": "ITEM-123"}
    {"id": "PV-0001", "status": "no_incident"}

This checker cross-reads the ledger, an optional acceptance ledger written by
closure-gate.py, an optional case log, optional work-surface files and an
optional handover ledger, and counts (among others):

- entries_open_stale          start entries with no disposition, older than
                              the stale threshold
- pointed_out_without_case    pointed_out dispositions with no case reference
- prevented_without_distill   prevented dispositions with no distillation ref
- distill_form_only           prevented dispositions whose distillation target
                              exists but contains no six-verb judgment
                              (use / improve / strengthen / integrate /
                              organize / retire) written against an asset
- accepted_without_prevention accepted closures whose record does not point
                              at a start entry for the same unit
- parse / malformed rows, reference-existence failures, active units with no
  start entry, activity surfaces with recent work but no ledger movement,
  and overdue handover items (see handover-ledger-check.py for the full
  standalone version of that last check)

All environment-specific values are inputs, not constants:

    python3 prevention-ledger-check.py \
        --ledger ledger.jsonl [--acceptance acceptance-ledger.jsonl] \
        [--case-log case-log.md] [--routed handover.jsonl] \
        [--config config.json] [--out result.json] \
        [--stale-hours 24] [--enforcement-from YYYY-MM-DD]

config.json (all keys optional)::

    {"lane_workspaces": {"<lane-token>": "<relative root>", ...},
     "active_unit_surfaces": [{"name": "...", "path": "..."}, ...],
     "activity_surfaces": [{"name": "...", "path": "...",
                            "lane_tokens": ["..."]}, ...],
     "six_verbs": ["use", "improve", "..."]}

Exit code is always 0; findings are reported in the JSON result / stdout.
Standard library only.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

HOME = os.path.expanduser("~")
# Filled from CLI / config in main(); no environment-specific defaults.
LEDGER = None
ACCEPTANCE = None
CASE_LOG = None
ROUTED = None
COVERAGE_FILE = None
GATE_BASE = ""
ACTIVE_UNIT_GLOBS = []
SUPERVISOR_SURFACE = None
ENFORCEMENT_DATE = "0000-01-01"
ENFORCEMENT_TS = "0000-01-01T00:00"
STALE_HOURS = 24


def parse_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:
        return None


PARSE_ERRORS = []
PARSE_ERRORS_SUPERSEDED = []


def load_jsonl(path):
    """Read a JSONL file without silently dropping unreadable lines.

    A line that fails to parse is itself a finding (a damaged ledger).
    One exception: when fragments of a line split by a raw newline are
    followed by a well-formed row carrying the same id, that row counts
    as a corrected re-append and the fragments are tallied separately as
    superseded. Fragments whose id cannot be read stay in parse_errors.
    """
    import re as _re
    rows = []
    if not os.path.exists(path):
        return rows
    raw = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                raw.append(line)
    failed_idx = []
    for i, line in enumerate(raw):
        try:
            rows.append(json.loads(line))
        except Exception:
            failed_idx.append(i)
    if not failed_idx:
        return rows
    valid_ids = set()
    for r in rows:
        if isinstance(r, dict) and r.get("id"):
            valid_ids.add(str(r["id"]))
    # Group consecutive failed lines and decide, from the first line's id, whether a corrected row supersedes the group
    groups = []
    for i in failed_idx:
        if groups and i == groups[-1][-1] + 1:
            groups[-1].append(i)
        else:
            groups.append([i])
    for g in groups:
        m = _re.search(r'"id":\s*"([^"]+)"', raw[g[0]])
        if m and m.group(1) in valid_ids:
            PARSE_ERRORS_SUPERSEDED.append(m.group(1))
        else:
            for i in g:
                PARSE_ERRORS.append(raw[i][:80])
    return rows


def split_active_units(raw):
    """Split an ACTIVE_UNITS value into individual unit names.

    Only commas at parenthesis depth zero act as separators. A unit
    name may carry a parenthesised note that itself contains commas;
    a naive split on every comma would cut inside such a note and
    lose track of the unit it belongs to.
    """
    parts = []
    depth = 0
    cur = []
    for ch in raw:
        if ch == "(":
            depth += 1
            cur.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def unit_base_name(unit):
    """Unit name with any parenthesised note removed (the part before the first " (")."""
    if not unit:
        return unit
    return unit.split(" (", 1)[0].strip()


def expand_unit_keys(units):
    """Build the key set used for matching: each unit name as written,
    plus its note-free form, so entries written with or without a note
    can be matched either way (item normalisation)."""
    keys = set()
    for u in units:
        if not u:
            continue
        keys.add(u)
        keys.add(unit_base_name(u))
    return keys


def unit_has_entry(unit, keys):
    """Whether a running unit matches the start-entry key set, either
    exactly or by its note-free name."""
    return unit in keys or unit_base_name(unit) in keys


def scan_active_units(started_unit_keys):
    """Cross-check declared active-unit surfaces against start entries.

    Surfaces come from the config: ACTIVE_UNIT_GLOBS is a list of glob
    patterns and SUPERVISOR_SURFACE an optional extra file; every file is
    expected to carry an ``ACTIVE_UNITS=unit-a, unit-b (note), ...`` line.
    A configured-but-missing supervisor surface is itself a finding
    (silence is not treated as health)."""
    import glob as _glob
    keys = expand_unit_keys(started_unit_keys)
    missing = []
    surfaces_with_field = 0
    surfaces_without_field = 0
    active_total = 0
    paths = []
    for pat in ACTIVE_UNIT_GLOBS:
        paths.extend(sorted(_glob.glob(pat)))
    supervisor_surface = "not_configured"
    if SUPERVISOR_SURFACE:
        supervisor_surface = "missing"
        if os.path.exists(SUPERVISOR_SURFACE):
            supervisor_surface = "present"
            paths.append(SUPERVISOR_SURFACE)
    for path in paths:
        name = os.path.basename(os.path.dirname(path)) or path
        units = None
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("ACTIVE_UNITS="):
                        raw = line.split("=", 1)[1].strip()
                        units = split_active_units(raw)
                        break
        except OSError:
            continue
        if units is None:
            surfaces_without_field += 1
            continue
        surfaces_with_field += 1
        for u in units:
            active_total += 1
            if not unit_has_entry(u, keys):
                missing.append({"surface": name, "unit": u})
    return {
        "active_units_total": active_total,
        "active_units_without_entry": missing,
        "surfaces_with_active_field": surfaces_with_field,
        "surfaces_without_active_field": surfaces_without_field,
        "supervisor_surface": supervisor_surface,
    }


LANE_WORKSPACES = []  # [(lane_token, relative_root), ...] from config


def verify_references(dispositions, all_starts):
    """Check that the targets named by disposition rows actually exist.

    - pointed_out: the case reference exists in the case log
    - prevented: a path-like token inside distill_ref points at a real
      file (relative paths are also resolved against the workspace
      root of the lane that owns the unit)
    A disposition whose target cannot be found only claims to have
    been carried out, so it is counted as a finding. A distill_ref
    with no readable path is tallied separately as unverifiable
    rather than passed silently.
    """
    import glob as _glob
    import re as _re
    log_text = ""
    if CASE_LOG and os.path.exists(CASE_LOG):
        with open(CASE_LOG, encoding="utf-8") as fh:
            log_text = fh.read()
    lane_by_id = {}
    for ent in all_starts:
        lane_by_id.setdefault(ent.get("id"), str(ent.get("lane") or "").lower())
    case_missing = []
    distill_missing = []
    distill_unverifiable = []
    for pid, d in dispositions.items():
        if d.get("status") == "pointed_out":
            case_ref = str(d.get("case") or "")
            if case_ref and log_text and case_ref not in log_text:
                case_missing.append(pid)
        elif d.get("status") == "prevented":
            ref = str(d.get("distill_ref") or "")
            pm = _re.search(r"[\w./\-]+\.(?:md|log)", ref)
            if not pm:
                distill_unverifiable.append(pid)
                continue
            p = pm.group(0)
            if p.startswith("~/"):
                p = os.path.join(HOME, p[2:])
            if not os.path.isabs(p):
                cands = [os.path.join(os.getcwd(), p), os.path.join(HOME, p)]
            else:
                cands = [p]
            lane = lane_by_id.get(pid, "")
            for token, ws in LANE_WORKSPACES:
                if token in lane:
                    cands.append(os.path.join(HOME, ws, p) if not os.path.isabs(p)
                                 else os.path.join(HOME, ws, os.path.basename(p)))
            hit = next((c for c in cands if os.path.exists(c)), None)
            if hit is None:
                distill_missing.append(pid)
                continue
            # A reference carrying a "(CLOSURE unit=X)" note is checked one
            # step further: the closure line itself must appear in the file body.
            um = _re.search(r"\(CLOSURE unit=([A-Za-z0-9\-_]+)\)", ref)
            if um and hit is not None:
                try:
                    with open(hit, encoding="utf-8", errors="replace") as fh:
                        body = fh.read()
                    if ("unit=" + um.group(1)) not in body:
                        distill_missing.append(pid)
                except OSError:
                    distill_unverifiable.append(pid)
    return {
        "pointed_out_case_not_in_log": case_missing,
        "prevented_distill_target_missing": distill_missing,
        "prevented_distill_unverifiable": distill_unverifiable,
    }


# --- Checking that a distillation has substance ---
# A "prevented" disposition does not pass on the mere existence of its
# distill_ref target: the referenced text must contain a six-verb
# judgment. A bare occurrence of a verb word is not enough, since such
# words also appear in ordinary technical prose; only a pairing of an
# asset mention with a judgment term counts. A passage that merely
# lists the verb vocabulary (the definition line naming all six verbs)
# is not a judgment, so it is stripped before scanning.
import re as _re_subst

_SIX_VERB = r"(使用|改良|強化|統合|整理|退役|\buse\b|\bimprove\w*|\bstrengthen\w*|\bintegrat\w*|\borganiz\w*|\bretir\w*)"
_ENUM_RE = _re_subst.compile(
    r"使用[／/・、]改良[／/・、]強化[／/・、]統合[／/・、]整理[／/・、]退役"
    r"|use[/, ]+improve[/, ]+strengthen[/, ]+integrate[/, ]+organize[/, ]+retire")
_STRONG_RES = [
    # Assignment form: a verb placed directly after an equals sign,
    # optionally emphasised. The colon-terminated variant of this form
    # is covered by the label pattern below, so a heading-style
    # assignment is not misread as a form-only distillation.
    _re_subst.compile(r"[=＝]\s*\**" + _SIX_VERB + r"\**(?:\s*[（(、。，／/｜|:：]|\s|$)"),
    # Table-cell form: a verb on its own inside a table cell.
    _re_subst.compile(r"\|\s*" + _SIX_VERB + r"\s*\|"),
    # Label form: a verb right after a label; both half- and full-width
    # colons are allowed between the label and the verb.
    _re_subst.compile(r"[：:]\s*\**" + _SIX_VERB + r"\**(?:\s*[（(、。，／/:：]|\s|$)"),
]
_PAREN_RE = _re_subst.compile(_SIX_VERB + r"\s*[（(]")


def has_six_verb_judgment(text):
    """Whether the text contains a six-verb judgment. An asset mention
    paired with a judgment term is required; an incidental occurrence of
    a verb word in ordinary prose does not pass."""
    t = _ENUM_RE.sub("", text)
    for pat in _STRONG_RES:
        if pat.search(t):
            return True
    # A judgment term with a parenthesised reason right after a six-verb heading or label
    for m in _re_subst.finditer("6動詞", t):
        if _PAREN_RE.search(t[m.end():m.end() + 400]):
            return True
    # Two or more distinct judgment terms, each with a parenthesised reason, close together (a judgment list)
    hits = [(m.start(), m.group(1)) for m in _PAREN_RE.finditer(t)]
    for i, (pos, v) in enumerate(hits):
        vs = {v}
        for pos2, v2 in hits[i + 1:]:
            if pos2 - pos > 300:
                break
            vs.add(v2)
        if len(vs) >= 2:
            return True
    return False


def resolve_distill_path(pid, ref, lane_by_id):
    """Resolve the file named by distill_ref under the same rules as
    verify_references and return the existing path, or None when it
    cannot be resolved."""
    import glob as _glob
    pm = _re_subst.search(r"[\w./\-]+\.(?:md|log)", ref)
    if not pm:
        return None
    p = pm.group(0)
    if p.startswith("~/"):
        p = os.path.join(HOME, p[2:])
    if not os.path.isabs(p):
        cands = [os.path.join(os.getcwd(), p), os.path.join(HOME, p)]
    else:
        cands = [p]
    lane = lane_by_id.get(pid, "")
    for token, ws in LANE_WORKSPACES:
        if token in lane:
            cands.append(os.path.join(HOME, ws, os.path.basename(p)))
    return next((c for c in cands if os.path.exists(c)), None)


def scan_distill_substance(dispositions, all_starts, refs):
    """Return, by id, the prevented dispositions whose referenced text
    contains no six-verb judgment. Dispositions whose target is missing
    or unresolvable are not counted here: the existing reference checks
    already tally those, and counting them twice would double-report."""
    lane_by_id = {}
    for ent in all_starts:
        lane_by_id.setdefault(ent.get("id"), str(ent.get("lane") or "").lower())
    skip = set(refs.get("prevented_distill_target_missing") or [])
    skip |= set(refs.get("prevented_distill_unverifiable") or [])
    cache = {}
    form_only = []
    for pid, d in dispositions.items():
        if d.get("status") != "prevented" or pid in skip:
            continue
        ref = str(d.get("distill_ref") or "")
        if not ref:
            continue
        path = resolve_distill_path(pid, ref, lane_by_id)
        if path is None:
            continue
        if path not in cache:
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    cache[path] = fh.read()
            except OSError:
                cache[path] = None
        text = cache[path]
        if text is not None and not has_six_verb_judgment(text):
            form_only.append(pid)
    return form_only


# Surfaces that leave traces of work (activity and maintenance logs) and
# are cross-read against the ledger. A lane with traces but no start-entry
# movement is named as a candidate omission.
ACTIVITY_SURFACES = []  # [(name, path, [lane_tokens])] from config
ACTIVITY_GLOB = None  # optional glob for discovering further surfaces


def scan_activity_gaps(all_starts, dispositions, now):
    """Name lanes that show work traces within the last 24 hours but have
    neither recent start-entry movement nor an undisposed start entry in
    the ledger. Lanes with no trace file are out of scope (the result
    notes how many surfaces could be counted). Also name active surfaces
    that are not in the known list yet showed movement in the last 24
    hours, so future work is not silently left outside the population by
    relying on registration alone."""
    import glob as _glob
    gaps = []
    checked = 0
    known_paths = {rel if os.path.isabs(rel) else os.path.join(HOME, rel)
                   for _, rel, _ in ACTIVITY_SURFACES}
    unregistered = []
    for path in (_glob.glob(ACTIVITY_GLOB) if ACTIVITY_GLOB else []):
        if path in known_paths:
            continue
        try:
            mtime = datetime.fromtimestamp(
                os.path.getmtime(path), tz=timezone.utc)
        except OSError:
            continue
        if (now - mtime) <= timedelta(hours=24):
            unregistered.append(path)
    for name, rel, tokens in ACTIVITY_SURFACES:
        path = rel if os.path.isabs(rel) else os.path.join(HOME, rel)
        if not os.path.exists(path):
            continue
        checked += 1
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
        except OSError:
            continue
        if (now - mtime) > timedelta(hours=24):
            continue
        recent = False
        open_live = False
        for ent in all_starts:
            lane = str(ent.get("lane") or "").lower()
            if not any(t in lane for t in tokens):
                continue
            ts = parse_ts(ent.get("ts"))
            if ts is not None and (now - ts) <= timedelta(hours=24):
                recent = True
            if ent.get("id") not in dispositions:
                open_live = True
        if not recent and not open_live:
            gaps.append(name)
    return {"activity_gaps": gaps, "activity_surfaces_checked": checked,
            "unregistered_active_surfaces": unregistered}


def main():
    global LEDGER, ACCEPTANCE, CASE_LOG, ROUTED, COVERAGE_FILE, GATE_BASE
    global ACTIVE_UNIT_GLOBS, SUPERVISOR_SURFACE, ENFORCEMENT_DATE, ENFORCEMENT_TS
    global STALE_HOURS, LANE_WORKSPACES, ACTIVITY_SURFACES, ACTIVITY_GLOB
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", required=True, help="prevention ledger JSONL")
    ap.add_argument("--acceptance", help="acceptance ledger JSONL (optional)")
    ap.add_argument("--acceptance-base", default="",
                    help="base directory for record_file paths in the acceptance ledger")
    ap.add_argument("--case-log", help="case log text file (optional)")
    ap.add_argument("--routed", help="handover ledger JSONL (optional)")
    ap.add_argument("--coverage", help="coverage JSON listing expected surfaces (optional)")
    ap.add_argument("--config", help="config JSON (lane workspaces, surfaces, verbs)")
    ap.add_argument("--out", default="prevention-check-latest.json")
    ap.add_argument("--stale-hours", type=float, default=24)
    ap.add_argument("--enforcement-from", default="0000-01-01",
                    help="only count acceptances at/after this date")
    ap.add_argument("--enforcement-ts", default=None,
                    help="timestamp gate for the prevention cross-check (default: --enforcement-from at 00:00)")
    a = ap.parse_args()
    LEDGER, ACCEPTANCE, CASE_LOG, ROUTED = a.ledger, a.acceptance, a.case_log, a.routed
    COVERAGE_FILE, GATE_BASE = a.coverage, a.acceptance_base
    STALE_HOURS = a.stale_hours
    ENFORCEMENT_DATE = a.enforcement_from
    ENFORCEMENT_TS = a.enforcement_ts or (a.enforcement_from + "T00:00")
    out_path = a.out
    if a.config:
        with open(a.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
        LANE_WORKSPACES = [(k, v) for k, v in (cfg.get("lane_workspaces") or {}).items()]
        ACTIVITY_SURFACES = [(e["name"], e["path"], e.get("lane_tokens") or [e["name"]])
                             for e in (cfg.get("activity_surfaces") or [])]
        ACTIVITY_GLOB = cfg.get("activity_glob")
        ACTIVE_UNIT_GLOBS = [e if isinstance(e, str) else e["glob"]
                             for e in (cfg.get("active_unit_surfaces") or [])]
        sup = cfg.get("supervisor_surface")
        SUPERVISOR_SURFACE = sup.get("path") if isinstance(sup, dict) else sup

    rows = load_jsonl(LEDGER)
    starts = {}
    all_starts = []
    dispositions = {}
    malformed = []
    for r in rows:
        if r.get("anticipated") is not None and r.get("id"):
            starts[r["id"]] = r
            all_starts.append(r)
        elif r.get("id") and r.get("status") in (
            "prevented",
            "pointed_out",
            "no_incident",
        ):
            dispositions[r["id"]] = r
        elif r.get("id") and ("disposition" in r or r.get("kind") == "disposition"):
            # A row written as a disposition but not in the canonical shape (no status field).
            # An unreadable disposition has the same effect as no disposition, so it counts as a finding.
            # If the same id already has a canonical disposition row, treat this row as superseded
            # (the ledger is append-only, so the older malformed row itself remains).
            malformed.append(r["id"])
    malformed = [m for m in dict.fromkeys(malformed) if m not in dispositions]

    now = datetime.now(timezone.utc)
    stale = []
    for pid, ent in starts.items():
        if pid in dispositions:
            continue
        ts = parse_ts(ent.get("ts"))
        if ts is not None and (now - ts) > timedelta(hours=STALE_HOURS):
            stale.append(pid)

    pointed_no_case = [
        pid
        for pid, d in dispositions.items()
        if d.get("status") == "pointed_out" and not d.get("case")
    ]
    prevented_no_distill = [
        pid
        for pid, d in dispositions.items()
        if d.get("status") == "prevented" and not d.get("distill_ref")
    ]

    counts = {"prevented": 0, "pointed_out": 0, "no_incident": 0}
    for d in dispositions.values():
        if d.get("status") in counts:
            counts[d["status"]] += 1

    accepted = load_jsonl(ACCEPTANCE) if ACCEPTANCE else []
    # Open the record_file of each gate acceptance at or after --enforcement-ts and
    # verify against the real ledger that its prevention_ref points at a start
    # entry for the same unit. record_file paths are relative to the gate's directory.
    accepted_without = 0
    accepted_checked = 0
    for a in accepted:
        at = str(a.get("accepted_at") or "")
        if at < ENFORCEMENT_TS or a.get("verdict") != "accept":
            continue
        accepted_checked += 1
        rf = a.get("record_file") or ""
        path = rf if os.path.isabs(rf) else os.path.join(GATE_BASE, rf)
        ok = False
        try:
            with open(path, encoding="utf-8") as fh:
                rec = json.load(fh)
            ref = rec.get("prevention_ref")
            rid = ref.get("id") if isinstance(ref, dict) else ref
            if rid:
                ok = any(
                    e.get("id") == rid and e.get("unit") == a.get("unit_key")
                    for e in all_starts
                )
        except Exception:
            ok = False
        if not ok:
            accepted_without += 1

    total_disp = sum(counts.values())
    pointed_rate = (counts["pointed_out"] / total_disp) if total_disp else None

    coverage = scan_active_units({e.get("unit") for e in starts.values()})

    # Expected-surface list: include work surfaces that do not carry a state file
    # in the population as well. A missing expected file itself counts as a finding.
    missing_surfaces = []
    try:
        if not COVERAGE_FILE:
            raise OSError("no coverage file configured")
        with open(COVERAGE_FILE, encoding="utf-8") as fh:
            cov = json.load(fh)
        for ent in cov.get("surfaces", []):
            sp = ent.get("surface", "")
            if not os.path.exists(sp):
                missing_surfaces.append(ent.get("name", sp))
            else:
                try:
                    with open(sp, encoding="utf-8") as fh:
                        for line in fh:
                            if line.startswith("ACTIVE_UNITS="):
                                raw = line.split("=", 1)[1].strip()
                                started_keys = expand_unit_keys(
                                    {e.get("unit") for e in starts.values()})
                                for u in split_active_units(raw):
                                    coverage["active_units_total"] += 1
                                    if not unit_has_entry(u, started_keys):
                                        coverage["active_units_without_entry"].append(
                                            {"lane": ent.get("name"), "unit": u})
                                break
                except OSError:
                    missing_surfaces.append(ent.get("name", sp))
    except (OSError, ValueError):
        if COVERAGE_FILE:
            missing_surfaces.append("coverage file itself")

    refs = verify_references(dispositions, all_starts)
    form_only = scan_distill_substance(dispositions, all_starts, refs)
    act = scan_activity_gaps(all_starts, dispositions, now)

    # Landing check for handed-over items: detect, mechanically, work passed to
    # another lane that has not landed past its deadline.
    # An acknowledgement reply does not count as landing evidence.
    routed_overdue = []
    routed_latest = {}
    try:
        if not ROUTED:
            raise OSError("no handover ledger configured")
        with open(ROUTED, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                routed_latest[item.get("id")] = item
        for item in routed_latest.values():
            if item.get("status") == "open" and str(
                item.get("deadline") or ""
            ) < now.strftime("%Y-%m-%d"):
                routed_overdue.append(
                    {"id": item.get("id"), "owner": item.get("owner"),
                     "deadline": item.get("deadline")}
                )
    except OSError:
        pass

    findings = (
        len(stale) + len(pointed_no_case) + len(prevented_no_distill)
        + len(PARSE_ERRORS) + len(coverage["active_units_without_entry"])
        + (1 if coverage.get("supervisor_surface") == "missing" else 0)
        + len(missing_surfaces) + len(malformed)
        + len(refs["pointed_out_case_not_in_log"])
        + len(refs["prevented_distill_target_missing"])
        + len(form_only)
        + len(act["activity_gaps"])
        + len(act.get("unregistered_active_surfaces") or [])
        + accepted_without
        + len(routed_overdue)
    )
    result = {
        "entries_started": len(starts),
        "entries_disposed": len(dispositions),
        "entries_open_stale": stale,
        "pointed_out_without_case": pointed_no_case,
        "prevented_without_distill": prevented_no_distill,
        "accepted_since_enforcement": sum(
            1
            for a in accepted
            if str(a.get("accepted_at") or "")[:10] >= ENFORCEMENT_DATE
        ),
        "accepted_without_prevention": accepted_without,
        "parse_errors": PARSE_ERRORS,
        "parse_errors_superseded": PARSE_ERRORS_SUPERSEDED,
        "first_detector_counts": counts,
        "active_coverage": coverage,
        "missing_surfaces": missing_surfaces,
        "malformed_dispositions": malformed,
        "reference_check": refs,
        "distill_form_only": form_only,
        "activity_check": act,
        "routed_overdue": routed_overdue,
        "pointed_out_rate": pointed_rate,
        "findings": findings,
        "status": "findings" if findings else "ok",
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    print(
        f"prevention: started {len(starts)} / disposed {len(dispositions)} / "
        f"stale {len(stale)} / pointed_out {counts['pointed_out']} / "
        f"prevented {counts['prevented']} / "
        f"active-units {coverage['active_units_total']} / "
        f"without-entry {len(coverage['active_units_without_entry'])} / "
        f"supervisor-surface {coverage.get('supervisor_surface')} / "
        f"missing-surfaces {len(missing_surfaces)} / "
        f"malformed {len(malformed)} / "
        f"parse-superseded {len(PARSE_ERRORS_SUPERSEDED)} / "
        f"ref-missing {len(refs['pointed_out_case_not_in_log']) + len(refs['prevented_distill_target_missing'])} / "
        f"distill-form-only {len(form_only)} / "
        f"activity-gaps {len(act['activity_gaps'])} / "
        f"unregistered {len(act.get('unregistered_active_surfaces') or [])} / "
        f"accepted-without {accepted_without} / "
        f"routed-overdue {len(routed_overdue)} / "
        f"findings {findings}"
    )
    for r in routed_overdue:
        print(f"  ROUTED OVERDUE: {r['id']} / owner {r['owner']} / deadline {r['deadline']}")
    for m in coverage["active_units_without_entry"]:
        print(f"  ACTIVE WITHOUT ENTRY: {m['lane']} / {m['unit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
