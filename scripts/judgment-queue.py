#!/usr/bin/env python3
"""judgment-queue.py - build and report a judgment queue for a self-improvement loop.

Two subcommands (queue building and status aggregation in one file):

  build   Read a machine-layer snapshot (fixed schema, see below) and split
          its checks into the few that actually need a human/agent judgment:
            - ok / excluded checks are not queued (the snapshot keeps them)
            - checks named in --auto-checks can be disposed of mechanically;
              during a shadow period they are queued as kind="auto" and
              marked not-yet-executed instead of being run
            - everything else with status findings/error is queued as
              kind="judgment", with materials (refs and ids) attached
          Optionally, a declaration-vs-reality cross-check file
          (--xcheck, {"rows": [{"id", "name", "primary_form",
          "mechanical_connection_count", "mismatch_candidate",
          "mismatch_reason"}]}) contributes one judgment item per
          mismatch candidate.
          Output: an append-only JSONL queue. Row schema:
            {"ts", "id": "Q-<YYYYMMDD>-<seq>", "source", "kind",
             "summary", "materials": {"refs": [...], "ids": [...]},
             "options": [...], "status": "open"}
          Idempotent: a (source, summary) pair already in the queue is
          never queued twice.

  status  Cross-read the queue and a consumptions file (append-only;
          one row per consumed item: {"id", "disposition", "destination",
          "ts", "by"}) and print totals plus the age of the oldest
          unconsumed item. Queue rows are never rewritten; consumption is
          recorded only in the consumptions file.

Snapshot schema: {"generated_at": "...", "checks": [{"name", "status",
"summary", "metrics": {...}, "output_ref": "..."}]}

Usage:
  judgment-queue.py build  --snapshot snap.json --queue queue.jsonl
                           [--xcheck xcheck.json] [--no-xcheck]
                           [--auto-checks name1,name2]
                           [--id-pattern REGEX]
  judgment-queue.py status --queue queue.jsonl --consumptions cons.jsonl

Standard library only.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

UTC = timezone.utc
DEFAULT_AUTO_CHECKS = {"registry-consistency", "heading-counts", "registry-consistency-check"}
JUDGMENT_OPTIONS = [
    "merge it into the next scheduled cleanup",
    "assign it to a named owner for a manual decision",
    "keep it open and revisit after new data arrives",
    "archive it with a short explanatory note",
]
AUTO_OPTIONS = [
    "shadow run: write the outcome to the log but change nothing yet",
    "route it back for a human decision instead of handling it automatically",
]
XCHECK_OPTIONS = [
    "escalate the mismatch to the next review round with both versions attached",
    "merge the conflicting rows into one entry and mark the other as superseded",
    "postpone the decision and re-check after the next snapshot is generated",
]
DEFAULT_ID_PATTERN = r"(?:[A-Z]+-\d+|ISSUE-\d+|REQ-\d+)"


def load_queue(path):
    items = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def load_rows(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        pass
    return rows


def next_seq(existing, date_str):
    seq = 0
    prefix = "Q-%s-" % date_str
    for it in existing:
        if it.get("id", "").startswith(prefix):
            try:
                seq = max(seq, int(it["id"][len(prefix):]))
            except ValueError:
                pass
    return seq + 1


def metrics_str(metrics, limit=180):
    if not metrics:
        return ""
    parts = ["%s=%s" % (k, v) for k, v in metrics.items()
             if isinstance(v, (int, float, str, bool))]
    s = " [metrics: %s]" % ", ".join(parts)
    return s[:limit]


def classify_snapshot(snapshot, snapshot_path, auto_checks, id_re):
    out = []
    for check in snapshot.get("checks", []):
        status = check.get("status")
        if status in ("ok", "excluded", None):
            continue
        name = check.get("name", "(unnamed)")
        summary = check.get("summary", "") + metrics_str(check.get("metrics") or {})
        refs = [snapshot_path]
        if check.get("output_ref"):
            refs.insert(0, check["output_ref"])
        ids = sorted(set(id_re.findall(check.get("summary", ""))))
        if name in auto_checks:
            out.append(("auto", name, summary + " (shadow: not executed)",
                        {"refs": refs, "ids": ids}, AUTO_OPTIONS))
        else:
            out.append(("judgment", name, summary,
                        {"refs": refs, "ids": ids}, JUDGMENT_OPTIONS))
    return out


def classify_xcheck(xcheck_path):
    out = []
    if not os.path.exists(xcheck_path):
        return out
    doc = json.load(open(xcheck_path, encoding="utf-8"))
    for row in doc.get("rows", []):
        if not row.get("mismatch_candidate"):
            continue
        summary = "declaration-vs-reality mismatch candidate %s: %s (declared=%s, mechanical connections=%d. %s)" % (
            row["id"], row["name"], row["primary_form"],
            row.get("mechanical_connection_count", 0), row.get("mismatch_reason", ""))
        out.append(("judgment", "obligation_xcheck", summary,
                    {"refs": [xcheck_path, doc.get("registry", "")], "ids": [row["id"]]},
                    XCHECK_OPTIONS))
    return out


def cmd_build(args):
    args.snapshot = os.path.abspath(args.snapshot)
    if args.xcheck:
        args.xcheck = os.path.abspath(args.xcheck)
    if not os.path.exists(args.snapshot):
        print("snapshot not found: %s" % args.snapshot, file=sys.stderr)
        return 2
    snapshot = json.load(open(args.snapshot, encoding="utf-8"))
    auto_checks = (set(x.strip() for x in args.auto_checks.split(",") if x.strip())
                   if args.auto_checks else DEFAULT_AUTO_CHECKS)
    id_re = re.compile(args.id_pattern)
    existing = load_queue(args.queue)
    seen = {(it.get("source"), it.get("summary")) for it in existing}
    now = datetime.now(UTC)
    date_str = now.strftime("%Y%m%d")
    seq = next_seq(existing, date_str)
    candidates = classify_snapshot(snapshot, args.snapshot, auto_checks, id_re)
    if args.xcheck and not args.no_xcheck:
        candidates += classify_xcheck(args.xcheck)
    added = {"judgment": 0, "auto": 0}
    skipped_dup = 0
    new_lines = []
    for kind, source, summary, materials, options in candidates:
        key = (source, summary)
        if key in seen:
            skipped_dup += 1
            continue
        seen.add(key)
        item = {"ts": now.isoformat(), "id": "Q-%s-%03d" % (date_str, seq),
                "source": source, "kind": kind, "summary": summary,
                "materials": materials, "options": options, "status": "open"}
        seq += 1
        new_lines.append(json.dumps(item, ensure_ascii=False))
        added[kind] += 1
    if new_lines:
        with open(args.queue, "a", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")
    print("snapshot_generated_at=%s checks=%d added: judgment=%d auto=%d "
          "duplicates_skipped=%d queue_total=%d" % (
              snapshot.get("generated_at"), len(snapshot.get("checks", [])),
              added["judgment"], added["auto"], skipped_dup,
              len(existing) + len(new_lines)))
    return 0


def cmd_status(args):
    queue = load_rows(args.queue)
    consumptions = {c.get("id"): c for c in load_rows(args.consumptions)}
    now = datetime.now(UTC)
    open_rows = [r for r in queue if r.get("id") not in consumptions]
    oldest_days = None
    if open_rows:
        def ts_of(r):
            try:
                return datetime.fromisoformat(str(r.get("ts")).replace("Z", "+00:00"))
            except Exception:
                return None
        tss = [ts_of(r) for r in open_rows if ts_of(r) is not None]
        if tss:
            oldest_days = (now - min(tss)).days
    print("queue_total=%d consumed=%d open=%d oldest_open_days=%s"
          % (len(queue), len(queue) - len(open_rows), len(open_rows), oldest_days))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--snapshot", required=True)
    b.add_argument("--queue", required=True)
    b.add_argument("--xcheck")
    b.add_argument("--no-xcheck", action="store_true")
    b.add_argument("--auto-checks", help="comma-separated check names disposable mechanically")
    b.add_argument("--id-pattern", default=DEFAULT_ID_PATTERN,
                   help="regex extracting reference ids from check summaries")
    b.set_defaults(fn=cmd_build)
    s = sub.add_parser("status")
    s.add_argument("--queue", required=True)
    s.add_argument("--consumptions", required=True)
    s.set_defaults(fn=cmd_status)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
