# Reproducible rerun log — 2026-12-19

Environment: public R23 deposit `10.5281/zenodo.24439920` unpacked under `/tmp/r23x`
(`verdict_rows/` merged tree), public QuixBugs package at
`~/.cache/aitester/quixbugs` (`AITESTER_QUIXBUGS_DATA`), repository scripts at
main after this commit. Zero model calls.

## 1. QuixBugs per-row adjudication (Table 10)

The R23 deposit strips `task_metadata` from every row. The shipped script now
falls back to the public QuixBugs package (`python_testcases/test_<prog>.py`,
and the official module) when the row does not carry `task_metadata`.
Run on the extracted R23 tree:

```sh
AITESTER_RESULTS_ROOT=/tmp/r23x/verdict_rows \
AITESTER_MANIFEST_OUT=/tmp/rerun_adjudication.json \
AITESTER_QUIXBUGS_DATA=$HOME/.cache/aitester/quixbugs \
python3 scripts/tools/quixbugs_row_adjudication_20261218.py
```

Result: 85 declared passes -> 78 accepted / 3 rejected / 4 no-repair (same
per-cell splits 24/22/2/0, 15/14/1/0, 26/25/0/1, 18/17/0/1, 1/0/0/1, 1/0/0/1).

- `/tmp/rerun_adjudication.json` sha256
  `1a8d214ee1d4b093e5a9af592d8f2b6f3256241fc0516b098a9ff655d840b821`
- `experiments/manifests/quixbugs_adjudication_rows_20261218.json` sha256
  `1a8d214ee1d4b093e5a9af592d8f2b6f3256241fc0516b098a9ff655d840b821`
- byte-identical: yes

## 2. QuixBugs oracle controls (Section 3.6)

Run on the same extracted R23 tree (replacement single-agent QuixBugs rows):

```sh
AITESTER_RESULTS_ROOT=/tmp/r23x/verdict_rows \
AITESTER_MANIFEST_OUT=/tmp/rerun_oracle.json \
AITESTER_QUIXBUGS_DATA=$HOME/.cache/aitester/quixbugs \
python3 scripts/tools/quixbugs_oracle_controls_20261218.py
```

This run reads `AITESTER_RESULTS_ROOT` and, because the deposit strips
`task_metadata`, falls back to the public QuixBugs package for both
`test_cases` and `fixed` (`python_testcases/test_<prog>.py`, then
`<prog>_test.py`, then `<prog>.py` for the helper module with no tests, and
`correct_python_programs/<prog>.py`). Result:
`{"tasks": 41, "negative_red": 37, "negative_not_red": 4,
"positive_gold": 40, "positive_not_gold": 1, "both_as_expected": 37}`.
Three non-terminating defects hit the 60 s test timeout (runner_unavailable);
node declares no test (`exec_error`, rc=5) on the negative side and is the
single positive miss. Wall time ~5 min (3 timeouts x 60 s).

- `/tmp/rerun_oracle.json` sha256
  `73550ecffc2f7b74f6430b5a3ebaecef5e72f227f7e3dcc0db96f2569e80fc03`
- `experiments/manifests/quixbugs_oracle_controls_20261218.json` sha256
  `73550ecffc2f7b74f6430b5a3ebaecef5e72f227f7e3dcc0db96f2569e80fc03`
- byte-identical: yes

## 3. Figures (published plot scripts)

`scripts/tools/paper_figures/` contains `figure_data.py`, `figure_style.py`,
`plot_r21_figures.py` (includes `verify_rq4_against_pack()`, which refuses to
draw on a transcription mismatch) and `plot_false_fix_concept.py`.

The results tree is not versioned. Stage the aggregate from the Zenodo
archive first: copy `aggregates/RESULTS_DATA_PACK_20261111.json` from the
unpacked R23 deposit to
`experiments/results/RESULTS_DATA_PACK_20261111.json` in the repository root.
With `PYTHONHASHSEED=0 SOURCE_DATE_EPOCH=1797638400` and
`AITESTER_FIGURE_OUT=<dir>`, running the scripts against that staged pack
produced:

- `quixbugs_calibers.pdf` sha256
  `226402a6db3531701ef9bd0348a50291d3a459bb28a0ca5dcc1db2ecc679c3a6` (41,601 B)
- `cost_output.pdf` sha256
  `f094a5498e2265fa930f5c19789da7ab92751ee0dc992be8a074f8d7d4df266a` (45,200 B)
- `false_fix_concept.pdf` sha256
  `87d0725cc973310b9c4424a2fcd9c1b0e9e30f2a28d1b6771252d55fc0ed8f48` (44,347 B)

These match the figure PDFs embedded in the submitted manuscript. (The two
data figures were re-issued in round 78 with `pad=0.06` so that the title and
legend are no longer clipped, the panel (b) legend label `official-test-accepted`
matching the caption, and an in-panel note stating the three-part bar-label
order; `false_fix_concept.pdf` is unchanged.)

## 4. Cost adjustments (Table 12 / RQ4)

`docs/COST_ADJUSTMENTS_20261219.json` records, for all 50 cells from a lineage
merge of the R23 verdict rows: `tasks_total`, `calls_total`, `tokens_total`,
`harness_invalid_tokens` (residual snapshots on gate-excluded rows),
`zeroed_tokens = tokens_total - harness_invalid_tokens`,
`cache_avoided_tokens`, and `cache_included_tokens = tokens_total +
cache_avoided_tokens`, plus the ten pipeline/plain ratios under all three
readings. Totals: tokens 36,181,318; harness-invalid 2,866,733; zeroed
33,314,585; cache-avoided 1,585,524. The ratios reproduce 3.95--10.77 (as
logged), 4.65--10.77 (zeroed) and 4.05--11.05 (cache included), and the four
SWE-bench zeroed totals: 56,906/220, 304,296/217, 63,136/220 and 368,266/220.

## 5. Deposit metadata caveats

Zenodo R23 is immutable here. Its landing page/README still use the earlier
five-benchmark project title instead of the submitted title, its description
mentions "R22 replacement rows" although the version is R23, and
`INVENTORY.md` refers to "Table 5" where the submitted paper's adjudication
table is Table 10. The manuscript discloses these mismatches; a future R24
deposit should correct them and may include the three repository-only
manifests. These are metadata issues, not row-level defects: `SHA256SUMS`
verifies and `verify.sh` reproduces the aggregate byte-for-byte.
