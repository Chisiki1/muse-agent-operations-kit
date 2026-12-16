#!/usr/bin/env python3
"""handover-ledger-check.py - deadline / landing check for a handover ledger.

Work handed to another person, team or agent is registered in an append-only
JSONL ledger. A later row with the same id supersedes an earlier one
(the ledger is never rewritten). One row:

    {"id": "HO-0001", "ts": "2024-01-01T09:00:00+00:00",
     "item": "what was handed over", "from": "sender", "owner": "receiver",
     "deadline": "2024-01-10", "status": "open", "payload": "optional ref"}

    status: "open" while unlanded; the closing row repeats the id with
    "status": "landed" (or "cancelled") and an "evidence" reference.
    An acknowledgement ("I will take it") is not landing evidence.

Checks:
  - open_overdue:      latest row is open and its deadline is before today
  - open_no_deadline:  latest row is open and carries no deadline at all
  - landed_no_evidence: landed rows without an evidence reference
  - parse_errors:      lines that are not valid JSON objects with an id
  - counts by status, and the full overdue list, in the JSON result

Usage:
    python3 handover-ledger-check.py --file handover.jsonl [--out result.json]
                                     [--as-of YYYY-MM-DD] [--stale-days N]

Exit code is always 0; findings are reported in the result. Stdlib only.
"""
import argparse
import json
import os
import sys
from datetime import date, datetime


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", required=True, help="handover ledger JSONL")
    ap.add_argument("--out", help="write the JSON result here")
    ap.add_argument("--as-of", help="judge deadlines against this date (default: today)")
    ap.add_argument("--stale-days", type=int, default=None,
                    help="also flag open items older than N days regardless of deadline")
    args = ap.parse_args()

    today = (datetime.fromisoformat(args.as_of).date() if args.as_of
             else date.today())
    latest = {}
    parse_errors = []
    if os.path.exists(args.file):
        with open(args.file, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    if not isinstance(item, dict) or not item.get("id"):
                        raise ValueError("row has no id")
                except Exception:
                    parse_errors.append({"line": n, "text": line[:80]})
                    continue
                latest[item["id"]] = item

    overdue, no_deadline, landed_no_evidence, stale = [], [], [], []
    counts = {}
    for item in latest.values():
        status = str(item.get("status") or "open")
        counts[status] = counts.get(status, 0) + 1
        if status == "open":
            dl = str(item.get("deadline") or "")
            if not dl:
                no_deadline.append({"id": item.get("id"), "owner": item.get("owner")})
            elif dl < today.isoformat():
                overdue.append({"id": item.get("id"), "owner": item.get("owner"),
                                "deadline": dl})
            if args.stale_days is not None and item.get("ts"):
                try:
                    ts = datetime.fromisoformat(str(item["ts"]).replace("Z", "+00:00"))
                    if (datetime.now(ts.tzinfo) - ts).days > args.stale_days:
                        stale.append({"id": item.get("id"), "ts": item.get("ts")})
                except Exception:
                    pass
        elif status == "landed" and not item.get("evidence"):
            landed_no_evidence.append(item.get("id"))

    findings = len(overdue) + len(no_deadline) + len(landed_no_evidence) + len(parse_errors)
    result = {
        "items_total": len(latest),
        "counts_by_status": counts,
        "open_overdue": overdue,
        "open_no_deadline": no_deadline,
        "landed_no_evidence": landed_no_evidence,
        "open_stale": stale,
        "parse_errors": parse_errors,
        "findings": findings,
        "status": "findings" if findings else "ok",
    }
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)
    print(f"handover: total {len(latest)} / overdue {len(overdue)} / "
          f"no-deadline {len(no_deadline)} / landed-no-evidence "
          f"{len(landed_no_evidence)} / parse-errors {len(parse_errors)} / "
          f"findings {findings}")
    for r in overdue:
        print(f"  OVERDUE: {r['id']} / owner {r['owner']} / deadline {r['deadline']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
