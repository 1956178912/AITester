#!/usr/bin/env python3
r"""R21 新增两张数据图：`quixbugs_calibers`（Fig. 3）与 `cost_output`（Fig. 4）。

## 为什么另起一个脚本，而不是塞回 `plot_all.py`

`plot_all.py` 是 v1 二十张图的复刻脚本，产物落 `tools/tex/figures/`，数值层是
"archive_v1 矢量图文本层"的转录。R21 这两张图的数值层是**当世数据包**
（`experiments/results/RESULTS_DATA_PACK_20261111.json`，50 个 cell 全量），
口径、出处与产物路径都不同：产物必须落 `paper/tex/`（Springer 要求 LaTeX 包
不使用子文件夹，故图与 `manuscript.tex` 同层）。混进 `plot_all.py` 只会让
"哪张图是当世数字"变得不可判。

## 运行

```bash
python scripts/tools/paper_figures/plot_r21_figures.py            # 两张都出（在 paper/ 下运行）
python scripts/tools/paper_figures/plot_r21_figures.py --only cost_output
python scripts/tools/paper_figures/plot_r21_figures.py --verify   # 只做转录对账
```

产物：`tex/quixbugs_calibers.pdf`、`tex/cost_output.pdf`（矢量，入库）与
同名 `.png`（600 dpi 预览，**不入库**，用来目检）。

依赖：matplotlib + numpy；`figure_data.py` 与 `figure_style.py` 同目录。
任何模式（含仅对账）都先逐格核对仓库根的
`experiments/results/RESULTS_DATA_PACK_20261111.json` 再出图；数据包缺失时按
转录纪律抛错而非静默跳过（图内数值是转录值，对账是防漂移的执行件）。

## 两条硬纪律

1. **图内不写任何数据不支持的标注**：没有百分比变化、没有差值、没有倍数、
   没有显著性标记。柱顶/点旁只写"分子/分母"或三省分量本身。
2. **分母口径写在 LaTeX 图注里**：面板 (a) 的分母是各臂自己的可测数
   （35–37，不是 50）；面板 (b) 的分母是 50 个可判任务；Fig. 3 的横轴分母是
   `tasks_total`（含 harness-invalid 行），纵轴分母是 `judged`。两个面板/两条
   轴的分母不同，图注写明"不可互换"。原先是图底灰注重复图注，按 2026-11-26
   审稿意见删除（重复 + 贴近画布下缘有裁切风险），口径只保留在图注。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import figure_data as D  # noqa: E402
from figure_style import (  # noqa: E402
    BAR_EDGE,
    COLUMN_WIDTH_IN,
    INK,
    PALETTE,
    TICK_PT,
    TITLE_PT,
    VALUE_PT,
    apply_publication_style,
    finalize_figure,
    tidy_axes,
)

# 稿件 LaTeX 源包不使用子文件夹（Springer 指南），图与 manuscript.tex 同层。
# 脚本位于 scripts/tools/paper_figures/，产物落 paper/tex/。
OUT_DIR = Path(os.environ.get("AITESTER_FIGURE_OUT", str(Path(__file__).resolve().parents[3] / "figures_out")))

# ── 跨两张图统一的臂标签与语义色（与稿件表格的臂名逐字一致）──────────────
ARM_LABEL = {
    "plain": "plain",
    "df": "+df",
    "df_spec": "+df_spec",
    "single": "single",
    "pipeline": "pipeline",
}
MODEL_LABEL = {"deepseek": "DS", "mimo": "MI"}

# 面板 (b) 三省分量：**纹理**是黑白打印时的判据，颜色只做辅助。
SPLIT_SEGMENTS = [
    ("official-test-accepted", PALETTE["blue_main"], "", INK),
    ("rejected", PALETTE["neutral"], "xxxx", INK),
    ("no repair", "white", "////", BAR_EDGE),
]

# Fig. 3 的臂样式：形状区分（黑白可辨），填充/描边区分主次。
ARM_STYLE = {
    "plain": dict(marker="o", facecolor=PALETTE["red_strong"], size=26.0, hollow=False),
    "df": dict(marker="s", facecolor="white", size=17.0, hollow=True),
    "df_spec": dict(marker="^", facecolor="white", size=19.0, hollow=True),
    "single": dict(marker="v", facecolor=PALETTE["green_3"], size=23.0, hollow=False),
    "pipeline": dict(marker="D", facecolor=PALETTE["blue_main"], size=24.0, hollow=False),
}


def _bar_layout(n_groups: int, n_bars: int, bar_w: float) -> tuple[np.ndarray, float]:
    """返回 (柱中心 x 数组, 柱间距)；x **按组优先排序**。

    排序是必须的：`Axes.set_xticks` 会把刻度位置排序后再与标签一一对上，
    传未排序的 x 会让标签整体错位一格（读者看到的是"标签与柱高不匹配"，
    比没标签更糟）。组优先的构造方式（组在外层、柱在内层）天然单调递增。
    """
    centres = np.arange(n_groups, dtype=float)
    span = bar_w / n_bars
    offsets = [(i - (n_bars - 1) / 2.0) * span for i in range(n_bars)]
    xs = np.array([c + off for c in centres for off in offsets], dtype=float)
    return xs, span


def _arm_axis(ax, n_groups: int, n_bars: int, bar_w: float = 0.86) -> None:
    """两级横轴：柱下 "DS"/"MI"，组下臂名（臂名不进数据区，避免与柱顶数字打架）。"""
    xticks, _ = _bar_layout(n_groups, n_bars, bar_w)
    ax.set_xticks(xticks)
    ax.set_xticklabels(
        [MODEL_LABEL[m] for m in D.QUIXBUGS_CALIBERS["models"]] * n_groups,
        fontsize=TICK_PT - 0.6,
    )
    ax.tick_params(axis="x", length=2.2)
    ax.set_xlim(-0.62, n_groups - 0.38)
    # 组名：轴下方第二行
    for i, arm in enumerate(D.QUIXBUGS_CALIBERS["arms"]):
        ax.annotate(
            ARM_LABEL[arm],
            xy=(i, 0),
            xycoords=("data", "axes fraction"),
            xytext=(0, -13.5),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=TICK_PT - 0.2,
            color=INK,
        )


# ═══════════════════════════════════════════════════════════════════════════
# Fig. 2 · quixbugs_calibers
# ═══════════════════════════════════════════════════════════════════════════


def build_quixbugs_calibers():
    data = D.QUIXBUGS_CALIBERS
    arms = data["arms"]
    models = data["models"]
    n_groups, n_bars = len(arms), len(models)

    fig = plt.figure(figsize=(COLUMN_WIDTH_IN, 4.38))
    gs = fig.add_gridspec(
        2,
        1,
        height_ratios=[1.0, 1.0],
        hspace=0.62,
        left=0.135,
        right=0.985,
        top=0.925,
        bottom=0.195,
    )
    ax_a = fig.add_subplot(gs[0])
    ax_b = fig.add_subplot(gs[1])

    fig.text(
        0.004,
        0.988,
        "QuixBugs: fail-to-pass detection and the passes it does not back",
        ha="left",
        va="top",
        fontsize=TITLE_PT - 0.6,
        fontweight="bold",
        color=INK,
    )

    # ── 面板 (a)：F2P 检测率（分母 = 各臂自己的可测数）───────────────────
    xs, span = _bar_layout(n_groups, n_bars, bar_w=0.86)
    rates, fracs = [], []
    for arm in arms:
        for model in models:
            num, den = data["f2p"][arm][model]
            rates.append(100.0 * num / den)
            fracs.append(f"{num}/{den}")
    ax_a.bar(xs, rates, width=span * 0.92, color=PALETTE["blue_main"], edgecolor=BAR_EDGE, linewidth=0.7, zorder=3)
    for x, v, frac in zip(xs, rates, fracs, strict=True):
        ax_a.annotate(
            f"{v:.0f}%\n{frac}",
            xy=(x, v),
            xytext=(0, 1.6),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=VALUE_PT - 0.5,
            color=INK,
            linespacing=0.95,
        )
    tidy_axes(ax_a, ylabel="fail-to-pass detection\n(% of measurable tasks)", ylim=(0.0, 100.0))
    ax_a.yaxis.set_major_locator(FixedLocator([0, 20, 40, 60, 80]))
    _arm_axis(ax_a, n_groups, n_bars)
    ax_a.annotate(
        "(a)",
        xy=(0.0, 1.03),
        xycoords="axes fraction",
        ha="left",
        va="bottom",
        fontsize=TITLE_PT,
        fontweight="bold",
        color=INK,
    )

    # ── 面板 (b)：声明通过的三分解（分母 = 50 个可判任务）────────────────
    xs_b, span_b = _bar_layout(n_groups, n_bars, bar_w=0.86)
    bottom = np.zeros(len(xs_b), dtype=float)
    for j, (label, face, hatch, edge) in enumerate(SPLIT_SEGMENTS):
        vals = np.array([data["split"][arm][model][j] for arm in arms for model in models], dtype=float)
        ax_b.bar(
            xs_b,
            vals,
            bottom=bottom,
            width=span_b * 0.92,
            color=face,
            edgecolor=edge,
            linewidth=0.7,
            hatch=hatch,
            zorder=3,
            label=label,
        )
        bottom = bottom + vals
    for x, total, arm, model in zip(
        xs_b,
        bottom,
        [a for a in arms for _ in models],
        [m for _ in arms for m in models],
        strict=True,
    ):
        real, rejected, norepair = data["split"][arm][model]
        ax_b.annotate(
            f"{real}\u00b7{rejected}\u00b7{norepair}",
            xy=(x, total),
            xytext=(0, 1.8),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=VALUE_PT - 0.4,
            color=INK,
        )
    tidy_axes(ax_b, ylabel="declared passes\n(tasks, denominator 50)", ylim=(0.0, 30.0))
    ax_b.yaxis.set_major_locator(FixedLocator([0, 10, 20, 30]))
    # 柱顶三位数的顺序说明置于面板左上空白区（此处各臂 ≤ 1 或 0），
    # 不与柱顶标签或图例相撞；图注之外读者也能读懂 22·2·0 这类标签。
    ax_b.annotate(
        "bar labels: official-test-accepted \u00b7 rejected \u00b7 no repair",
        xy=(0.012, 0.972),
        xycoords="axes fraction",
        ha="left",
        va="top",
        fontsize=TICK_PT - 1.0,
        color=INK,
    )
    _arm_axis(ax_b, n_groups, n_bars)
    ax_b.annotate(
        "(b)",
        xy=(0.0, 1.03),
        xycoords="axes fraction",
        ha="left",
        va="bottom",
        fontsize=TITLE_PT,
        fontweight="bold",
        color=INK,
    )

    handles = [
        Patch(facecolor=face, edgecolor=edge, hatch=hatch, linewidth=0.7, label=label)
        for label, face, hatch, edge in SPLIT_SEGMENTS
    ]
    ax_b.legend(
        handles=handles,
        loc="lower right",
        bbox_to_anchor=(1.0, 1.005),
        ncols=3,
        frameon=False,
        fontsize=TICK_PT - 0.8,
        handlelength=1.0,
        columnspacing=1.2,
        borderpad=0.1,
    )

    # 口径注已并入 LaTeX 图注（审稿意见：图底灰字与图注重复且贴近画布下缘）。
    return fig


# ═══════════════════════════════════════════════════════════════════════════
# Fig. 3 · cost_output
# ═══════════════════════════════════════════════════════════════════════════


def build_cost_output():
    """Fig. 4 · 双面板散点：(a) deepseek-flash，(b) mimo-v2.6-pro。

    审稿意见的三个问题一次性处理：模型不可区分（拆面板）、标签与线重叠
    （每面板只标本模型 5 条连线、标签带白底）、图底灰注与图注重复（删注，
    口径留在 LaTeX 图注）。两面板共用 y 轴刻度，保持跨端点可对照（RQ5）。
    """
    data = D.RQ4_COST_OUTPUT
    cells = data["cells"]

    def tokens_per_attempt(tokens: int, tasks: int) -> int:
        """与 Tab.~tab:cost 同口径：整数截断（811.9 → 811），不四舍五入。"""
        return int(tokens / tasks)

    fig = plt.figure(figsize=(COLUMN_WIDTH_IN, 3.10))
    gs = fig.add_gridspec(
        1,
        2,
        wspace=0.30,
        left=0.118,
        right=0.985,
        top=0.840,
        bottom=0.215,
    )
    ax_a = fig.add_subplot(gs[0])
    ax_b = fig.add_subplot(gs[1], sharey=ax_a)

    fig.text(
        0.004,
        0.988,
        "Tokens per attempt against final pass rate",
        ha="left",
        va="top",
        fontsize=TITLE_PT - 0.6,
        fontweight="bold",
        color=INK,
    )

    # 同一 benchmark-model 的 plain 与 pipeline 之间连一条细线段：标"配对"，不标时间。
    # 基准名写在本面板自己的连线上（白底小标签，位置按连线中点 + 每基准偏移）。
    # 标签位按 2026-11-26 重排：(t, dy) 相对各自 plain→pipeline 连线的中点，
    # 逐面板逐基准手工调开（无标签-标记-连线三方重叠的组合）。
    label_spec = {
        "deepseek": {
            "BugsInPy": (0.80, 1.4),
            "SWE-bench": (0.30, -3.2),
            "TestGenEval": (0.55, 2.2),
            "QuixBugs": (0.30, 2.2),
            "ULT": (0.80, 2.4),
        },
        "mimo": {
            "BugsInPy": (0.75, 2.2),
            "SWE-bench": (0.45, -3.0),
            "TestGenEval": (0.62, 2.0),
            "QuixBugs": (0.20, 2.6),
            "ULT": (0.62, 2.2),
        },
    }
    dataset_label = {
        "BugsInPy": "BugsInPy",
        "SWE-bench": "SWE-bench",
        "TestGenEval": "TestGenEval",
        "QuixBugs": "QuixBugs",
        "ULT": "ULT",
    }

    panels = [("deepseek", "deepseek-flash", "(a)", ax_a), ("mimo", "mimo-v2.6-pro", "(b)", ax_b)]
    for model_key, model_name, tag, ax in panels:
        mcells = [c for c in cells if c[1] == model_key]
        by_key: dict[str, dict[str, tuple[int, float]]] = {}
        for dataset, _, arm, tokens, tasks, passed, judged in mcells:
            by_key.setdefault(dataset, {})[arm] = (
                tokens_per_attempt(tokens, tasks),
                100.0 * passed / judged,
            )
        for dataset, ends in by_key.items():
            if dataset == "SWE-bench":
                # 两个 pipeline 格的可判分母不同（29 / 28 / 18），不连线以免把混合口径画成配对
                continue
            x0, y0 = ends["plain"]
            x1, y1 = ends["pipeline"]
            ax.plot(
                [x0, x1],
                [y0, y1],
                color="#9C9C9C",
                linewidth=0.7,
                linestyle=(0, (2.4, 1.6)),
                zorder=1,
                solid_capstyle="round",
            )

        for arm in data["arms"]:
            style = ARM_STYLE[arm]
            xs = [tokens_per_attempt(t, k) for _, _, a, t, k, _, _ in mcells if a == arm]
            ys = [100.0 * p / j for _, _, a, _, _, p, j in mcells if a == arm]
            ax.scatter(
                xs,
                ys,
                s=style["size"] * 0.88,
                marker=style["marker"],
                facecolor=style["facecolor"],
                edgecolor=BAR_EDGE,
                linewidth=0.7,
                zorder=4 if arm in {"plain", "pipeline"} else 3,
            )

        for dataset in data["datasets"]:
            t, dy = label_spec[model_key][dataset]
            x0, y0 = by_key[dataset]["plain"]
            x1, y1 = by_key[dataset]["pipeline"]
            ax.annotate(
                dataset_label[dataset],
                xy=(x0 ** (1.0 - t) * x1**t, y0 + t * (y1 - y0) + dy),
                ha="center",
                va="bottom",
                fontsize=TICK_PT - 0.3,
                color=INK,
                zorder=6,
                bbox=dict(boxstyle="square,pad=0.10", facecolor="white", edgecolor="none", alpha=0.96),
            )

        ax.set_xscale("log")
        ax.set_xlim(650.0, 27000.0)
        ax.set_ylim(-2.0, 57.0)
        tidy_axes(
            ax,
            xlabel="tokens per attempt (log scale)",
            ylabel=("final pass rate (% of judged)" if ax is ax_a else ""),
            ylim=(-2.0, 57.0),
        )
        ax.xaxis.set_major_locator(FixedLocator([1000, 2000, 5000, 10000, 20000]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.yaxis.set_major_locator(FixedLocator([0, 10, 20, 30, 40, 50]))
        ax.grid(axis="x", color="#E6E6E6", linewidth=0.5, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(axis="x", length=2.4, labelsize=TICK_PT - 1.0)
        ax.tick_params(axis="y", labelsize=TICK_PT - 1.0)
        ax.annotate(
            f"{tag} {model_name}",
            xy=(0.0, 1.03),
            xycoords="axes fraction",
            ha="left",
            va="bottom",
            fontsize=TITLE_PT - 1.2,
            fontweight="bold",
            color=INK,
        )

    handles = [
        Line2D(
            [],
            [],
            linestyle="none",
            marker=ARM_STYLE[a]["marker"],
            markersize=np.sqrt(ARM_STYLE[a]["size"]) * 0.88,
            markerfacecolor=ARM_STYLE[a]["facecolor"],
            markeredgecolor=BAR_EDGE,
            markeredgewidth=0.7,
            label=ARM_LABEL[a],
        )
        for a in data["arms"]
    ]
    fig.legend(
        handles=handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.905),
        ncols=5,
        frameon=False,
        fontsize=TICK_PT - 1.2,
        handletextpad=0.3,
        columnspacing=0.55,
        borderpad=0.1,
        labelspacing=0.3,
    )

    # 口径注已并入 LaTeX 图注（审稿意见：图底灰字与图注重复且贴近画布下缘）。
    return fig


# ═══════════════════════════════════════════════════════════════════════════


BUILDERS = {
    "quixbugs_calibers": build_quixbugs_calibers,
    "cost_output": build_cost_output,
}


def main() -> int:
    ap = argparse.ArgumentParser(description="出 R21 两张数据图（Fig. 2 / Fig. 3）")
    ap.add_argument("--only", nargs="*", default=None, choices=sorted(BUILDERS))
    ap.add_argument("--verify", action="store_true", help="只做转录对账，不出图")
    args = ap.parse_args()

    problems = D.verify_rq4_against_pack()
    if problems:
        for p in problems:
            print(f"[verify] {p}", file=sys.stderr)
        print(f"[verify] {len(problems)} 处与数据包不一致，拒绝出图", file=sys.stderr)
        return 1
    print("[verify] 50 个 cell + 10 个 QuixBugs 检测格 与 RESULTS_DATA_PACK_20261111.json 逐格一致")
    if args.verify:
        return 0

    apply_publication_style()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    names = args.only or list(BUILDERS)
    for name in names:
        fig = BUILDERS[name]()
        saved = finalize_figure(fig, OUT_DIR / name, formats=["pdf", "png"], dpi=600, pad=0.06)
        print(f"[r21] {name}: " + ", ".join(f"{p.name} ({p.stat().st_size:,} B)" for p in saved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
