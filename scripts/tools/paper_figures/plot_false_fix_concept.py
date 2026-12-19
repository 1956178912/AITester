r"""Figure 1：declared pass 与 adjudicated repair 是两次测量。

## 这张图要表达什么

一次"全绿"的最终运行只记录一个 verdict，不记录"修复是否真的成立"。二者之间
隔着一次独立的 gold 裁决。本图把这个区分画成四层：

1. 工作流结束后跑一次最终测试，得到 oracle 结果；
2. 运行通过 ⇒ **declared pass**（判定规则见 §3.6：退出码 0、至少一个通过、
   无失败、不因失败重试后转绿）；
3. 对 declared pass 再做一次不修改被测代码的独立裁决；
4. 裁决把 declared pass 分成四种状态（与 Table 6 的五行一一对应）：
   gold 接受 ⇒ official-test-accepted pass；归档补丁被 gold 测试拒绝 ⇒
   rejected；从未尝试修复（iterations = 0）⇒ unsupported pass；修复跑过但
   没有归档补丁（或 gold 无结论）⇒ undecided。false fix 仅指 repair-permitted
   arms 里的 rejected 或 no-repair pass（见 §3.6）。

## 纪律

- 纯概念图，不读任何数据；数值对照在 Table 6/8/9/10 里。
- 图内文案必须与 §3.6 的判定规则一致：旧版写 "Every generated test passes"，
  会让人误以为"所有生成的测试都通过"才是 declared pass，实际规则是最终
  运行绿（至少一个通过、无失败、不重试）。
- 状态分支必须与 Table 6 的五个观测行对齐：四种可画状态之外，"gold 无结论"
  与第四种一样归 undecided，图底注说明。
- 画布固定 4.86 × 2.78 in，与论文栏宽匹配；不要用 tight bbox，否则缩放后
  图内字号会偏离正文。
- 底部汇合线的水平轨必须与结论条上缘留出可见间隙（≥0.02 画布单位），
  箭头终点落在框缘之外，不得压框线或文字。
- 本脚本自包含，只依赖 matplotlib，便于随仓库复现。

用法：
    .venv/bin/python3 scripts/tools/paper_figures/plot_false_fix_concept.py
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# ── 画布与配色（与 paper_work/tools/scripts/figures/figures/figure_style.py 同值）──
WIDTH_IN = 4.86
HEIGHT_IN = 2.78

INK = "#272727"
FAINT = "#5A5A5A"
BLUE_MAIN = "#0F4D92"
GREEN_1 = "#DDF3DE"
GREEN_3 = "#8BCF8B"
RED_1 = "#F6CFCB"
NEUTRAL = "#CFCECE"


def _apply_style() -> None:
    """导出设置：无衬线、真字体嵌入、白底。"""
    plt.rcParams.update(
        {
            "font.family": ["sans-serif"],
            "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
            "font.size": 7.0,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )


def _box(
    ax,
    x,
    y,
    w,
    h,
    text,
    face,
    edge=INK,
    fontsize=7.0,
    text_color=INK,
    dashed=False,
    linewidth=1.3,
) -> FancyBboxPatch:
    """画一个圆角说明框，返回 patch。"""
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.006,rounding_size=0.018",
        linewidth=linewidth,
        facecolor=face,
        edgecolor=edge,
        linestyle=(0, (3, 2)) if dashed else "solid",
    )
    ax.add_patch(patch)
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        color=text_color,
        linespacing=1.5,
    )
    return patch


def _arrow(ax, x1, y1, x2, y2, color=INK, linewidth=1.2) -> None:
    """画一条细箭头。"""
    ax.add_patch(
        FancyArrowPatch(
            (x1, y1),
            (x2, y2),
            arrowstyle="-|>",
            mutation_scale=9,
            linewidth=linewidth,
            color=color,
            shrinkA=1,
            shrinkB=1,
        )
    )


def _connector(ax, x1, y1, x2, y2, color=FAINT) -> None:
    """画一条不带箭头的分支连线。"""
    ax.plot([x1, x2], [y1, y2], color=color, linewidth=0.9, solid_capstyle="round")


def build():
    """绘制并导出 PDF/PNG，返回落盘路径。"""
    _apply_style()
    fig = plt.figure(figsize=(WIDTH_IN, HEIGHT_IN))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(
        0.015,
        0.955,
        "Declared pass and official-test-accepted pass are two measurements",
        ha="left",
        va="center",
        fontsize=7.8,
        fontweight="bold",
        color=INK,
    )

    # ── 第 1 层：最终测试运行 ────────────────────────────────────────────
    _box(
        ax,
        0.035,
        0.855,
        0.93,
        0.068,
        "Final test execution after the workflow completes",
        NEUTRAL,
        fontsize=7.2,
    )
    ax.text(
        0.5,
        0.833,
        "oracle outcome",
        ha="center",
        va="center",
        fontsize=6.5,
        color=FAINT,
        style="italic",
    )

    # ── 第 2 层：declared pass（判定规则与 §3.6 一致）──────────────────
    _box(
        ax,
        0.035,
        0.715,
        0.93,
        0.082,
        "Final run exits green: at least one pass, no failure\n$\\Rightarrow$  declared pass",
        GREEN_1,
        fontsize=7.2,
    )
    ax.text(
        0.5,
        0.694,
        "the verdict field records a pass, not a repair accepted by the held-out tests",
        ha="center",
        va="center",
        fontsize=6.5,
        color=FAINT,
        style="italic",
    )

    # ── 第 3 层：独立裁决 ────────────────────────────────────────────────
    _box(
        ax,
        0.035,
        0.525,
        0.93,
        0.145,
        "Held-out test adjudication\n"
        "apply the archived patch, run the shipped gold tests\n"
        "no mutation of the code under test; the archival fields only locate the state",
        BLUE_MAIN,
        edge=BLUE_MAIN,
        fontsize=6.4,
        text_color="white",
    )

    # ── 第 4 层：四种可裁决状态（与 Table 6 的观测行一一对应）─────────────
    quad = [
        (0.035, 0.278, "Held-out tests accept\n$\\Rightarrow$ official-test-\naccepted pass", GREEN_3, False),
        (0.271, 0.278, "Patch archived,\ngold tests fail\n$\\Rightarrow$  rejected", RED_1, False),
        (0.507, 0.278, "No repair attempt\n(iterations = 0)\n$\\Rightarrow$  unsupported pass", RED_1, False),
        (0.743, 0.278, "Repair ran,\nno patch archived\n$\\Rightarrow$  undecided", NEUTRAL, True),
    ]
    for x, y, text, face, dashed in quad:
        _box(ax, x, y, 0.222, 0.147, text, face, fontsize=6.4, dashed=dashed)

    # 分叉连线：裁决框底部 → 四个状态框顶部
    _connector(ax, 0.5, 0.525, 0.5, 0.470)
    _connector(ax, 0.146, 0.470, 0.854, 0.470)
    for cx in (0.146, 0.382, 0.618, 0.854):
        _arrow(ax, cx, 0.470, cx, 0.431, linewidth=0.9)

    # ── 底部结论条 ──────────────────────────────────────────────────────
    _box(
        ax,
        0.150,
        0.115,
        0.700,
        0.070,
        "Without adjudication a false fix and a real fix look the same:\nboth are a green run",
        "#F2F2F2",
        fontsize=6.5,
    )
    # 汇合轨与结论条上缘（0.185）之间留出可见间隙，箭头止于框缘之外。
    for cx in (0.146, 0.382, 0.618, 0.854):
        _connector(ax, cx, 0.276, cx, 0.216)
    ax.plot([0.146, 0.854], [0.216, 0.216], color=FAINT, linewidth=0.9)
    _arrow(ax, 0.5, 0.216, 0.5, 0.189, linewidth=0.9)

    ax.text(
        0.015,
        0.052,
        "A false fix is a rejected or no-repair pass in a repair-permitted arm only;\n"
        "states with no archived patch or no gold verdict are undecided, never accepted.",
        ha="left",
        va="center",
        fontsize=6.5,
        color=FAINT,
        linespacing=1.5,
    )

    out_dir = Path(os.environ.get("AITESTER_FIGURE_OUT", str(Path(__file__).resolve().parents[3] / "figures_out")))
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / "false_fix_concept.pdf"
    png_path = out_dir / "false_fix_concept.png"
    fig.savefig(pdf_path, format="pdf")
    fig.savefig(png_path, format="png", dpi=300)
    plt.close(fig)
    return [pdf_path, png_path]


if __name__ == "__main__":
    for path in build():
        print(f"[fig] {path} ({path.stat().st_size:,} B)")
