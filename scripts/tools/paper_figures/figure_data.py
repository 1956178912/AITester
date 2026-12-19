"""投稿图的数值层（v2）：20 张图上的每一个数字，及其出处。

## 为什么数值是"转录"而不是"现场读取"

本仓是**论文存档仓**：`experiments/results/`、`docs/study/*ANCHOR*.json`
等上游工件不在本仓（`git ls-files | grep ^experiments` = 0）。v1 的
`figure_data.py` 现场读这些工件，故在本仓内**必然取数失败**、无法重绘。

v2 因此把数值**逐条转录**进来，并为每条登记出处（`provenance`）。转录源按
证据强度排序：

1. 正文表格（`tex/manuscript.tex` 的 booktabs 表）——最强，与印在纸上的数字
   同源；
2. 图注里写明的分子/分母（`\\caption` 与 `% SRC` 注释）；
3. 归档矢量图（`scripts/figures/archive_v1/*.pdf`）里的文本层
   （`pdftotext -layout` 可复现）——最弱，但对只存在于图内的数字是唯一来源。

**纪律**：转录值一律保持印刷精度（不重新四舍五入、不改分母）。若发现原图
标注自身不一致（例如某柱的分数与小数对不上），保留原样并在此登记，
由作者决定改哪一边——图上数字不是出图环节能擅自"修正"的。

## 生成 Wilson 区间

v1 图注写明误差线是 Wilson 95% 区间。v2 由分子/分母**现算**（`Rate.wilson`），
不再另存一份可能与之漂移的区间常量。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

Z95 = 1.959963984540054


@dataclass(frozen=True)
class Rate:
    """一个比率观测：分子 / 分母，比率与 Wilson 95% 区间现算。"""

    numerator: float
    denominator: float
    provenance: str = ""

    @property
    def value(self) -> float:
        return self.numerator / self.denominator if self.denominator else float("nan")

    @property
    def percent(self) -> float:
        return 100.0 * self.value

    @property
    def wilson(self) -> tuple[float, float]:
        """Wilson score 95% 区间（百分比）。分母为 0 时返回 (nan, nan)。"""
        n = self.denominator
        if not n:
            return (float("nan"), float("nan"))
        p = self.numerator / n
        denom = 1.0 + Z95**2 / n
        centre = (p + Z95**2 / (2 * n)) / denom
        half = Z95 * math.sqrt(p * (1 - p) / n + Z95**2 / (4 * n**2)) / denom
        return (100.0 * max(0.0, centre - half), 100.0 * min(1.0, centre + half))

    @property
    def err_lower(self) -> float:
        return self.percent - self.wilson[0]

    @property
    def err_upper(self) -> float:
        return self.wilson[1] - self.percent

    @property
    def frac(self) -> str:
        return f"{self.numerator:.0f}/{self.denominator:.0f}"


# ── 图 1 · false_fix_concept（概念图，无数值）──────────────────────────────
# 2026-11-11 按 F2 全稿重写口径修订：新稿的 false fix 不是「重新注入缺陷 /
# fail-to-pass 裁决」，而是 held-out gold 材料下的独立裁决。
#
# 2026-11-21（第三方审校后）：出口由二路改为**三路**。原图把
# `repair_rate = 0` 直接连到 `false fix`，而稿内该字段是历史布尔量，
# 43 条单代理声明通过里 42 条因归档无补丁而 undecided、只有 1 条是 false fix
# （Tab.~tab:falsefix）。判定实际由两个工件共同决定：`iterations`（是否跑过
# 修复）与补丁是否进入归档。故：
#   verified repair            ⇒ gold-validated pass
#   iterations = 0（未尝试修复）⇒ false fix
#   iterations = 1 但补丁未归档 ⇒ undecided
# 图仍是纯结构图：不画任何未在数据包里登记的测量数字。
FALSE_FIX_CONCEPT = {
    "steps": [
        ("Final test execution after the workflow completes", "grey"),
        ("Every generated test passes  \u21d2  declared pass", "green"),
        ("Independent adjudication", "blue"),
    ],
    "adjudication_sub": "no mutation; repair_rate is a historical flag, iterations and the archive decide",
    "outcomes": [
        ("Verified repair", "gold material accepts", "\u21d2 gold-validated pass", "green"),
        ("No repair attempt", "iterations = 0", "\u21d2 false fix", "red"),
        ("Repair ran", "no patch archived", "\u21d2 undecided", "grey"),
    ],
    "note": "Without adjudication a false fix and a real fix look the same: both are a green run.",
}
# SRC: experiments/_m1_metrics.py (_compute_false_fix_rate: passed=True 且
#      repair_rate=0 ⇒ 1.0); tex/manuscript.tex sec:metrics「False fix」段
#      （5 条 iterations=0 且首轮即通过 ⇒ false fix；42 条 iterations=1、repair_history
#      与 patch 为空 ⇒ undecided）；Tab.~tab:falsefix（数值对照）。
#      F2P detection 是另一独立指标，不并入本图。


# ── 图 2 · study_design（结构图）───────────────────────────────────────────
STUDY_DESIGN = {
    "unit": {
        "system_prompts": "4 system prompts \u2014 always injected (pipeline arm)",
        "system_prompts_sub": "planner \u00b7 generator \u00b7 oracle-enhancer \u00b7 debugger",
        "switchable": "3 switchable texts \u2014 the interventions",
        "switchable_sub": "spec-expr (off) \u00b7 detection-first (ON) \u00b7 over-red (off)",
        "primary": "Primary artifact: detection-first \u2014 196 chars, redefines success as red-then-green",
    },
    "arms": [
        ("plain_llm", "one LLM call, no planner, no repair loop", "grey"),
        ("plain_llm_df", "red-then-green success, one bounded regeneration", "blue2"),
        ("aitester", "full pipeline (ablation container, all switches off by default)", "blue"),
    ],
    "arm_gap_labels": [
        "+ detection-first protocol (196-char paragraph)",
        "+ planner / generator / executor / debugger + repair loop",
    ],
    "cells": [
        ("C1", "plain", "grey"),
        ("C2", "route only", "blue2"),
        ("C3", "route + paragraph", "blue"),
    ],
    "cells_note": "C3 \u2212 C2 = text effect (RQ1)   \u00b7   C2 \u2212 C1 = authorized regeneration",
    "generations": [
        ("withdrawn", "multi-provider (historical)", "red1"),
        ("regenerated", "one model \u00b7 temp 0 \u00b7 cold cache", "green1"),
    ],
    "measurement": "declared pass \u2192 adjudicated detection (F2P) \u2192 false-fix calibers + declaration rate",
}
# SRC: tex/manuscript.tex L818-824（fig:study_design 图注）；
#      Tab.~tab:promptart（7 个登记工件 / 4 常驻 / 3 可切换）；
#      主工件 196 字符见 experiments/prompt_artifacts.py（存档仓内不可读，
#      数值取自图注与正文 L100-108 的印刷值）。


# ── 图 3 · data_reset_timeline（结构图）────────────────────────────────────
DATA_RESET = {
    "stages": [
        ("Withdrawn generation", "multi-provider \u00b7 historical", "red1"),
        ("Drift diagnosis", "reasoning mode, profile, baseline", "neutral"),
        ("Regenerated corpus", "one model \u00b7 temp 0 \u00b7 cold cache", "green1"),
    ],
    "notes": [
        "Withdrawn artifacts are no longer distributed; their numbers are reported as frozen historical evidence.",
        "The regenerated corpus replaces them with smaller, fully fingerprint-pinned batches.",
    ],
}
# SRC: tex/manuscript.tex L1063-1072（fig:data_reset_timeline 图注）；
#      docs/emse/WITHDRAWN_ARTIFACTS_2026-10-24.md（撤回世代）。


# ── 图 4 · declaration_signature（分组柱）──────────────────────────────────
DECLARATION_SIGNATURE = {
    "categories": ["seed 42", "second seed"],
    "series": ["Plain prompt", "Detection-first prompt"],
    "rates": [
        [Rate(69, 87), Rate(47, 87)],
        [Rate(65, 87), Rate(41, 87)],
    ],
    "note": (
        "Withdrawn generation, declaration before any adjudication. Numerators over the 87-task seed "
        "population. The artifact acts on the model's success criterion, not its capability."
    ),
}
# SRC: tex/manuscript.tex L1364-1372（fig:declaration_signature 图注）：
#      "69/87, 65/87, 47/87, 41/87"；archive_v1/declaration_signature.pdf 文本层复核。


# ── 图 5 · measurement_pipeline（结构图）───────────────────────────────────
MEASUREMENT_PIPELINE = {
    "stages": [
        "1 \u00b7 Generate tests",
        "2 \u00b7 Extract patch",
        "3 \u00b7 Materialize sandbox",
        "4 \u00b7 Execute suites",
        "5 \u00b7 Adjudicate (F2P)",
        "6 \u00b7 Aggregate \u2192 reported %",
    ],
    "stage_subs": [
        "plan JSON built per task",
        "repair payload from the run",
        "companion modules onto disk",
        "run generated tests",
        "re-inject defect, require red",
        "pool, calibers, mutation",
    ],
    "artifacts": [
        ("Silent planner degradation", "malformed JSON \u2192 default plan"),
        ("Patch extraction", "fence remnant in payload"),
        ("Cross-file materialization", "collection errors, multi-file"),
        ("Judging-tree layout", "flat vs package \u2192 zero"),
        ("Packaged-import harness", "one module \u2192 repair 0/50"),
        ("Mutant-pool validity", "identity mutants bias down"),
    ],
    "note": "Left: pipeline stage. Right: the measurement artifact found by a sanity-check audit and fixed with a regression lock.",
}
# SRC: tex/manuscript.tex L1390-1399（fig:measurement_pipeline 图注 + Tab.~tab:artifacts）。


# ── 图 6 · detection_rates（双面板分组柱 + Wilson 误差线）──────────────────
DETECTION_RATES = {
    "panel_a": {
        "title": "QuixBugs \u00b7 same batch (n=50)",
        "categories": ["Full\npipeline", "Detection-first\nprompt"],
        "rates": [Rate(21, 35), Rate(29, 36)],
        "pair": ("\u221220.6 pp", "bootstrap 95% CI \u22120.371 to \u22120.029"),
    },
    "panel_b": {
        "title": "QuixBugs \u00b7 three-arm batch",
        "categories": ["Full\npipeline", "Plain\nprompt", "Detection-first\nprompt"],
        "rates": [Rate(20, 35), Rate(26, 36), Rate(29, 36)],
    },
    "note": (
        "Regenerated corpus; error bars are Wilson 95% intervals; denominators are measurable tasks, "
        "not batch size. The ULT lite46 subcorpus is a validity-bound null (both arms zero) and is not plotted."
    ),
}
# SRC: experiments/results/emse_stats_extensions_20261025/STATS_EXTENSIONS.json
#      （存档仓内不可读；数值取自 archive_v1/detection_rates.pdf 文本层：
#       21/35, 29/36, 20/35, 26/36, 80.6, 72.2, 57.1, 60.0 与配对差值注）。


# ── 图 7 · cost_per_task（双面板柱：tokens / USD，重建世代单批）────────────
COST_PER_TASK = {
    "categories": ["Full\npipeline", "Plain\nprompt"],
    "tokens": [3231, 1065],
    "usd": [0.00217, 0.00087],
    "note": (
        "Regenerated corpus, single batch (QuixBugs, n=20); recorded usage only. The detection-first arm's "
        "cost is a withdrawn-generation reading (4,223 tokens/task) and is not pooled here."
    ),
}
# SRC: tex/manuscript.tex L1444-1452（fig:cost_per_task 图注）；正文 "3.0\u00d7 / 2.5\u00d7"。
#      archive_v1/cost_per_task.pdf 文本层复核：3,231 / 1,065 / $0.00217 / $0.00087。


# ── 图 8 · cost_comparison（双面板柱：撤回世代三臂成本）────────────────────
COST_COMPARISON = {
    "categories": ["Full\npipeline", "Bare\nprompt", "Detection-\nfirst"],
    "tokens": [26115, 3209, 4223],
    "usd": [0.0259, 0.0034, 0.0045],
    "note": (
        "Withdrawn pooled main batch (three seeds, 261 rows per arm, frozen 2026-10-21). Token ratio pipeline "
        "vs detection-first is 6.18; dollar ratio 5.70. Historical reading, not transferred to the regenerated corpus."
    ),
}
# SRC: docs/study/COST_COMPARISON_2026-10-27.json（存档仓内不可读）；
#      archive_v1/cost_comparison.pdf 文本层：26,115 / 3,209 / 4,223；$0.0259 / $0.0034 / $0.0045。


# ── 图 9 · false_fix_calibers（分组柱，撤回世代三口径）─────────────────────
FALSE_FIX_CALIBERS = {
    "categories": [
        "Conditional\n(false fix | declared pass)",
        "Marginal\n(false fix | measurable)",
        "Declaration rate\n(declared | measurable)",
    ],
    "series": ["Full pipeline", "Plain prompt", "Detection-first prompt"],
    "values": [
        [100.0, 100.0, 100.0],
        [59.583, 87.739, 2.682],
        [54.789, 87.739, 2.682],
    ],
    "note": "R-P0-2 main batch (withdrawn generation), n=261 rows per arm; numerator/denominator in the companion table.",
}
# SRC: tex/manuscript.tex Tab.~tab:falsefix（三口径三臂，2026-11-02 与正文同步改三位：
#      marginal 59.583=143/240、declaration 54.789=143/261 与 2.682=7/261、87.739=229/261）；
#      docs/EVALUATION_SCOPE.md C2 行与 docs/design/repair_caliber_matrix.md ⑩ 行（存档仓内不可读）；
#      旧值 59.6/87.7/2.7/54.8 是一位小数补零，与印刷表不一致，已按表改正。


# ── 图 10 · reclassification（堆叠柱，4 组 × 控制/锚定）────────────────────
RECLASSIFICATION = {
    "groups": ["Planner\nanchor", "Independent\nanchor", "Union\nof both", "Independent\nanchor appended"],
    "series": ["Specific red", "Over-red", "Unmeasurable"],
    # 每格 [specific red, over-red, unmeasurable]，每柱合计 41 个缺陷程序
    "control": [[31, 9, 1], [33, 6, 2], [33, 6, 2], [31, 8, 2]],
    "anchored": [[20, 17, 4], [22, 15, 4], [22, 13, 6], [31, 7, 3]],
    "total": 41,
    "note": (
        "41 defect programs per bar; each bar sums to 41. C = control (plain_llm_df), A = anchored. "
        "Replacement shifts specific-red tasks into over-red; keeping the code (appended) leaves the split intact."
    ),
}
# SRC: tex/manuscript.tex L1700-1740（sec:rq4 与 fig:reclass 图注）；
#      docs/study/RECLASSIFICATION_ANCHOR_2026-10-27.json（存档仓内不可读）；
#      archive_v1/reclassification.pdf 文本层复核：31/9/1, 20/17/4, 33/6/2, 22/15/4, 33/6/2, 22/13/6, 31/8/2, 31/7/3。


# ── 图 11 · protocol_decomposition（堆叠柱，RQ1 三胞消融）──────────────────
PROTOCOL_DECOMPOSITION = {
    "cells": ["C1\nplain prompt", "C2\nroute only", "C3\ndeployed protocol"],
    "series": ["Detected", "Not detected (measurable)", "Unmeasurable"],
    "rows": [[26, 10, 14], [26, 10, 14], [29, 7, 14]],
    "total": 50,
    "annotation": "+3 text-only",
    "note": (
        "50 tasks per cell, single seed. C1\u2192C2 (route only) leaves every task's detection unchanged "
        "(26/10/14 = 26/10/14); C2\u2192C3 adds the 196-character protocol text and moves 3 tasks from "
        "not-detected to detected (29/36 vs 26/36, p=0.25)."
    ),
}
# SRC: experiments/results/b1_lite_20261025/（存档仓内不可读）；
#      archive_v1/protocol_decomposition.pdf 文本层复核：26/10/14, 26/10/14, 29/7/14。


# ── 图 12 · mutation_correction（分组柱 + 分数标注）────────────────────────
MUTATION_CORRECTION = {
    "categories": ["QuixBugs generated\n(29/50 suites)", "ULT replace\n(9/46 suites)", "ULT spec\n(5/25 suites)"],
    "series": ["Originally reported", "Truncated + sanity-gated", "Full mutant + gated (reported)"],
    "scores": [
        [0.961, 0.932, 0.940],
        [0.954, 0.744, 0.675],
        [0.928, 0.640, 0.440],
    ],
    # 只在中段与右段柱上印分数（与原图一致）：(组序号, 序列序号) → "killed/total"
    "fractions": {(0, 1): "1182/1258", (1, 2): "1590/2356", (2, 2): "847/1927"},
    "note": (
        "Cosmic-ray Mut@k on the sanity-gated subset (zero LLM, generation-free). The originally reported values "
        "were inflated by a random truncation artifact and by trivial kills from suites already red on the unmutated code."
    ),
}
# SRC: docs/study/MUTATION_CORRECTION_ANCHOR_2026-10-27.json（存档仓内不可读）；
#      archive_v1/mutation_correction.pdf 文本层：0.961/0.932/0.940, 0.954/0.744/0.675, 0.928/0.640/0.440。
# 已知原图不一致（保留原样，待作者裁定）：QuixBugs 中段柱印 0.932，而其分数 1182/1258 = 0.940。


# ── 图 13 · anchor_detection（分组柱，4 组 × 控制/锚定 + McNemar）───────────
ANCHOR_DETECTION = {
    "groups": [
        "Planner-derived\n(replaced)",
        "Independent docstrings\n(replaced)",
        "Union of both\n(replaced)",
        "Independent docstrings\n(kept)",
    ],
    "control": [Rate(21, 35), Rate(29, 36), Rate(29, 36), Rate(32, 36)],
    "anchor": [Rate(23, 35), Rate(23, 35), Rate(25, 34), Rate(30, 35)],
    "deltas": [
        "+5.7 pp \u00b7 p=0.625",
        "\u221214.8 pp \u00b7 p=0.267",
        "\u22127.0 pp \u00b7 p=0.727",
        "\u22123.2 pp \u00b7 p=1",
    ],
    "note": (
        "Measurable tasks in the numerator/denominator above each bar; delta and exact two-sided McNemar p above "
        "each group. The two independent anchors and the kept arm hold the historical negative-to-neutral direction "
        "without reaching significance; the planner-derived replacement changes sign (+5.7 pp vs \u221225.7 pp)."
    ),
}
# SRC: docs/study/ANCHOR_DETECTION_2026-10-27.json（存档仓内不可读）；
#      archive_v1/anchor_detection.pdf 文本层复核：21/35, 23/35, 29/36, 23/35, 29/36, 25/34, 32/36, 30/35。


# ── 图 14 · gold_impact（分组柱，含负值；published vs recomputed）──────────
GOLD_IMPACT = {
    "categories": [
        "Orchestrated\nvs\ndetection-first",
        "Detection-first\nvs\nbare prompt",
        "Orchestrated\nvs\nbare\nprompt",
    ],
    "series": ["Published (all rows)", "Recomputed (25 rows dropped)"],
    "values": [
        [-28.33, -23.50],
        [43.30, 39.83],
        [14.17, 15.67],
    ],
    "counts": ["n=240\u2192217\n12:80\u219212:63", "n=261\u2192236\n113:0\u219294:0", "n=240\u2192217\n37:3\u219237:3"],
    "note": (
        "Synthetic pooled batch. Dropping the 25 structurally undetectable rows narrows the "
        "orchestrated-vs-detection-first deficit by 4.83 pp; direction and significance survive every contrast."
    ),
}
# SRC: docs/study/GOLD_IMPACT_2026-10-27.json（存档仓内不可读）；
#      archive_v1/gold_impact.pdf 文本层复核：-28.33/-23.50, +43.30/+39.83, +14.17/+15.67。


# ── 图 15 · denominator_decomposition（5 组 × 两臂，分母各不相同）───────────
DENOMINATOR_DECOMPOSITION = {
    "groups": [
        "Synthetic\npooled 3 seeds",
        "QuixBugs\ncorrected",
        "Synthetic\nE6 control",
        "Synthetic\nbudget-capped",
        "ULT accuracy\nstage",
    ],
    "series": ["Full pipeline", "Detection-first"],
    # None = 该组没有这一臂的观测（ULT accuracy stage 只有 detection-first）
    "pipeline": [Rate(38, 240), Rate(17, 37), Rate(8, 87), Rate(2, 87), None],
    "detection_first": [Rate(117, 261), Rate(31, 37), Rate(30, 87), Rate(23, 87), Rate(42, 200)],
    "paired_n": ["n=240", "n=37", "n=87", "n=87", ""],
    "note": (
        "Numerator/denominator above each bar; paired n above each group. Exclusions: 21 pipeline rows (pooled), "
        "13 of 50 files (QuixBugs), none (E6 / budget-capped), 0 (ULT). Denominators range from 37 to 261."
    ),
}
# SRC: docs/study/DENOMINATOR_DECOMPOSITION_2026-10-27.json（存档仓内不可读）；
#      archive_v1/denominator_decomposition.pdf 文本层复核：38/240, 117/261, 17/37, 31/37, 8/87, 30/87, 2/87, 23/87, 42/200。


# ── 图 16 · gates_families（横条，11 家族）─────────────────────────────────
GATES_FAMILIES = {
    "families": [
        "Test hygiene",
        "Coverage ratchet",
        "Credential/log",
        "Evidence-artifact",
        "Baseline source",
        "State contracts",
        "Gate wiring/repo",
        "Prompt/env provenance",
        "Toolchain/deps",
        "Docs/citations",
        "Outside blocking path",
    ],
    "counts": [1, 2, 2, 4, 4, 4, 4, 5, 5, 5, 2],
    "blocking": [True] * 10 + [False],
    "total_scripts": 38,
    "note": (
        "Families are the red-run semantics of the gate-script table (Appendix G). 38 scripts: 36 wired into ci.yml "
        "over 39 call sites, 35 blocking and 2 non-blocking; the last family's two probes never block a merge."
    ),
}
# SRC: docs/study/GATES_FAMILIES_2026-10-27.json（存档仓内不可读）；
#      archive_v1/gates_families.pdf 文本层复核：1,2,2,4,4,4,4,5,5,5,2（合计 38）。


# ── 图 17 · gold_material（全宽分割条，gold 套件自洽性）─────────────────────
GOLD_MATERIAL = {
    "populations": ["Synthetic", "Synthetic (generator fixed)", "QuixBugs", "ULT"],
    "rates": [Rate(236, 261), Rate(261, 261), Rate(9, 50), Rate(1, 71)],
    "note": (
        "Green = passes within 30 s; grey = fails or not materializable. ULT uses the upstream-contract caliber "
        "(1/71): 70 of 71 fail under the upstream contract and 4 fail to collect under our loader. Fail classes "
        "are material constraints, not defects of the compared systems (the gold-material table)."
    ),
}
# SRC: docs/study/GOLD_MATERIAL_2026-10-27.json（存档仓内不可读）；
#      archive_v1/gold_material.pdf 文本层复核：236/261, 261/261, 9/50, 1/71。


# ── 图 18 · reproduction_chain（结构图，7 层入口）──────────────────────────
REPRODUCTION_CHAIN = {
    "rows": [
        ("make preflight", "zero-LLM", "quota budget, fingerprint, tree state, orphans"),
        ("make repro", "calls model", "reproduce.sh; --dataset synthetic --full \u2192 87 tasks, 3 arms"),
        (
            "make reproduce-zero-llm",
            "zero-LLM",
            "L0: stats, backfill, mutation \u00d7 detection, infra-failure disclosure",
        ),
        ("make reproduce-zero-llm-l1", "zero-LLM", "L0 + hour-scale QuixBugs Mut@k (cosmic-ray)"),
        ("Dockerfile.repro", "calls model", "same batch in a pinned image; records git SHA"),
        ("make gates", "zero-LLM", "28-target local chain: toolchain + 24 gate scripts \u2192 30 commands"),
        ("make paper-audit", "zero-LLM", "number-to-source audit of the draft"),
    ],
    "note": (
        "Left: entry point, coloured by whether it consumes a model. Right: what the layer produces or checks. "
        "Blue = zero-LLM (recomputable from archived artifacts alone); red = needs a provider account."
    ),
}
# SRC: docs/study/REPRODUCTION_CHAIN_2026-10-27.json（存档仓内不可读）；
#      archive_v1/reproduction_chain.pdf 文本层：7 行入口与描述。
# 注：v1 图内写 "27 targets: lint, format, typecheck, tests + 29 gates"，与正文
#     L2263「make gates 覆盖 28 个 target：24 个 gate 脚本、展开为 30 条命令」冲突；
#     此处按正文（tex L2263 / Tab.~tab:reprochain / Tab.~tab:gates）的现口径改写。


# ── 图 19 · spec_instruments（分组柱，reported vs predecessor）─────────────
SPEC_INSTRUMENTS = {
    "categories": ["Clause\ncompilability", "Task\nQuixBugs", "Task\nULT", "Task\nsynthetic", "Task mean\n(grammar)"],
    "series": ["Reported (extended grammar)", "Predecessor caliber"],
    "values": [
        [91.3, 88.5],
        [71.6, 63.2],
        [59.4, 56.3],
        [64.0, 31.0],
        [91.1, 88.1],
    ],
    "fraction": "554/607",
    "note": (
        "Reported = under the extended grammar; predecessor = before it. The clause-level layer reports 554/607 "
        "(91.3%); the task-mean layer moves 14 tasks up, 77 unchanged, none down. Clause-level and task-level are "
        "different layers of the same instrument (the spec-instrument table)."
    ),
}
# SRC: docs/study/SPEC_INSTRUMENTS_2026-10-27.json（存档仓内不可读）；
#      archive_v1/spec_instruments.pdf 文本层复核：91.3/88.5, 71.6/63.2, 59.4/56.3, 64.0/31.0, 91.1/88.1。


# ── 图 20 · evidence_ladder（阶梯，4 级）───────────────────────────────────
EVIDENCE_LADDER = {
    "rungs": [
        (
            "Mechanism-level audit",
            "generation-free",
            "six measurement artifacts, each a minimal counterexample + regression lock",
        ),
        (
            "Descriptive caliber decomposition",
            "historical",
            "conditional false-fix needs the declaration rate beside it",
        ),
        (
            "Single-batch confirmatory pairing",
            "regenerated",
            "detection-first prompt outperforms the full pipeline",
        ),
        (
            "Pre-registered multi-batch estimate",
            "historical (top)",
            "pooled three-seed direction retained, magnitude not re-estimated",
        ),
    ],
    "note": (
        "Top rung is occupied only by historical evidence; the regenerated corpus supplies one confirmatory "
        "pairing per contrast."
    ),
}
# SRC: tex/manuscript.tex sec:evidence（证据阶梯的四级与各自世代标注）；
#      archive_v1/evidence_ladder.pdf 文本层复核四级标题与括注。


# ══════════════════════════════════════════════════════════════════════════════
# R21 新增两张数据图（2026-11-22）。**只许用数据包里的当世数字。**
#
# 与上面 20 张图的区别：那 20 张的数值层转录自 v1 矢量图的文本层；本节两张图
# 的数值层**逐格对过** `experiments/results/RESULTS_DATA_PACK_20261111.json`
# （50 个 cell 全量，见 `verify_rq4_against_pack()`），因此转录的是**原始计数字段**
# （tokens_total / tasks_total / passed / judged / metrics.detection_rate），
# 比率与截断在出图时现算——不另存一份会漂移的百分比。
#
# 与本文件里旧世代常量（DETECTION_RATES / COST_PER_TASK / FALSE_FIX_CALIBERS，
# n=20、三臂、已撤回批次）**没有任何继承关系**：本节不复用其中任何一个数。
# ══════════════════════════════════════════════════════════════════════════════

# ── 图 2 · quixbugs_calibers（RQ2 双面板）──────────────────────────────────
# 面板 (a)：F2P 检测 —— 分子 = 检测到的任务数，分母 = 该臂自己的**可测**任务数
#           （metrics.detection_rate.sum / .n），不是 50。
# 面板 (b)：声明通过的三分解 —— 分母固定为 50 个可判任务，三个分量相加等于
#           该臂的 passed（cells.*.passed）。
# 两面板回答不同问题，单位也不同（百分比 vs 任务计数），**不可互换**。
QUIXBUGS_CALIBERS = {
    "dataset": "QuixBugs",
    "arms": ["plain", "df", "df_spec", "single", "pipeline"],
    "models": ["deepseek", "mimo"],
    # arm -> model -> (检测数, 可测数)
    "f2p": {
        "plain": {"deepseek": (26, 36), "mimo": (22, 36)},
        "df": {"deepseek": (28, 37), "mimo": (24, 36)},
        "df_spec": {"deepseek": (26, 35), "mimo": (26, 37)},
        "single": {"deepseek": (24, 36), "mimo": (17, 35)},
        "pipeline": {"deepseek": (24, 37), "mimo": (17, 35)},
    },
    # arm -> model -> (gold-validated, rejected, no repair)；三者相加 = passed
    # R21 补跑后按「官方 gold 测试在每条记录的代码状态上重跑」重判：
    # single_agent 由 (0,21,0)/(0,21,1)（旧档案未存补丁，21 条 undecided）
    # 变为 (22,2,0)/(14,1,0)——补丁在档且被 gold 接受的为 gold-validated，
    # 在档但被 gold 拒的为 rejected。
    "split": {
        "plain": {"deepseek": (0, 0, 1), "mimo": (0, 0, 1)},
        "df": {"deepseek": (0, 0, 0), "mimo": (0, 0, 0)},
        "df_spec": {"deepseek": (0, 0, 0), "mimo": (0, 0, 0)},
        "single": {"deepseek": (22, 2, 0), "mimo": (14, 1, 0)},
        "pipeline": {"deepseek": (25, 0, 1), "mimo": (17, 0, 1)},
    },
    "split_denominator": 50,
    "note": (
        "Within each arm the bars are DS (deepseek) then MI (mimo). (a) detected / measurable, the arm's own "
        "measurable count. (b) the declared passes of the same 50 tasks, counts above each bar read bottom to "
        "top as gold-validated \u00b7 rejected \u00b7 no repair; 0\u00b70\u00b70 is an arm measured at zero, not an arm "
        "omitted. The panels share the task set but not the denominator, so neither converts into the other."
    ),
}
# SRC: experiments/results/RESULTS_DATA_PACK_20261111.json (the ten QuixBugs
#      cells: metrics.detection_rate.sum / .n for panel (a); cells.passed plus
#      the per-pass adjudication of experiments/results/rerun_r21_20261122/
#      ADJUDICATION.json for panel (b), which closes as
#      passed = gold-validated + rejected + no repair in every one of the ten
#      cells: 1 = 0+0+1, 0 = 0+0+0, 0 = 0+0+0, 24 = 22+2+0, 26 = 25+0+1
#      (deepseek) and 1 = 0+0+1, 0 = 0+0+0, 0 = 0+0+0, 15 = 14+1+0,
#      18 = 17+0+1 (mimo)).

# ── 图 3 · cost_output（RQ4 成本—产出散点）────────────────────────────────
# 每个点 = 一个 benchmark×model×arm cell。横轴 = tokens_total / tasks_total
# （**截断**取整，与 Tab.~tab:cost 同口径：harness-invalid 行也进分母）；
# 纵轴 = passed / judged（**判定口径**，不是 220/217 的任务数）。
# 两端分母不同是这张图最容易被画错的地方：SWE-bench deepseek pipeline 是
# 1/18，不是 1/217 或 1/220。图中不给任何差值/倍数/显著性标注。
RQ4_COST_OUTPUT = {
    "arms": ["plain", "df", "df_spec", "single", "pipeline"],
    "models": ["deepseek", "mimo"],
    "datasets": ["BugsInPy", "QuixBugs", "SWE-bench", "TestGenEval", "ULT"],
    # (dataset, model, arm, tokens_total, tasks_total, passed, judged)
    "cells": [
        ("BugsInPy", "deepseek", "plain", 21018, 8, 1, 8),
        ("BugsInPy", "deepseek", "df", 28076, 8, 0, 8),
        ("BugsInPy", "deepseek", "df_spec", 40208, 8, 0, 8),
        ("BugsInPy", "deepseek", "single", 95426, 8, 0, 8),
        ("BugsInPy", "deepseek", "pipeline", 97635, 8, 0, 8),
        ("BugsInPy", "mimo", "plain", 10547, 8, 1, 8),
        ("BugsInPy", "mimo", "df", 15881, 8, 0, 8),
        ("BugsInPy", "mimo", "df_spec", 14132, 8, 0, 8),
        ("BugsInPy", "mimo", "single", 90589, 8, 0, 8),
        ("BugsInPy", "mimo", "pipeline", 74327, 8, 1, 8),
        ("QuixBugs", "deepseek", "plain", 82196, 50, 1, 50),
        ("QuixBugs", "deepseek", "df", 85010, 50, 0, 50),
        ("QuixBugs", "deepseek", "df_spec", 80879, 50, 0, 50),
        ("QuixBugs", "deepseek", "single", 134898, 50, 24, 50),
        ("QuixBugs", "deepseek", "pipeline", 713953, 50, 26, 50),
        ("QuixBugs", "mimo", "plain", 73085, 50, 1, 50),
        ("QuixBugs", "mimo", "df", 78971, 50, 0, 50),
        ("QuixBugs", "mimo", "df_spec", 83648, 50, 0, 50),
        ("QuixBugs", "mimo", "single", 146357, 50, 15, 50),
        ("QuixBugs", "mimo", "pipeline", 787271, 50, 18, 50),
        ("SWE-bench", "deepseek", "plain", 178620, 220, 4, 29),
        ("SWE-bench", "deepseek", "df", 179355, 220, 2, 29),
        ("SWE-bench", "deepseek", "df_spec", 237534, 220, 2, 29),
        ("SWE-bench", "deepseek", "single", 732648, 220, 6, 29),
        ("SWE-bench", "deepseek", "pipeline", 857624, 217, 1, 18),
        ("SWE-bench", "mimo", "plain", 212238, 220, 3, 29),
        ("SWE-bench", "mimo", "df", 185771, 220, 1, 29),
        ("SWE-bench", "mimo", "df_spec", 158417, 220, 1, 29),
        ("SWE-bench", "mimo", "single", 949484, 220, 7, 29),
        ("SWE-bench", "mimo", "pipeline", 837678, 220, 2, 28),
        ("TestGenEval", "deepseek", "plain", 303387, 160, 15, 160),
        ("TestGenEval", "deepseek", "df", 392778, 160, 16, 160),
        ("TestGenEval", "deepseek", "df_spec", 377832, 160, 19, 160),
        ("TestGenEval", "deepseek", "single", 2697731, 160, 4, 160),
        ("TestGenEval", "deepseek", "pipeline", 2648871, 160, 25, 160),
        ("TestGenEval", "mimo", "plain", 405464, 160, 4, 160),
        ("TestGenEval", "mimo", "df", 884885, 160, 6, 160),
        ("TestGenEval", "mimo", "df_spec", 961473, 160, 5, 160),
        ("TestGenEval", "mimo", "single", 2722528, 160, 3, 160),
        ("TestGenEval", "mimo", "pipeline", 2639151, 160, 19, 160),
        ("ULT", "deepseek", "plain", 435870, 200, 72, 200),
        ("ULT", "deepseek", "df", 630167, 200, 33, 200),
        ("ULT", "deepseek", "df_spec", 662304, 200, 27, 200),
        ("ULT", "deepseek", "single", 845390, 200, 70, 200),
        ("ULT", "deepseek", "pipeline", 4364278, 200, 65, 200),
        ("ULT", "mimo", "plain", 826969, 200, 61, 200),
        ("ULT", "mimo", "df", 744584, 200, 17, 200),
        ("ULT", "mimo", "df_spec", 668251, 200, 23, 200),
        ("ULT", "mimo", "single", 1334839, 200, 56, 200),
        ("ULT", "mimo", "pipeline", 4351090, 200, 50, 200),
    ],
    "note": (
        "One marker per benchmark\u2013model\u2013arm cell. x = tokens_total / tasks_total (truncated, harness-invalid "
        "rows included: 220 rows per SWE-bench cell, 217 in the deepseek pipeline cell); y = passed / judged "
        "(29, 28 or 18 on SWE-bench). The two denominators are different by construction, so a marker is not a "
        "per-task conversion of the other axis. Grey segments join the plain and pipeline markers of the same "
        "benchmark\u2013model pair; they mark a pairing, not a time path."
    ),
}
# SRC: experiments/results/RESULTS_DATA_PACK_20261111.json (all 50 cells:
#      cells.*.tokens_total, tasks_total, passed, judged). Cross-checked cell by
#      cell by verify_rq4_against_pack() below; the truncation reproduces the
#      token columns of Tab.~tab:cost (2,627 / 12,204 / 811 / 3,952 ...).


def verify_rq4_against_pack(pack_path: str | Path | None = None) -> list[str]:
    """把 RQ4_COST_OUTPUT 与 QUIXBUGS_CALIBERS 逐格对回数据包，返回不一致清单。

    这是转录纪律的执行件：图里的数字若与 `RESULTS_DATA_PACK_20261111.json`
    不符，本函数会逐条列出（空清单 = 逐格一致）。数据包不在本仓时抛
    FileNotFoundError——**不做"读不到就跳过"的静默降级**，那是转录错误最
    容易藏起来的地方。
    """
    import json
    from pathlib import Path as _Path

    if pack_path is None:
        # 脚本位于 scripts/tools/paper_figures/，数据包在仓库根的 experiments/results/。
        pack_path = _Path(__file__).resolve().parents[3] / "experiments" / "results" / "RESULTS_DATA_PACK_20261111.json"
    pack = json.loads(_Path(pack_path).read_text(encoding="utf-8"))

    model_slug = {"deepseek": "deepseek-flash", "mimo": "mimo-v2-6-pro"}
    arm_slug = {
        "plain": "plain_llm",
        "df": "plain_llm_df",
        "df_spec": "plain_llm_df_spec",
        "single": "single_agent",
        "pipeline": "aitester",
    }
    ds_slug = {
        "BugsInPy": "bugsinpy",
        "QuixBugs": "quixbugs",
        "SWE-bench": "swebench",
        "TestGenEval": "testgeneval",
        "ULT": "ult",
    }

    problems: list[str] = []
    seen = set()
    for ds, model, arm, tokens, tasks, passed, judged in RQ4_COST_OUTPUT["cells"]:
        key = f"{model_slug[model]}__{arm_slug[arm]}__{ds_slug[ds]}"
        seen.add(key)
        cell = pack["cells"].get(key)
        if cell is None:
            problems.append(f"{key}: 数据包里没有这个 cell")
            continue
        for field, mine in (
            ("tokens_total", tokens),
            ("tasks_total", tasks),
            ("passed", passed),
            ("judged", judged),
        ):
            if int(cell[field]) != int(mine):
                problems.append(f"{key}.{field}: 图中 {mine} ≠ 数据包 {cell[field]}")
    missing = set(pack["cells"]) - seen
    if missing:
        problems.append(f"数据包有 {len(missing)} 个 cell 未进图：{sorted(missing)[:3]} ...")

    for arm, per_model in QUIXBUGS_CALIBERS["f2p"].items():
        for model, (num, den) in per_model.items():
            key = f"{model_slug[model]}__{arm_slug[arm]}__quixbugs"
            dr = pack["cells"][key]["metrics"]["detection_rate"]
            if (int(dr["sum"]), int(dr["n"])) != (num, den):
                problems.append(f"{key}.detection_rate: 图中 {num}/{den} ≠ 数据包 {dr['sum']:.0f}/{dr['n']}")
    for arm, per_model in QUIXBUGS_CALIBERS["split"].items():
        for model, (real, undecided, false) in per_model.items():
            key = f"{model_slug[model]}__{arm_slug[arm]}__quixbugs"
            cell = pack["cells"][key]
            if real + undecided + false != cell["passed"]:
                problems.append(f"{key}: 三分解 {real}+{undecided}+{false} ≠ passed {cell['passed']}")
    return problems


ALL_FIGURES = [
    "false_fix_concept",
    "study_design",
    "data_reset_timeline",
    "declaration_signature",
    "measurement_pipeline",
    "detection_rates",
    "cost_per_task",
    "cost_comparison",
    "false_fix_calibers",
    "reclassification",
    "protocol_decomposition",
    "mutation_correction",
    "anchor_detection",
    "gold_impact",
    "denominator_decomposition",
    "gates_families",
    "gold_material",
    "reproduction_chain",
    "spec_instruments",
    "evidence_ladder",
]
