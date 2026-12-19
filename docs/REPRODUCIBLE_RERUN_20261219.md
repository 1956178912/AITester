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

## 2. QuixBugs oracle controls (Section 3.5)

Run on the same extracted R23 tree (replacement single-agent QuixBugs rows):

```sh
AITESTER_RESULTS_ROOT=/tmp/r23x/verdict_rows \
AITESTER_MANIFEST_OUT=/tmp/rerun_oracle.json \
AITESTER_QUIXBUGS_DATA=$HOME/.cache/aitester/quixbugs \
python3 scripts/tools/quixbugs_oracle_controls_20261218.py
```

Result: `{"tasks": 41, "negative_red": 37, "negative_not_red": 4,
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

With `PYTHONHASHSEED=0 SOURCE_DATE_EPOCH=1797638400` and
`AITESTER_FIGURE_OUT=<dir>`, running the scripts against
`experiments/results/RESULTS_DATA_PACK_20261111.json` produced:

- `quixbugs_calibers.pdf` sha256
  `4902cda7c1c39e93b028b32c0624065491b6dae15712d5433474b5d32cc14697` (40,685 B)
- `cost_output.pdf` sha256
  `3d4bcfe610691ddb6ee376cf32aa336edb4bd0b21b06a5765bbcfc348d5de27b` (45,196 B)
- `false_fix_concept.pdf` sha256
  `87d0725cc973310b9c4424a2fcd9c1b0e9e30f2a28d1b6771252d55fc0ed8f48` (44,347 B)

These match the figure PDFs embedded in the submitted manuscript.
