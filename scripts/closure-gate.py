"""closure-gate.py - acceptance gate for unit-closure records.

A unit may only be reported closed when its *closure bundle* is complete and
every element is verified against the real files it references (not against
the author's self-report):

    result + verification evidence + distillation + a six-verb judgment
    (use / improve / strengthen / integrate / organize / retire) for every
    affected asset + reflection into each connected destination.

Usage:
    python3 closure-gate.py RECORD.json [RECORD2.json ...]
    python3 closure-gate.py --dir DIR
    python3 closure-gate.py --profile milestone RECORD.json [...]
    python3 closure-gate.py --profile lane RECORD.json [...]
    python3 closure-gate.py --prevention-ledger LEDGER.jsonl RECORD.json

Exit codes: 0 = all accept / 1 = a reject is present / 2 = usage or load error.

Closure record (JSON):
{
  "unit": "display name",
  "unit_key": "identifier used as the default mention anchor",
  "result": "non-empty summary",
  "evidence_refs":   [ {"path": "...", "contains": "optional anchor"} ],
  "distillation_ref":  {"path": "...", "contains": "optional (default unit_key)"},
  "judgments": [
      {"asset": "asset name", "verb": "use|improve|strengthen|integrate|organize|retire",
       "ref": {"path": "...", "contains": "optional (default asset name)"}}
  ],
  "judgments_declaration": {"path": "...", "contains": "..."},
      // valid only when judgments is empty: an explicit "no judgment"
      // statement recorded in a real file; also existence-checked.
  "prevention_ref": {"id": "PV-0001"},
      // reference to the start entry written in the prevention ledger
      // before the work began. The entry must exist and its unit must
      // equal unit_key. When the entry's disposition is "prevented" and
      // carries a distillation reference, the gate also checks the
      // substance of that distillation (a six-verb judgment must be
      // present in the referenced text), using the checker functions
      // inlined below - the same yardstick as prevention-ledger-check.py.
  "reflection_refs": [ {"destination": "destination name", "path": "...",
                        "contains": "optional (default unit_key)"} ],
  "decision_points": [
      {"point": "...", "presented": "options|suggestion|none",
       "reason": "required when presented is \"none\""}
  ],
  "decision_points_declaration": {"basis": "one line: why there were none"}
      // valid only when decision_points is absent.
}

Lane profile (--profile lane): everything above, plus
  - next_active_unit: {"unit_id": "...", "state_ref": {"path": "..."}}
    the next active unit must already be launched and its id must appear
    in the referenced state file; a record that would leave zero running
    units is not accepted.
  - birth_tracks: {"sibling_search": ..., "promotion": ..., "combination": ...}
    each track is either {"unit": "...", "ref": {"path": "..."}} or
    {"not_applicable_reason": "..."}; both together is a contradiction.

Milestone profile (--profile milestone): everything shared above, plus
stage / registration_id / premise_ref / root_cause / self_audit_ref /
self_audit_values (freshness rules: every value needs a run_id and a
measured_at, carried-over values must be declared, state values may not
be carried over, cumulative values may not be written by the author) /
instrument_block + instrument_context / disposition_detail /
record_state / distillation_declaration / judgments_declaration /
self_audit_change_declaration. The instrument block is verified by
re-generating it from instrument_context with a sibling module named
milestone_instrument.py placed next to this script; that module is an
optional, deployment-specific dependency - without it the milestone
profile reports itself unavailable instead of guessing. All other
profiles are standard-library only and self-contained.

Path resolution: absolute paths as-is, ~/ expands to the home directory,
relative paths resolve against the record file's directory.
The prevention ledger location comes from --prevention-ledger or the
PREVENTION_LEDGER environment variable.
"""

import hashlib
import json
import os
import re
import sys

VERSION = "1.0.0"

SIX_VERBS = ["使用", "改良", "強化", "統合", "整理", "退役",
             "use", "improve", "strengthen", "integrate", "organize", "retire"]

# The instrument-block generator lives next to this file and is versioned together with it; it forms part of the measuring tool itself.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import milestone_instrument
except ImportError:  # required only for the milestone profile
    milestone_instrument = None

# The substance yardstick (has_six_verb_judgment / resolve_distill_path)
# is inlined below so this file is self-contained; it is the same logic as
# prevention-ledger-check.py. Keep the two in sync when either changes.
class _Substance:  # namespace shim so call sites stay unchanged
    pass
_prevention_check = _Substance()


HOME = os.path.expanduser("~")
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
    for token, ws in SUBSTANCE_LANE_WORKSPACES:
        if token in lane:
            cands.append(os.path.join(HOME, ws, os.path.basename(p)))
    return next((c for c in cands if os.path.exists(c)), None)



_Substance.has_six_verb_judgment = staticmethod(has_six_verb_judgment)
_Substance.resolve_distill_path = staticmethod(resolve_distill_path)
SUBSTANCE_LANE_WORKSPACES = []


def evaluator_info():
    """Evaluator integrity: record the versions and hashes of the gate
    and the generator in the acceptance record. Code edited from the
    author's context will no longer match the hashes known to the
    acceptance ledger."""
    def sha(path):
        try:
            with open(path, "rb") as f:
                return hashlib.sha256(f.read()).hexdigest()
        except OSError:
            return None
    info = {"gate": {"file": "closure-gate.py", "version": VERSION,
                     "sha256": sha(os.path.abspath(__file__))},
            "instrument": None,
            "substance_checker": None}
    info["substance_checker"] = {
        "file": "closure-gate.py (inlined)",
        "sha256": sha(os.path.abspath(__file__)),
    }
    if milestone_instrument is not None:
        info["instrument"] = {
            "file": "milestone_instrument.py",
            "version": milestone_instrument.VERSION,
            "sha256": milestone_instrument.self_sha256(),
        }
    return info

# Surface forms of each verb, used when checking that a judgment is actually recorded
VERB_PATTERNS = {
    "使用": r"使用|\buse\b|\bused\b",
    "改良": r"改良|\bimprov\w*",
    "強化": r"強化|\bstrengthen\w*",
    "統合": r"統合|\bintegrat\w*",
    "整理": r"整理|\borganiz\w*",
    "退役": r"退役|\bretir\w*",
    "use": r"使用|\buse\b|\bused\b",
    "improve": r"改良|\bimprov\w*",
    "strengthen": r"強化|\bstrengthen\w*",
    "integrate": r"統合|\bintegrat\w*",
    "organize": r"整理|\borganiz\w*",
    "retire": r"退役|\bretir\w*",
}

_text_cache = {}


def resolve_path(raw, base_dir):
    if not raw or not isinstance(raw, str):
        return None
    p = os.path.expanduser(raw)
    if not os.path.isabs(p):
        p = os.path.join(base_dir, p)
    return os.path.normpath(p)


def read_text(path):
    if path in _text_cache:
        return _text_cache[path]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        text = None
    _text_cache[path] = text
    return text


def check_ref(ref, base_dir, label, default_anchor=None, reasons=None):
    """Check that the referenced path exists and that its contains anchor
    is present in the file. Returns success or failure."""
    if not isinstance(ref, dict) or not ref.get("path"):
        reasons.append(f"{label}: the reference has no path")
        return False
    path = resolve_path(ref["path"], base_dir)
    text = read_text(path)
    if text is None:
        reasons.append(f"{label}: the referenced file does not exist: {ref['path']}")
        return False
    anchor = ref.get("contains") or default_anchor
    if anchor and anchor not in text:
        reasons.append(
            f"{label}: anchor not found in the referenced file: {anchor!r} is not in {ref['path']}"
        )
        return False
    return True


def check_judgment(j, base_dir, idx, reasons):
    label = f"judgments[{idx}]"
    if not isinstance(j, dict):
        reasons.append(f"{label}: the judgment is not an object")
        return
    asset = j.get("asset")
    verb = j.get("verb")
    if not asset:
        reasons.append(f"{label}: asset is missing")
        return
    label = f"judgments[{idx}] ({asset})"
    if verb not in SIX_VERBS:
        reasons.append(
            f"{label}: verb {verb!r} is not one of the six verbs ({'/'.join(SIX_VERBS)})"
        )
        return
    ref = j.get("ref")
    if not isinstance(ref, dict) or not ref.get("path"):
        reasons.append(f"{label}: the judgment reference (ref.path) is missing")
        return
    path = resolve_path(ref["path"], base_dir)
    text = read_text(path)
    if text is None:
        reasons.append(f"{label}: the referenced file does not exist: {ref['path']}")
        return
    anchor = ref.get("contains") or asset
    pattern = re.compile(VERB_PATTERNS[verb])
    # A judgment counts as recorded when the asset anchor and the verb appear on the same line
    for line in text.splitlines():
        if anchor in line and pattern.search(line):
            return
    reasons.append(
        f"{label}: no line of the referenced file contains both the anchor "
        f"{anchor!r} and the verb {verb!r} on the same line: {ref['path']}"
    )


def verify_record(record, base_dir):
    reasons = []
    if not isinstance(record, dict):
        return ["the record is not a JSON object"]

    unit = record.get("unit")
    unit_key = record.get("unit_key") or unit
    if not unit:
        reasons.append("unit: the unit name is missing")
    if not record.get("result"):
        reasons.append("result: the result summary is missing")

    # (a)+(b) Verification evidence
    evidence = record.get("evidence_refs")
    if not evidence:
        reasons.append("evidence_refs: no reference to verification evidence")
    else:
        for i, ref in enumerate(evidence):
            check_ref(ref, base_dir, f"evidence_refs[{i}]", reasons=reasons)

    # Distillation (the record file must exist and mention this unit)
    dist = record.get("distillation_ref")
    if not dist:
        reasons.append("distillation_ref: no reference to a distillation record")
    else:
        check_ref(
            dist, base_dir, "distillation_ref",
            default_anchor=unit_key, reasons=reasons,
        )

    # Six-verb judgment for each asset
    judgments = record.get("judgments")
    if judgments is None:
        reasons.append("judgments: no six-verb judgment per asset")
    elif len(judgments) == 0:
        decl = record.get("judgments_declaration")
        if not decl:
            reasons.append(
                "judgments: judgments is empty, and there is no explicit "
                "reference declaring no judgment (judgments_declaration)"
            )
        else:
            check_ref(decl, base_dir, "judgments_declaration", reasons=reasons)
    else:
        for i, j in enumerate(judgments):
            check_judgment(j, base_dir, i, reasons)

    # Inventory of decision points
    dps = record.get("decision_points")
    if dps is None:
        decl = record.get("decision_points_declaration")
        if not decl or not str(decl.get("basis") or "").strip():
            reasons.append(
                "decision_points: no inventory of decision points, and no explicit "
                "declaration of none (the basis of decision_points_declaration)"
            )
    elif len(dps) == 0:
        reasons.append("decision_points: the inventory is empty (declare 'none' explicitly with a declaration)")
    else:
        for i, dp in enumerate(dps):
            if not isinstance(dp, dict) or not dp.get("point"):
                reasons.append(f"decision_points[{i}]: point is missing")
                continue
            presented = dp.get("presented")
            if presented not in ("options", "suggestion", "none"):
                reasons.append(
                    f"decision_points[{i}]: presented must be options|suggestion|none"
                )
            elif presented in ("none",) and not str(dp.get("reason") or "").strip():
                reasons.append(
                    f"decision_points[{i}]: presented is 'none' but no reason is given"
                )

    # Reference to the prevention ledger.
    # The start entry written to the ledger before the work began must exist
    # and be bound to this unit. A closure without the reference is not accepted.
    prev = record.get("prevention_ref")
    if not prev or not isinstance(prev, dict) or not prev.get("id"):
        reasons.append(
            "prevention_ref: no reference (id) to a start entry in the prevention ledger"
        )
    else:
        ledger_path = os.environ.get("PREVENTION_LEDGER", "")
        # A single id may have more than one start entry (if id assignment collided),
        # so do not stop at the first one: judge by whether a start entry whose unit matches exists
        candidates = []
        # In the same pass, also collect disposition rows and the lane mapping (for the substance check).
        # Rows are classified the same way the prevention checker builds its population:
        # a row with anticipated is a start entry, a row whose status is one of the three
        # dispositions is a disposition row, and for the same id the last disposition row wins.
        disposition = None
        lane_by_id = {}
        try:
            with open(ledger_path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        ent = json.loads(line)
                    except Exception:
                        continue
                    if ent.get("anticipated") is not None and ent.get("id"):
                        lane_by_id.setdefault(
                            ent.get("id"),
                            str(ent.get("lane") or "").lower())
                    if ent.get("id") == prev.get("id") and "status" in ent \
                            and ent.get("anticipated") is not None:
                        candidates.append(ent)
                    elif ent.get("id") == prev.get("id") \
                            and ent.get("status") in (
                                "prevented", "pointed_out", "no_incident"):
                        disposition = ent
        except OSError:
            candidates = []
        if not candidates:
            reasons.append(
                f"prevention_ref: no start entry with this id exists in the prevention ledger: "
                f"{prev.get('id')}"
            )
        elif not any(c.get("unit") == unit_key for c in candidates):
            units = "/".join(str(c.get("unit")) for c in candidates)
            reasons.append(
                f"prevention_ref: the unit of the prevention-ledger entry "
                f"({units}) does not match unit_key ({unit_key})"
            )
        elif disposition is not None \
                and disposition.get("status") == "prevented":
            # Substance check on the distillation.
            # Applies only when a prevented disposition exists and carries a distill_ref,
            # and only when the target resolves and its text can be read: reject if no
            # six-verb judgment is present. When the target cannot be resolved or read,
            # the prevention checker's own findings (missing / unverifiable target)
            # count it separately, so it is not counted here (the same dividing
            # line as that checker's scan_distill_substance).
            distill_ref = str(disposition.get("distill_ref") or "")
            if distill_ref:
                if True:
                    dpath = _prevention_check.resolve_distill_path(
                        prev.get("id"), distill_ref, lane_by_id)
                    if dpath is not None:
                        dtext = read_text(dpath)
                        if dtext is not None and not \
                                _prevention_check.has_six_verb_judgment(dtext):
                            reasons.append(
                                "prevention_ref: the distillation target of the prevented disposition "
                                "contains no six-verb judgment (a form-only disposition): "
                                f"{prev.get('id')} -> {distill_ref}"
                            )

    # Reflection into connected destinations
    reflections = record.get("reflection_refs")
    if not reflections:
        reasons.append("reflection_refs: no references to reflection into connected destinations")
    else:
        for i, ref in enumerate(reflections):
            if not isinstance(ref, dict) or not ref.get("destination"):
                reasons.append(f"reflection_refs[{i}]: destination is missing")
                continue
            check_ref(
                ref, base_dir, f"reflection_refs[{i}] ({ref['destination']})",
                default_anchor=unit_key, reasons=reasons,
            )

    return reasons


# Canonical keys for the birth tracks and the names accepted for each
BIRTH_TRACKS = {
    "sibling_search": ("sibling_search",),
    "promotion": ("promotion",),
    "combination": ("combination",),
}


def verify_lane_record(record, base_dir):
    """Verify a lane-profile record.

    On top of the usual closure bundle (verify_record), this requires
    (a) the launch of the next active unit together with its state
    evidence, and (b) for each of the three birth tracks, either a
    reference to the unit that carried it out or a reason it does not
    apply. Returns the list of reasons (empty means accept).
    """
    reasons = verify_record(record, base_dir)
    if not isinstance(record, dict):
        return reasons

    # (a) The next active unit must already be launched, and its state evidence is checked against the real file
    nau = record.get("next_active_unit")
    if not isinstance(nau, dict):
        reasons.append(
            "next_active_unit: no record that the next active unit was launched "
            "(a record that would leave zero running units after closure is not accepted)")
    else:
        unit_id = nau.get("unit_id")
        if not isinstance(unit_id, str) or not unit_id.strip():
            reasons.append("next_active_unit: the launched unit's identifier (unit_id) is missing")
        state_ref = nau.get("state_ref")
        if not isinstance(state_ref, dict) or not state_ref.get("path"):
            reasons.append(
                "next_active_unit: no reference to state evidence (state_ref.path)")
        elif isinstance(unit_id, str) and unit_id.strip():
            # Mechanically check that the unit id actually appears in the referenced file
            check_ref(state_ref, base_dir, "next_active_unit.state_ref",
                      default_anchor=unit_id, reasons=reasons)

    # (b) Birth tracks (sibling search / promotion / combination)
    tracks = record.get("birth_tracks")
    if not isinstance(tracks, dict):
        reasons.append(
            "birth_tracks: no entries for the birth tracks (sibling search / promotion / combination)"
            "")
    else:
        for key, aliases in BIRTH_TRACKS.items():
            label = f"birth_tracks.{key}"
            entry = None
            for alias in aliases:
                if alias in tracks:
                    entry = tracks[alias]
                    break
            if entry is None:
                reasons.append(
                    f"{label}: the track has no entry (a reference to the unit that carried it out, "
                    "or an explicit not-applicable reason, is required)")
                continue
            if not isinstance(entry, dict):
                reasons.append(f"{label}: the track entry is not an object")
                continue
            ref = entry.get("ref")
            has_ref = isinstance(ref, dict) and bool(ref.get("path"))
            na_reason = entry.get("not_applicable_reason")
            has_na = isinstance(na_reason, str) and bool(na_reason.strip())
            if has_ref and has_na:
                reasons.append(
                    f"{label}: both an execution reference (ref) and a not-applicable reason "
                    "(not_applicable_reason) are present (contradiction)")
            elif has_ref:
                check_ref(ref, base_dir, f"{label}.ref",
                          default_anchor=entry.get("unit"), reasons=reasons)
            elif has_na:
                pass  # A not-applicable reason is stated explicitly
            else:
                reasons.append(
                    f"{label}: neither a reference to the unit that carried it out (ref) "
                    "nor a not-applicable reason (not_applicable_reason) is present")

    return reasons


DISPOSITION_TYPES = {
    "proceed": "proceed",
    "restructure": "restructure",
    "inventory": "inventory",
}
NONE_MARKERS = ("none", "None", "NONE")
VALUE_KINDS = ("state", "cumulative", "reference")


def _resolve_metric(block, metric_ref):
    """Look up a dotted path (for example parallelism.cpu_usage_pct) inside the instrument block."""
    cur = block
    for part in str(metric_ref).split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None, False
        cur = cur[part]
    return cur, True


def _number_in_text(value, text):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    forms = {str(value)}
    if isinstance(value, float):
        forms.add(repr(value))
        forms.add(("%f" % value).rstrip("0").rstrip("."))
        if value == int(value):
            forms.add(str(int(value)))
    return any(f and f in text for f in forms)


def verify_milestone_record(record, base_dir):
    """Verify a milestone-profile record. Returns (reasons, notes): a
    non-empty reasons list means reject; notes hold consequences and
    advice that are not rejections."""
    reasons, notes = [], []
    if not isinstance(record, dict):
        return ["the record is not a JSON object"], notes
    if milestone_instrument is None:
        return ["milestone_instrument.py could not be loaded (the milestone profile cannot run)"], notes

    unit = record.get("unit")
    unit_key = record.get("unit_key") or unit
    if not unit:
        reasons.append("unit: the unit name is missing")

    # Binding of stage and cycle
    if not record.get("stage"):
        reasons.append("stage: no stage identifier")
    if not record.get("registration_id"):
        reasons.append("registration_id: no registration id for the silence-detection schedule")

    # Premise: a reading of the real thing
    premise = record.get("premise_ref")
    if not premise:
        reasons.append("premise_ref: no reference to a record of the premise (a reading of the real thing)")
    else:
        check_ref(premise, base_dir, "premise_ref",
                  default_anchor=unit_key, reasons=reasons)

    # (1) Root cause and countermeasure (an explicit none is also existence-checked)
    rc = record.get("root_cause")
    if not isinstance(rc, dict) or not rc.get("statement"):
        reasons.append("root_cause: the root-cause-and-countermeasure element (statement) is missing")
    else:
        stmt = str(rc["statement"]).strip()
        ref = rc.get("ref")
        if any(stmt.startswith(m) for m in NONE_MARKERS):
            if not ref:
                reasons.append(
                    "root_cause: no reference (ref) for the explicit 'none' statement")
            else:
                check_ref(ref, base_dir, "root_cause.ref", reasons=reasons)
        elif ref:
            check_ref(ref, base_dir, "root_cause.ref", reasons=reasons)

    # Record state (in progress / completed) - decides whether an explicit none is acceptable
    rs = record.get("record_state")
    if rs == "in_progress":
        in_progress = True
    elif rs == "completed":
        in_progress = False
    else:
        in_progress = None
        reasons.append(
            "record_state: no record-state declaration (in_progress / completed)")

    # (2) Distillation - a real reference, or (completed records only) a grounded none declaration
    dist = record.get("distillation_ref")
    dist_decl = record.get("distillation_declaration")
    dist_none = False    # whether the record claims none for this element
    dist_none_ok = True  # whether that none claim is in an acceptable form
    if dist and dist_decl:
        reasons.append(
            "distillation: both distillation_ref and a 'none' declaration "
            "(distillation_declaration) are present (contradiction)")
        check_ref(dist, base_dir, "distillation_ref",
                  default_anchor=unit_key, reasons=reasons)
    elif dist:
        check_ref(dist, base_dir, "distillation_ref",
                  default_anchor=unit_key, reasons=reasons)
    elif isinstance(dist_decl, dict):
        dist_none = True
        status = str(dist_decl.get("status") or "")
        if status != "none":
            reasons.append(
                f"distillation_declaration: status {status!r} is "
                "not in the form of a 'none' declaration (none)")
            dist_none_ok = False
        if in_progress:
            reasons.append(
                "distillation_declaration: at an in-progress milestone, 'none' is "
                "not an acceptable value (once there has been progress, element (2) always "
                "has a subject; write a denial as a grounded judgment statement in substance)")
            dist_none_ok = False
        basis = dist_decl.get("basis")
        if not isinstance(basis, str) or not basis.strip():
            reasons.append(
                "distillation_declaration: no basis for the 'none' claim (basis: "
                "what was checked to conclude there is none) - an ungrounded "
                "'none' claim is not accepted")
            dist_none_ok = False
        decl_ref = dist_decl.get("ref")
        if decl_ref:
            check_ref(decl_ref, base_dir, "distillation_declaration.ref",
                      reasons=reasons)
    elif dist_decl is not None:
        reasons.append("distillation_declaration: the declaration is not an object")
        dist_none, dist_none_ok = True, False
    else:
        reasons.append(
            "distillation_ref: no reference to a distillation record, and no 'none' declaration "
            "(distillation_declaration) either")

    # (3) Six-verb judgment per asset - when empty, a grounded declaration is required,
    # and at an in-progress milestone an empty set is not accepted at all
    judgments = record.get("judgments")
    judg_none = False
    judg_none_ok = True
    if judgments is None:
        reasons.append("judgments: no six-verb judgment per asset")
    elif len(judgments) == 0:
        judg_none = True
        decl = record.get("judgments_declaration")
        if not decl:
            reasons.append(
                "judgments: judgments is empty, and there is no explicit "
                "reference declaring no judgment (judgments_declaration)")
            judg_none_ok = False
        else:
            check_ref(decl, base_dir, "judgments_declaration", reasons=reasons)
            basis = decl.get("basis") if isinstance(decl, dict) else None
            if not isinstance(basis, str) or not basis.strip():
                reasons.append(
                    "judgments_declaration: no basis (basis) for the 'no judgment' claim"
                    " - an ungrounded 'none' claim is not accepted")
                judg_none_ok = False
        if in_progress:
            reasons.append(
                "judgments: at an in-progress milestone, 'none' (an empty judgment set) is "
                "not an acceptable value (once there has been progress, at least a 'use' "
                "judgment exists)")
            judg_none_ok = False
    else:
        for i, j in enumerate(judgments):
            check_judgment(j, base_dir, i, reasons)
    reflections = record.get("reflection_refs")
    if not reflections:
        reasons.append("reflection_refs: no references to reflection into connected destinations")
    else:
        for i, ref in enumerate(reflections):
            if not isinstance(ref, dict) or not ref.get("destination"):
                reasons.append(f"reflection_refs[{i}]: destination is missing")
                continue
            check_ref(ref, base_dir,
                      f"reflection_refs[{i}] ({ref['destination']})",
                      default_anchor=unit_key, reasons=reasons)

    # (4) Structural self-audit - the record and its numbers must exist
    sa_ref = record.get("self_audit_ref")
    if not sa_ref:
        reasons.append("self_audit_ref: no reference to the record of item 4 (structural self-audit)")
    else:
        ok = check_ref(sa_ref, base_dir, "self_audit_ref", reasons=reasons)
        if ok:
            text = read_text(resolve_path(sa_ref["path"], base_dir))
            if text is not None and not re.search(r"\d", text):
                reasons.append(
                    "self_audit_ref: the referenced file contains no number at all (measured values must exist)")

    # Cross-check the change/pattern declaration of (4) against the none declarations of (2) and (3)
    chg = record.get("self_audit_change_declaration")
    if not isinstance(chg, dict) \
            or not isinstance(chg.get("has_change_or_pattern"), bool):
        reasons.append(
            "self_audit_change_declaration: no declaration of whether the (4) self-audit "
            "found a change or a pattern (has_change_or_pattern: true|false)")
    elif chg["has_change_or_pattern"]:
        if dist_none and not dist_none_ok:
            reasons.append(
                "mismatch: the (4) self-audit describes a change or a reusable pattern, "
                "but the (2) distillation is a 'none' that is not in an acceptable form "
                "(a mismatch of form and content)")
        if judg_none and not judg_none_ok:
            reasons.append(
                "mismatch: the (4) self-audit describes a change or a reusable pattern, "
                "but the (3) six-verb judgment is a 'none' that is not in an acceptable form "
                "(a mismatch of form and content)")

    # (a) Instrument block - hash binding and regeneration check of derived values
    block = record.get("instrument_block")
    context = record.get("instrument_context")
    regenerated = None
    if not isinstance(block, dict) or not block:
        reasons.append("instrument_block: no instrument block "
                       "(a block generated by the acceptance side's instrument is required)")
        block = None
    if not isinstance(context, dict) or not context:
        reasons.append("instrument_context: no input for generating the instrument block "
                       "(regeneration check is impossible)")
        context = None
    if block is not None and context is not None:
        gen = block.get("generator") or {}
        if gen.get("version") != milestone_instrument.VERSION:
            reasons.append(
                f"instrument_block: the generator version {gen.get('version')!r} does "
                f"not match the current generator {milestone_instrument.VERSION}")
        if gen.get("sha256") != milestone_instrument.self_sha256():
            reasons.append(
                "instrument_block: the generator hash does not match the current generator "
                "(the generator may have been rewritten after generation)")
        if block.get("content_sha256") != milestone_instrument.content_hash(block):
            reasons.append(
                "instrument_block: content_sha256 does not match the block's content "
                "(the block may have been altered after generation)")
        regenerated = milestone_instrument.generate(
            context, record=record, base_dir=base_dir)
        dv_sub = milestone_instrument.derived_view(block)
        dv_reg = milestone_instrument.derived_view(regenerated)
        if dv_sub != dv_reg:
            keys = [k for k in milestone_instrument.DERIVED_KEYS
                    if dv_sub.get(k) != dv_reg.get(k)]
            reasons.append(
                "instrument_block: derived values that do not match regeneration: "
                + ", ".join(keys)
                + " (numbers written by the implementing side are not treated as milestone numbers)")

    # (b) Freshness rules - checking self_audit_values
    values = record.get("self_audit_values")
    run_ids = set()
    if block is not None:
        run_ids = set(block.get("run_ids_current_period") or [])
    if values is None:
        reasons.append("self_audit_values: no structured declaration of the item-4 numbers")
    elif not isinstance(values, list) or not values:
        reasons.append("self_audit_values: not a single item-4 number is declared")
    else:
        for i, v in enumerate(values):
            label = f"self_audit_values[{i}]"
            if not isinstance(v, dict):
                reasons.append(f"{label}: the declaration is not an object")
                continue
            name = v.get("name") or f"#{i}"
            label = f"self_audit_values[{i}] ({name})"
            if not v.get("name"):
                reasons.append(f"{label}: name is missing")
            val = v.get("value")
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                reasons.append(f"{label}: no number (value)")
            kind = v.get("kind")
            if kind not in VALUE_KINDS:
                reasons.append(
                    f"{label}: kind {kind!r} is not one of "
                    "state/cumulative/reference")
                continue
            if kind == "cumulative":
                reasons.append(
                    f"{label}: cumulative values come only from the instrument block; the implementing side cannot write them")
                continue
            if not v.get("run_id"):
                reasons.append(
                    f"{label}: no run id (run_id) (a bare number is rejected)")
            if not v.get("measured_at"):
                reasons.append(f"{label}: no measurement time (measured_at)")
            carried = v.get("carried_over")
            if carried is False:
                if v.get("run_id") and block is not None \
                        and v["run_id"] not in run_ids:
                    reasons.append(
                        f"{label}: run id {v['run_id']!r} is not among this period's run ids "
                        "(it cannot be treated as a value re-measured this period)")
            elif carried is True:
                if kind == "state":
                    reasons.append(
                        f"{label}: state values cannot be carried over (only this period's measurements)")
            else:
                reasons.append(
                    f"{label}: no explicit carried_over flag (declaring whether the value is "
                    "carried over is required)")

    # Consequences of the freshness ratio (kept in notes as acceptance-side consequences, not rejections)
    if block is not None and isinstance(block.get("freshness_ratio"), (int, float)):
        ratio = block["freshness_ratio"]
        if ratio < 1.0:
            notes.append(
                f"freshness ratio {ratio} < 1.0: conclusions of item 4 that rest on carried-over numbers are "
                "treated as not performed (an acceptance-side consequence)")
        if ratio < 0.8:
            notes.append(
                "freshness ratio below 0.8: when this applies at two consecutive milestones, the milestone "
                "period is halved and the record is automatically enrolled in the top review tier (enforced on the acceptance side)")

    # (5) Milestone disposition - content conditions on disposition_detail
    disp = record.get("disposition_detail")
    if not isinstance(disp, dict) or not disp.get("type"):
        reasons.append("disposition_detail: no content for item 5 (the milestone disposition)")
    else:
        dtype = DISPOSITION_TYPES.get(str(disp.get("type")))
        if dtype is None:
            reasons.append(
                f"disposition_detail: the disposition type {disp.get('type')!r} is "
                "not one of proceed/restructure/inventory")
        elif dtype == "proceed":
            # (d) Condition 1: every item from the previous round is closed, with evidence
            if block is not None:
                instr = block.get("instructions") or {}
                if instr.get("open", 0) != 0:
                    reasons.append(
                        "disposition_detail: 'proceed' was chosen, but instructions from the previous round "
                        f"are still open ({instr.get('open')} items) "
                        "(condition 1 for 'proceed' is not met)")
            # (d) Condition 2: one line considering and rejecting the most likely change, tied to a number
            cc = disp.get("change_considered")
            if not isinstance(cc, dict) or not cc.get("candidate") \
                    or not cc.get("reason"):
                reasons.append(
                    "disposition_detail: no line for condition 2 of 'proceed' (the most likely change "
                    "considered and rejected in one line)")
            elif block is not None:
                metric_ref = cc.get("metric_ref")
                if not metric_ref:
                    reasons.append(
                        "disposition_detail: the rejection line has no link to a number in the instrument block "
                        "(metric_ref)")
                else:
                    mval, found = _resolve_metric(block, metric_ref)
                    if not found:
                        reasons.append(
                            f"disposition_detail: metric_ref {metric_ref!r} does "
                            "not exist in the instrument block")
                    elif not _number_in_text(
                            mval, f"{cc.get('candidate', '')} {cc.get('reason', '')}"):
                        reasons.append(
                            "disposition_detail: the text of the rejection line does not contain the linked number "
                            f"({metric_ref} = {mval})")
        elif dtype == "restructure":
            if not disp.get("change_description"):
                reasons.append(
                    "disposition_detail: 'restructure' was chosen but the change is not described")
        elif dtype == "inventory":
            waits = disp.get("waits")
            if not waits:
                reasons.append(
                    "disposition_detail: 'inventory' was chosen but there is no list of waits")
            else:
                for i, w in enumerate(waits):
                    if not isinstance(w, dict) or not w.get("item"):
                        reasons.append(f"disposition_detail.waits[{i}]: the wait has no subject item")
                    elif isinstance(w.get("minutes"), bool) \
                            or not isinstance(w.get("minutes"), (int, float)):
                        reasons.append(
                            f"disposition_detail.waits[{i}]: the number of minutes stopped is not a number")

    # (d) Escalation condition for consecutive no-change milestones (the gate checks; the acceptance procedure enforces)
    if block is not None and isinstance(block.get("no_change_streak"), int) \
            and block["no_change_streak"] >= 3:
        notes.append(
            f"no-change streak {block['no_change_streak']} has reached the escalation condition (3 in a row): "
            "escalate automatically to a milestone gate reviewed by a reviewer who did not write the plan "
            "(enforced on the acceptance side)")

    return reasons, notes


def main(argv):
    args = [a for a in argv[1:]]
    if "--prevention-ledger" in args:
        i = args.index("--prevention-ledger")
        os.environ["PREVENTION_LEDGER"] = args[i + 1]
        args = args[:i] + args[i + 2:]
    profile = "closure"
    if "--profile" in args:
        i = args.index("--profile")
        profile = args[i + 1]
        args = args[:i] + args[i + 2:]
        if profile not in ("closure", "milestone", "lane"):
            print(f"unknown profile: {profile}", file=sys.stderr)
            return 2
    files = []
    if "--dir" in args:
        d = args[args.index("--dir") + 1]
        files = sorted(
            os.path.join(d, f) for f in os.listdir(d) if f.endswith(".json")
        )
    else:
        files = [a for a in args if not a.startswith("--")]
    if not files:
        print("usage: closure-gate.py [--profile closure|milestone|lane] "
              "[--prevention-ledger LEDGER.jsonl] "
              "RECORD.json [...] | --dir DIR", file=sys.stderr)
        return 2

    results = []
    any_reject = False
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as f:
                record = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(json.dumps(
                {"record_file": fp, "verdict": "error",
                 "reasons": [f"the record could not be loaded: {e}"]},
                ensure_ascii=False))
            any_reject = True
            continue
        base_dir = os.path.dirname(os.path.abspath(fp))
        if profile == "milestone":
            reasons, notes = verify_milestone_record(record, base_dir)
        elif profile == "lane":
            reasons, notes = verify_lane_record(record, base_dir), []
        else:
            reasons, notes = verify_record(record, base_dir), []
        verdict = "accept" if not reasons else "reject"
        if reasons:
            any_reject = True
        results.append({
            "record_file": fp,
            "profile": profile,
            "unit": record.get("unit"),
            "verdict": verdict,
            "reasons": reasons,
            "notes": notes,
            "evaluator": evaluator_info(),
        })

    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    n_acc = sum(1 for r in results if r["verdict"] == "accept")
    print(f"# summary: {len(results)} records, accept={n_acc}, "
          f"reject={len(results) - n_acc}", file=sys.stderr)
    return 1 if any_reject else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
