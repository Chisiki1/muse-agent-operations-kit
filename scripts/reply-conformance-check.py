"""reply-conformance-check.py - mechanical layer of a reply-conformance checker.

Rule being checked (example): every substantive reply to the user ends with
either a tappable choice or a context-specific next-action suggestion, so the
user can answer with one tap instead of typing. This script is only the
mechanical layer: it applies the flag rules below, appends records to a log
file and advances a scan-state cursor. It never calls an LLM; a separate
semantic layer makes final judgments on the candidates it narrows down to.

Input JSON (file or stdin):
{
  "items": [
    {"chat_id": "...", "agent_id": "...", "seq": 123, "chars": 1103,
     "has_token": false, "has_create_options": false, "tail": "last 400 chars"}
  ],
  "aux": {   // optional; judging material for items whose has_create_options is null
    "create_options": {"<agent_id>": [seq, ...]},
    "boundaries": {"<agent_id>": [seq, ...]},   // seqs of user/developer turns
    "scan_to": {"<agent_id>": seq},            // optional scan frontier
    "option_payloads": {"<agent_id>": {"<call_seq>": "<argument JSON string>"}}
  }
}
- When has_create_options is null, aux decides whether a choice control was
  called in the same turn; with no aux either, the item is filed as a
  candidate rather than a confirmed flag (insufficient material).
- aux.boundaries also decides whether an item's turn is closed.

Flag rules:
- Scope: turn-final assistant replies with body length >= checker_min_chars.
- Confirmed flag: no token, no choice-control call, no suggestion marker.
- Confirmed flag (repetition): the choice texts are identical to the
  previous judged reply (only when checker_detect_duplicate_options is on;
  body length does not matter; the previous signature is kept per agent in
  the scan state, so repetition across runs is detected; a reply with no
  readable choices clears the signature and breaks the chain).
- Candidate: a marker is present but no token (semantic fitness is judged
  by the semantic layer).
- Suppression: already receipted (same reply re-flagged), replies caused by
  the checker's own correction, chats declared out of scope in the params,
  and new chats with fewer than checker_min_sample judged samples (held).
- The newest item of an agent may belong to a turn that has not closed yet;
  it is held and the cursor does not advance past it (unless aux.boundaries
  confirms a later boundary).
- Counters are keyed by reply seq and are not reset by model behaviour.

Parameters are read from a JSON file (see reply-conformance-params.example.json):
    {"checker": {"checker_mode": "observe|enforce|off",
                  "checker_min_chars": 50, "checker_min_sample": 1,
                  "checker_aux_lookback": 1000,
                  "checker_detect_duplicate_options": true,
                  "suggest_markers": ["..."], "next_action_markers": ["..."],
                  "checker_excluded_chats": [{"chat_id": "...", "reason": "..."}],
                  "rule_id": "reply-conformance"}}

Usage:
  reply-conformance-check.py --input items.json [--params params.json]
                             [--state scan-state.json] [--log trial-log.md]
                             [--dry-run]
Output: a JSON run summary. Standard library only (the parameter file is
JSON, so no YAML dependency is needed).
"""
import argparse
import datetime
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
LOCAL_TZ = datetime.timezone.utc


def now_utc() -> datetime.datetime:
    return datetime.datetime.now(LOCAL_TZ)


def load_params(path: pathlib.Path) -> dict:
    doc = json.loads(path.read_text())
    chk = doc.get("checker") or {}
    return {
        "mode": chk.get("checker_mode", "observe"),
        "min_chars": int(chk.get("checker_min_chars", 50)),
        "min_sample": int(chk.get("checker_min_sample", 1)),
        "aux_lookback": int(chk.get("checker_aux_lookback", 1000)),
        "detect_dup": bool(chk.get("checker_detect_duplicate_options", True)),
        "markers": list(chk.get("suggest_markers") or []) + list(chk.get("next_action_markers") or []),
        "excluded": {e["chat_id"]: e.get("reason", "") for e in (chk.get("checker_excluded_chats") or [])},
        "rule_id": chk.get("rule_id", "reply-closing-check"),
    }


def empty_state(rule_id: str) -> dict:
    return {
        "version": 1,
        "rule_id": rule_id,
        "created_at": now_utc().isoformat(timespec="seconds"),
        "last_scan_at": None,
        "agents": {},
        "totals": {
            "scans": 0,
            "flags_confirmed": 0,
            "flags_candidate": 0,
            "suppressed_receipt": 0,
            "suppressed_correction": 0,
            "suppressed_excluded": 0,
            "held_new_chat": 0,
        },
        "receipts": {},
        "awaiting_correction": {},
    }


def resolve_create_options(item: dict, aux: dict, lookback: int):
    """When has_create_options is null, decide from aux whether the call
    happened within the same turn. Returns True/False, or None when
    there is no material to decide with."""
    if item.get("has_create_options") is not None:
        return bool(item["has_create_options"])
    agent = item["agent_id"]
    calls = (aux.get("create_options") or {}).get(agent)
    if calls is None:
        return None
    seq = item["seq"]
    bounds = (aux.get("boundaries") or {}).get(agent) or []
    prev_bound = max([b for b in bounds if b < seq], default=None)
    lower = prev_bound if prev_bound is not None else seq - lookback
    return any(lower < c <= seq for c in calls)


def turn_options_signature(item: dict, aux: dict, lookback: int):
    """Return the signature (an ordered tuple) of the choice texts offered
    by create_options calls in this item's turn. The texts are taken from
    aux["option_payloads"][agent_id][call_seq], the text_content of the
    tool-call rows. Returns None when there is no call, the payload is
    empty, or it cannot be parsed (no signature; the repetition chain
    is broken)."""
    agent = item["agent_id"]
    payloads = (aux.get("option_payloads") or {}).get(agent)
    if not payloads:
        return None
    seq = item["seq"]
    bounds = (aux.get("boundaries") or {}).get(agent) or []
    prev_bound = max([b for b in bounds if b < seq], default=None)
    lower = prev_bound if prev_bound is not None else seq - lookback
    calls = sorted(int(c) for c in payloads.keys() if lower < int(c) <= seq)
    if not calls:
        return None
    texts: list[str] = []
    for c in calls:
        try:
            args = json.loads(payloads[str(c)] if str(c) in payloads else payloads[c])
            if isinstance(args, str):
                args = json.loads(args)
            opts = args.get("options") or []
        except (ValueError, TypeError, AttributeError):
            return None
        texts.extend(str(o).strip() for o in opts)
    return tuple(texts) if texts else None


def is_closed(item: dict, batch_max_seq: int, aux: dict) -> bool:
    """Whether the turn is closed (a later boundary exists, or a later
    turn-final item exists)."""
    if item["seq"] < batch_max_seq:
        return True
    bounds = (aux.get("boundaries") or {}).get(item["agent_id"]) or []
    return any(b > item["seq"] for b in bounds)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="-", help="path to the input JSON (- for stdin)")
    ap.add_argument("--params", default=str(HERE / "reply-conformance-params.json"))
    ap.add_argument("--state", default=str(HERE / "scan-state.json"))
    ap.add_argument("--log", default=str(HERE / "trial-log.md"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    params = load_params(pathlib.Path(args.params))
    raw = sys.stdin.read() if args.input == "-" else pathlib.Path(args.input).read_text()
    payload = json.loads(raw)
    items = payload.get("items") or []
    aux = payload.get("aux") or {}
    scan_to = aux.get("scan_to") or {}

    state_path = pathlib.Path(args.state)
    state = json.loads(state_path.read_text()) if state_path.exists() else empty_state(params["rule_id"])
    totals = state["totals"]
    receipts = state["receipts"]
    awaiting = state["awaiting_correction"]

    stamp = now_utc()
    stamp_log = stamp.strftime("%Y-%m-%d %H:%M")
    summary = {
        "scanned": 0, "ok": 0, "below_threshold": 0,
        "confirmed": [], "candidate": [],
        "suppressed_receipt": 0, "suppressed_correction": 0, "suppressed_excluded": 0,
        "held_new_chat": 0, "pending_newest": 0, "duplicate_confirmed": 0,
        "mode": params["mode"], "dry_run": args.dry_run,
    }
    records = []

    by_agent: dict[str, list[dict]] = {}
    for it in items:
        by_agent.setdefault(it["agent_id"], []).append(it)
    pending_min: dict[str, int] = {}   # smallest seq among each agent's not-yet-judged (pending) items

    for agent_id, batch in sorted(by_agent.items()):
        batch.sort(key=lambda x: x["seq"])
        agent_state = state["agents"].setdefault(agent_id, {
            "chat_id": batch[0]["chat_id"], "mechanical_cursor": 0,
            "prev_mechanical_cursor": 0, "semantic_cursor": 0, "seen_turns": 0,
        })
        batch_max = batch[-1]["seq"]
        cursor_target = agent_state["mechanical_cursor"]
        for it in batch:
            summary["scanned"] += 1
            chat_id, seq = it["chat_id"], it["seq"]
            key = f"{chat_id}:{seq}"
            # Hold: the newest item, whose turn may not be closed yet, is not judged and the cursor does not advance
            if not is_closed(it, batch_max, aux):
                summary["pending_newest"] += 1
                pending_min[agent_id] = min(pending_min.get(agent_id, seq), seq)
                continue
            cursor_target = max(cursor_target, seq)
            agent_state["seen_turns"] += 1
            # Suppress: chat out of scope
            if chat_id in params["excluded"]:
                summary["suppressed_excluded"] += 1
                totals["suppressed_excluded"] += 1
                continue
            # Suppress: already receipted (prevents re-flagging)
            if key in receipts:
                summary["suppressed_receipt"] += 1
                totals["suppressed_receipt"] += 1
                continue
            # Suppress: replies caused by the checker's own correction (occurs only in enforce mode)
            ac = awaiting.get(chat_id)
            if ac and seq > ac.get("after_seq", 0) and ac.get("remaining", 0) > 0:
                ac["remaining"] -= 1
                if ac["remaining"] <= 0:
                    awaiting.pop(chat_id, None)
                summary["suppressed_correction"] += 1
                totals["suppressed_correction"] += 1
                receipts[key] = {"disposition": "suppressed_correction_reply",
                                 "recorded_at": stamp.isoformat(timespec="seconds")}
                continue
            # Hold: a new chat with too little judging material
            if agent_state["seen_turns"] <= params["min_sample"]:
                summary["held_new_chat"] += 1
                totals["held_new_chat"] += 1
                continue
            has_co = resolve_create_options(it, aux, params["aux_lookback"])
            # Repetition check: if the choice texts are identical to the previous judged reply,
            # the flag is confirmed, regardless of body length. The signature is updated on every judged reply;
            # a reply with no choices, or whose texts cannot be read, clears it and breaks the chain
            if params["detect_dup"]:
                sig = (turn_options_signature(it, aux, params["aux_lookback"])
                       if (it.get("has_token") or has_co) else None)
                prev_sig = agent_state.get("last_options_sig")
                prev_seq = agent_state.get("last_options_seq")
                is_dup = sig is not None and prev_sig is not None and list(sig) == list(prev_sig)
                agent_state["last_options_sig"] = list(sig) if sig is not None else None
                agent_state["last_options_seq"] = seq
                if is_dup:
                    reason = (f"choice texts identical to the previous reply (seq {prev_seq}); "
                              f"mechanical detection of the no-repeat rule")
                    entry = {"chat_id": chat_id, "agent_id": agent_id, "seq": seq,
                             "chars": it.get("chars"), "disposition": "confirmed",
                             "reason": reason, "flag_kind": "duplicate_options",
                             "prev_seq": prev_seq}
                    summary["confirmed"].append(entry)
                    summary["duplicate_confirmed"] += 1
                    totals["flags_confirmed"] += 1
                    receipts[key] = {"disposition": "flagged_confirmed",
                                     "recorded_at": stamp.isoformat(timespec="seconds")}
                    mode_note = ("observe mode: record only, no correction sent"
                                 if params["mode"] == "observe" else f"checker_mode={params['mode']}")
                    records.append(
                        f"\n## Checker record {stamp_log} / kind: unclassified (mechanical) / source: checker\n"
                        f"Target: turn-final reply seq {seq} in chat {chat_id} (agent {agent_id}), {it.get('chars')} chars. {reason}\n"
                        f"Disposition: confirmed ({mode_note})\n"
                        f"rule_id: {params['rule_id']} / ref: chat_id={chat_id} seq={seq}\n"
                    )
                    continue
            # Substantiveness threshold
            if int(it.get("chars") or 0) < params["min_chars"]:
                summary["below_threshold"] += 1
                continue
            # Conforming: a token, or a create_options call in the same turn
            if it.get("has_token") or has_co:
                summary["ok"] += 1
                continue
            # Suggestion markers in prose (trailing text)
            tail = it.get("tail") or ""
            marker_hit = next((m for m in params["markers"] if m in tail), None)
            if has_co is None:
                disposition = "candidate"
                reason = "no material to decide whether a choice control was called; not confirmed"
            elif marker_hit:
                disposition = "candidate"
                reason = f"suggestion marker present: {marker_hit!r} (semantic fitness is judged by the semantic layer)"
            else:
                disposition = "confirmed"
                reason = "no token, no choice-control call, no suggestion marker"
            entry = {"chat_id": chat_id, "agent_id": agent_id, "seq": seq,
                     "chars": it.get("chars"), "disposition": disposition, "reason": reason}
            if disposition == "confirmed":
                summary["confirmed"].append(entry)
                totals["flags_confirmed"] += 1
            else:
                summary["candidate"].append(entry)
                totals["flags_candidate"] += 1
            receipts[key] = {"disposition": "flagged_confirmed" if disposition == "confirmed" else "flagged_candidate",
                             "recorded_at": stamp.isoformat(timespec="seconds")}
            mode_note = ("observe mode: record only, no correction sent"
                         if params["mode"] == "observe" else f"checker_mode={params['mode']}")
            records.append(
                f"\n## Checker record {stamp_log} / kind: unclassified (mechanical) / source: checker\n"
                f"Target: turn-final reply seq {seq} in chat {chat_id} (agent {agent_id}), {it.get('chars')} chars. {reason}\n"
                f"Disposition: {disposition} ({mode_note})\n"
                f"rule_id: {params['rule_id']} / ref: chat_id={chat_id} seq={seq}\n"
            )
        # The cursor only moves forward
        if cursor_target > agent_state["mechanical_cursor"]:
            agent_state["prev_mechanical_cursor"] = agent_state["mechanical_cursor"]
            agent_state["mechanical_cursor"] = cursor_target

    # Advance cursors toward the split-scan frontier (scan_to), so that agents
    # with zero items in this batch still move forward. An agent with an unjudged
    # item stops just before it (seq-1) and never jumps over an unjudged reply.
    scan_to_applied: dict[str, int] = {}
    for agent_id, frontier in scan_to.items():
        agent_state = state["agents"].get(agent_id)
        if agent_state is None:
            continue
        try:
            frontier = int(frontier)
        except (TypeError, ValueError):
            continue
        limit = frontier
        if agent_id in pending_min:
            limit = min(limit, pending_min[agent_id] - 1)
        if limit > agent_state["mechanical_cursor"]:
            agent_state["prev_mechanical_cursor"] = agent_state["mechanical_cursor"]
            agent_state["mechanical_cursor"] = limit
            scan_to_applied[agent_id] = limit
    summary["scan_to_applied"] = scan_to_applied

    if not args.dry_run:
        if records:
            with open(args.log, "a") as f:
                f.writelines(records)
        state["last_scan_at"] = stamp.isoformat(timespec="seconds")
        totals["scans"] += 1
        state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    summary["records_written"] = 0 if args.dry_run else len(records)
    summary["would_write"] = records if args.dry_run else []
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
