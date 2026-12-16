# Contributing

Thank you for considering a contribution. This repository publishes an adoption kit for operating a personal AI agent, two defect-handling skill documents, and reference-implementation scripts. Contributions of every kind are welcome: issue reports, discussion of the designs, documentation fixes, and script changes.

Japanese: [CONTRIBUTING.ja.md](CONTRIBUTING.ja.md)

## Reporting issues

Open an issue with the following, as far as you can provide them:

- What you expected, and what you found instead
- For a document: the file name, the section, and the passage in question
- For a script: the steps that reproduce the problem, the smallest input that shows it, and your environment (Python version and operating system)
- The version of this repository you were reading or running

## Proposing changes

- For a large change, open an issue first and let the direction be settled before writing.
- Keep each pull request focused on one topic. Separate unrelated changes into separate pull requests.
- Describe in the pull request what you changed and why, and how you verified it.
- The kit documents are the specification and the scripts under `scripts/` implement the mechanisms they specify. If a change alters behavior described in the documents, update the documents in the same pull request.

## This kit's update rules

These rules are part of what this repository publishes, and contributions follow them as well.

- **Keep everything generalized.** Contributions contain generalized designs, procedures, and judgment criteria only. Real personal names, email addresses, internal identifiers, the configuration or operational records of a specific deployment, and measured values from a specific environment are excluded. Examples are fictional and marked as such.
- **Paraphrase counts as inclusion.** Material that restates a real decision, event, or record in different words is treated the same as quoting it. When you add an example, check it at the level of content against real records you know of, and keep it fictional in substance as well as in wording.
- **Update both languages together.** The kit and this repository's main documents are maintained in Japanese and English in parallel, with the same heading structure in both. When you change one, change the other so the sections stay in correspondence, and verify both with the same checks.
- **Claims match the implementation.** Anything a document states about what is included — counts, section ranges, the presence of a script — is verified against the actual files before the change is proposed. A claim that the implementation does not back is weakened or removed, and stays out until the implementation catches up.
- **Procedures are written to be followed as written.** Steps for adopting the kit or running a script are written so that a reader with no prior context can follow them exactly. When a procedure changes, the documents that state it are updated together so the statements agree.

## License

By contributing, you agree that your contributions are licensed under the MIT License, the same license as this repository.
