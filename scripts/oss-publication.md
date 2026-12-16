# Publishing a generalized open-source repository

A procedure document: how to turn an internal system's knowledge into a
public repository whose claims are true, whose examples run, and which
contains nothing from the source environment.

## 1. Fix the scope before building

- Treat words such as "all", "everything" or "the whole knowledge" as a
  scope contract covering documents, runnable code, examples,
  configuration and update rules, unless the owner narrows it.
- Inventory the real source first and map every source file or mechanism
  to a disposition of included, generalized or excluded with a reason;
  start building only when unmapped items are zero.
- Proceed inside the decided scope without asking again for each
  generalization choice, and reserve a fresh decision for making the
  repository public, sending it outside, or another irreversible step.
- Read a few comparable open-source READMEs in full before drafting, and
  borrow their ordinary structure rather than inventing a house format.

## 2. Build the product surface

- Set the repository About description and topics, and read them back on
  the landing page before reporting them done.
- Open the README with a one-line pitch, then positive feature statements
  that name what the mechanism enforces or makes possible, then an
  overview, document index, status and license.
- Keep negative definitions such as "what this is not" out of headings and
  feature copy, and state boundaries by naming the responsible component
  instead.
- Include runnable generalized code and at least one minimal example when
  the scope is the whole system or its knowledge, and do not defer code to
  a later stage on your own staging judgment.
- Keep every requested language edition at the same structure and claim
  strength, and check headings and feature lists across editions before
  release.

## 3. Generalize every surface

- Apply identifier scans and an independent paraphrase collation to
  documents, code, comments, docstrings, examples, configuration defaults
  and test fixtures alike. Comments and docstrings are part of the
  collation population from the start: a private name or an internal
  history note left in a comment is a leak, not a detail.
- Extend the same collation to material added after an earlier surface
  passed, because a gate passed by documents does not cover code added
  later.
- Treat the builder's scan report as a claim to verify, and have a
  separate context compare the public copy against the private source for
  paraphrased decisions, defaults, vocabularies and structure.
- Replace private values with configuration or empty defaults, and remove
  slogans, internal key names, host-specific text and tool lists that only
  make sense in the source environment.

## 4. Prove claims against the implementation

- Build a claim matrix that ties each README and design claim to the code
  path that enforces it and to a test that would fail if the claim were
  false.
- Attack each gate claim from the negative side with inputs such as
  negated approvals, wrong identifiers, missing closure conditions,
  triggers in every supported language, optional or disabled checks,
  shared state across parallel units, and restart in the middle of a
  pending decision.
- Check that diagrams, README flow, design text and code agree on the
  order of approval, action, closure and reporting, and fix the odd one
  out rather than describing around it.
- Downgrade or remove any claim the implementation does not enforce, and
  never let a check that only records stand in for a blocking gate in the
  copy.
- Separate findings into repository-side fixes and core design questions
  when reporting a critique, so wording, samples and dependency fixes are
  not blocked by deeper design decisions and design defects are not
  hidden as documentation issues.

## 5. Declare dependencies and ship loadable samples

- Pin every non-standard-library dependency exactly (`==`) in
  `requirements.txt`; keep development/test-only tools in
  `requirements-dev.txt`. If the code is standard-library only, say so in
  the README instead of shipping an empty requirements file.
- Ship a sample configuration (`*.example.*`) for every script that reads
  a configuration file, and verify with the real loader that the sample
  loads. A sample that does not load is not shipped.
- Write the README so a stranger can run everything from it alone: where
  each input file goes, its format, the exact commands, and the expected
  output.

## 6. Run it as a stranger would

- Clone or copy the staged repository into a clean location (a fresh
  virtual environment) and run the documented install, example, self-test
  and test commands from there with only declared dependencies.
- Load every shipped example configuration through the real loader, and
  declare every tool the default checks invoke, including test runners,
  in the matching dependency file.
- Pin versions exactly when the documents claim pinned versions, and
  record the versions actually resolved in the verification run.
- Confirm continuous integration actually started and passed on the
  pushed commit, and report a billing, quota or permission block as not
  yet verified rather than as a pass.

## 7. Publish and read back

- Sync the verified staging tree, compare remote and local file
  inventories and hashes, and read back the landing page, About, topics,
  README rendering and release tag after any visibility change.
- Report what remains in plain words first, split into repository-side
  items, design questions awaiting a decision, and external blocks, with
  the verification evidence for each finished item.

## Alternatives

- Ask an independent context to review the staged repository as a hostile
  first-time reader and to try to falsify each feature claim before
  publication.
- Publish privately first when the owner wants to inspect the product
  surface, and treat the private landing-page check as the rehearsal for
  the public one.
