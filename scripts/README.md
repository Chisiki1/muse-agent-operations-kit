# scripts/ — reference implementations / 参照実装

Mechanical checkers and procedure documents extracted from the Muse
agent-operations kit. Every script is generalized: no path, identifier or
threshold from any specific deployment is baked in — everything
environment-specific arrives as an argument, an environment variable or a
config file.

Muse エージェント運用キットから抽出した機械チェッカーと手順文書の参照実装。
固有のパス・識別子・閾値は一切埋め込まれておらず、環境固有の値は引数・
環境変数・設定ファイルで渡す。

## Requirements / 前提

- Python 3.10+ and bash (for `report-obligation-watch.sh`). Nothing else.
- **All scripts use only the Python standard library. There are no
  third-party dependencies, so no `requirements.txt` is shipped** (and no
  dev requirements either: the checks below run with the bare interpreter).
  / 全スクリプトは Python 標準ライブラリのみで動作するため、
  requirements.txt は同梱しない。

## Quick start / まず動かす

Run everything from this `scripts/` directory (the sample inputs live in
`examples/`). / この `scripts/` ディレクトリで実行する（サンプル入力は
`examples/` にある）。

```bash
cd scripts
python3 prevention-ledger-check.py --ledger examples/prevention-ledger.jsonl \
    --config prevention-check-config.example.json --out /tmp/s1.json
python3 handover-ledger-check.py --file examples/handover.jsonl --as-of 2024-02-01
PREVENTION_LEDGER=examples/prevention-ledger.jsonl \
    python3 closure-gate.py examples/closure/record.json
python3 reply-conformance-check.py --input examples/reply-items.json \
    --params reply-conformance-params.example.json \
    --state /tmp/scan-state.json --log /tmp/trial-log.md
python3 judgment-queue.py build --snapshot examples/snapshot.json \
    --xcheck examples/xcheck.json --queue /tmp/queue.jsonl
: > /tmp/consumptions.jsonl
python3 judgment-queue.py status --queue /tmp/queue.jsonl \
    --consumptions /tmp/consumptions.jsonl
WATCH_CONFIG=report-obligation-watch.example.env bash report-obligation-watch.sh
```

Expected results with the shipped samples / サンプルでの期待結果:

| Script | Expected output (summary) |
|---|---|
| prevention-ledger-check | `started 2 / disposed 1 / stale 1 / findings 1` (the stale entry PV-0002 is intentional in the sample) |
| handover-ledger-check | `total 2 / overdue 1 / findings 1`, with `OVERDUE: HO-0001` |
| closure-gate | one JSON line with `"verdict": "accept"`, exit code 0 |
| reply-conformance-check | JSON summary: `scanned 4, ok 2, candidate 1 (seq 13), held_new_chat 1` |
| judgment-queue build | `checks=3 added: judgment=2 auto=1 queue_total=3` |
| judgment-queue status | `queue_total=3 consumed=0 open=3` with the empty consumptions file created above; a consumption row (format below) whose `id` equals a queue row's `id` moves that row to consumed |
| report-obligation-watch | `WATCH_RESULT:{"decision":"wake", ... closed_unreported:unit-a1; unregistered_closed_units:1 ...}` |

## Each script / 各スクリプト

### prevention-ledger-check.py
Cross-checks a prevention ledger (start entries written *before* work,
disposition entries at closure) against acceptance records, a case log,
work surfaces and a handover ledger. Detects stale open entries,
dispositions without a case/distillation reference, form-only
distillations (no six-verb judgment in the referenced text), accepted
closures with no matching start entry, parse errors and more.
Inputs: `--ledger` (JSONL, required), `--config` (JSON; sample:
`prevention-check-config.example.json`), optional `--acceptance`,
`--case-log`, `--routed`, `--coverage`, `--out`, `--stale-hours`,
`--enforcement-from`.
予防台帳（作業前の開始エントリ＋閉鎖時の処分エントリ）を機械照合し、
滞留・参照欠落・形だけの蒸留・予防なき受理などを検出する。

### closure-gate.py
Acceptance gate for closure records: verifies the whole closure bundle
(result, evidence, distillation, six-verb judgments per asset, reflection
refs, decision points, prevention-ledger reference) against the real
referenced files. Profiles: `closure` (default), `lane` (adds a launched
next unit and birth tracks), `milestone` (adds an instrument block; needs
a deployment-specific sibling module `milestone_instrument.py`, and
reports itself unavailable without it). Exit 0 = all accept, 1 = reject,
2 = usage error. Ledger path: `--prevention-ledger` or `$PREVENTION_LEDGER`.
閉鎖レコードの束を参照先ファイルの実物で検証する受理ゲート。

### handover-ledger-check.py
Standalone deadline check for a handover ledger (append-only JSONL; the
latest row per id wins). Flags open items past deadline, open items with
no deadline, landed items without evidence, and parse errors.
`--file` (required), `--as-of YYYY-MM-DD`, `--stale-days N`, `--out`.
引き渡し台帳の期限・着地チェック（独立版）。

### reply-conformance-check.py
Mechanical layer of a reply-conformance checker (example rule: substantive
replies end with a tappable choice or a context-specific suggestion).
Reads items JSON on `--input` (format in the docstring), parameters from a
JSON params file (sample: `reply-conformance-params.example.json`), keeps
cursor/receipts in `--state`, appends flag records to `--log`. `--dry-run`
writes nothing. It never calls an LLM; candidates go to a semantic layer.
返信適合チェッカーの機械層（フラグ規則・カーソル・記録）。

### judgment-queue.py
`build`: splits a machine-layer snapshot's checks into mechanically
disposable items (kind `auto`, shadow-marked) and judgment items, plus
declaration-vs-reality mismatch candidates from an optional `--xcheck`
file; appends to an idempotent JSONL queue. `status`: cross-reads the
queue and a consumptions file and prints totals and the oldest open age.
Queue rows carry ids assigned at build time (`Q-<date>-NNN`). A
consumption is one JSON object per line in the consumptions file —
`{"id": "<a queue row's id>", "disposition": "...", "destination": "...", "ts": "...", "by": "..."}` —
and a queue row counts as consumed when a consumption row carries its
id. The consumptions file may be empty (nothing consumed yet); queue
rows themselves are never rewritten.
判断キューの生成（build）と消費状況の集計（status）を1ファイルに統合。

### acceptance-gate-design.md
Procedure document: how to design acceptance predicates that can actually
pass — fix the state and baseline, enumerate the intended delta and
exclusions, match declaration to gate population, dry-run in both
directions, and report predicate defects as findings about the gate.
受理ゲート（合格条件）を「実際に通せる形」に設計する手順文書。

### oss-publication.md
Procedure document: publishing a generalized open-source repository —
scope mapping, product surface, generalization of every surface including
comments and docstrings, claim-vs-implementation proof, exact dependency
pinning, loadable config samples, and the stranger-run verification.
一般化した公開リポジトリの公開手順文書。

### report-obligation-watch.sh
Poll-style watch that keeps emitting a wake decision until every promised
report in an obligations registry is acknowledged: terminal-but-unreported,
deadline passed, launch not landing, mirror stale, and registration gaps
(units closed in the mirror but never registered). Configuration is only
via environment variables or a `KEY=VALUE` file passed as `$WATCH_CONFIG`
(sample: `report-obligation-watch.example.env`). Output is one
`WATCH_RESULT:{...}` line; delivery of the wake is the caller's job.
報告義務の未達を繰り返し起こす見張り（設定は環境変数／設定ファイルのみ）。

## Config samples / 設定サンプル

| File | Used by | Verified |
|---|---|---|
| `prevention-check-config.example.json` | prevention-ledger-check.py `--config` | loads with the real loader (quick start above) |
| `reply-conformance-params.example.json` | reply-conformance-check.py `--params` | loads with the real loader (quick start above) |
| `report-obligation-watch.example.env` | report-obligation-watch.sh `$WATCH_CONFIG` | sourced by the real script (quick start above) |

## Examples / サンプル入力

`examples/` holds neutral, invented sample inputs for every script
(ledgers, a closure record with its referenced files, reply items, a
snapshot, a cross-check file, an obligations registry and a mirror) so the
quick start runs with no other preparation. None of them correspond to
any real record. / `examples/` の入力は全て中立な作例で、実在の記録とは
対応しない。
