# Designing satisfiable acceptance gates

A procedure document: how to write an acceptance gate (a predicate that
decides whether a stage of work passed) so that the gate can actually pass
on the real target, and so that a failure is attributable to the work, the
baseline, or the gate itself.

## 1. Prove the predicate can pass before work starts

- Write the predicate against the state the target will actually be in when
  it is judged, and name whether that state is live, frozen, snapshotted or
  cut over.
- Require exact equality only between two frozen states, or after the
  cutover that stops the source from moving.
- Judge a copy of a live source by a stated tolerance, a bounded lag or a
  reconciliation rule, never by a zero difference that normal live change
  makes impossible.
- Construct one concrete passing example from real current values before
  issuing the predicate, and keep that example with the gate definition.
- Treat a predicate with no constructible passing example as a defect in
  the predicate, and repair it before any worker is judged by it.

## 2. Fix the baseline and the intended delta

- Enumerate the intended changes before taking the baseline, including new
  files, changed settings, added services and deliberately different
  versions.
- Write the exclusions beside the baseline, naming each intended difference
  the comparison must not count as a failure and the reason it is intended.
- Separate materials and references from deliverables in the declaration,
  so paths handed over as reading matter are never extracted or judged as
  outputs.
- Name deliverables that live outside the work folder explicitly, with
  their real location, instead of assuming every output sits under one root.
- Re-derive the baseline from the primary records when the stage changes,
  rather than carrying a previous stage baseline forward by habit.

## 3. Match the declaration to the gate population

- Make the declared artifact list and the gate population the same list,
  generated from one source, so nothing declared escapes the gate and
  nothing undeclared enters it.
- State the file kinds, locations and shapes the gate accepts, and check
  that every declared artifact matches that shape before the gate runs.
- Count declared, landed and unchanged artifacts separately, because an
  artifact that exists but did not change is not evidence the work happened.
- Bind each gate row to the sentence of the instruction or acceptance
  source it derives from, and drop rows with no such sentence.

## 4. Dry-run the gate in both directions

- Run the gate once on a known-good sample and once on a known-bad sample
  before it judges real work, and record both results.
- Feed the dry run data in the real shape, including line endings, path
  forms, version strings and empty or blank fields.
- Classify a gate failure by its cause before acting on it, separating a
  real work defect from an unsatisfiable predicate, a wrong baseline and a
  declaration mismatch.
- Repair a defective predicate openly by versioning it with the reason
  recorded, and never loosen the yardstick silently to turn a failure into
  a pass.
- Report a predicate defect as its own finding with its repair, instead of
  sending the work back as if the worker had failed.

## Alternatives

- Shrink the gate to the few rows that decide the stage when a long row
  list keeps producing shape failures, and move the rest to a recorded
  observation list.
- Reuse a predicate that already passed a dry run on the same target shape
  instead of authoring a new one for each stage.

See also `closure-gate.py` in this folder for a gate implementation that
verifies a closure bundle against the real referenced files.
