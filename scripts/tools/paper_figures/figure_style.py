r"""投稿级绘图风格与助手函数（house style v2）。

## 来源

风格规范来自公开仓库 `ChenLiu-1996/figures4papers` 的
`scientific-figure-making/` skill（SKILL.md + references/api.md +
references/design-theory.md），本模块是它在**期刊单栏版式**下的落地实现：

1. `references/api.md`：`PALETTE` / `DEFAULT_COLORS` / `FigureStyle` /
   `apply_publication_style` / `create_subplots` / `finalize_figure` /
   `make_grouped_bar` / `annotate_bars` / `make_trend` / `make_heatmap` /
   `make_scatter` 的签名与校验规则逐条照搬（含入参校验）。
2. `references/design-theory.md`：极简轴脊（top/right 关闭）、无边框图例、
   无衬线回退栈、柱顶原位标注、黑色描边、PDF 内嵌字体、300–600 dpi 导出。
3. 结构示意图（概念图 / 流程 / 阶梯）按 `figure_VIGIL/plot_concept.py`
   的做法：`axis("off")`、直接文字标注优先于图例、细箭头、白底文本框。

## 与参考仓库**故意不同**的一处：画布宽度

参考仓库的脚本面向 45in 宽的整版会议图，`\includegraphics[width=\linewidth]`
在其场景下不存在缩放问题。本稿是 Springer `svjour3` 单栏（版心 4.80in）：
画布 13in 缩到 4.8in 时 10pt 文字只剩 3.7pt，不可读。故本模块**按最终排版
宽度原生出图**，并在 `finalize_figure` 里对超宽画布直接抛错（守卫而非警告）。

## 字号刻度（4.8in 画布 ⇒ 缩放比≈1，故即印刷字号）

| 角色 | 字号 | 用途 |
|---|---|---|
| `TITLE_PT` 8.8 | 图内标题（一行） |
| `LABEL_PT` 7.9 | 轴标题 |
| `TICK_PT` 7.3 | 刻度标签 |
| `VALUE_PT` 7.0 | 柱顶 / 段内数值 |
| `NOTE_PT` 6.1 | 口径注（灰色，图底一行） |

## 边界

- 本模块**不含任何论文数字**：数值全部来自 `figure_data`。
- 调用方负责先 `apply_publication_style()` 再建图；本模块已在 import 时
  设好 `Agg` 后端，headless 环境可直接跑。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

# ── 调色板（api.md 的 PALETTE，逐值照搬）───────────────────────────────────
# 语义：蓝=本文方法/关键量，绿=正向/改进，红=对照/基线，neutral=背景/辅助。
PALETTE: dict[str, str] = {
    "blue_main": "#0F4D92",
    "blue_secondary": "#3775BA",
    "green_1": "#DDF3DE",
    "green_2": "#AADCA9",
    "green_3": "#8BCF8B",
    "red_1": "#F6CFCB",
    "red_2": "#E9A6A1",
    "red_strong": "#B64342",
    "neutral": "#CFCECE",
    "highlight": "#FFD700",
    "teal": "#42949E",
    "violet": "#9A4D8E",
}

DEFAULT_COLORS: list[str] = [
    PALETTE["blue_main"],
    PALETTE["green_3"],
    PALETTE["red_strong"],
    PALETTE["teal"],
    PALETTE["violet"],
    PALETTE["neutral"],
]

# 图形描边 / 文本灰阶（design-theory.md §3 的 neutral 家族）
INK = "#272727"
INK_SOFT = "#4D4D4D"
INK_FAINT = "#767676"
BAR_EDGE = "#1A1A1A"

# ── 画布尺寸纪律（本稿专用）────────────────────────────────────────────────
COLUMN_WIDTH_IN = 4.80
MAX_CANVAS_WIDTH_IN = 5.60

# ── 字号刻度 ───────────────────────────────────────────────────────────────
TITLE_PT = 8.8
LABEL_PT = 7.9
TICK_PT = 7.3
VALUE_PT = 7.0
NOTE_PT = 6.1


@dataclass(frozen=True)
class FigureStyle:
    """版式参数（api.md 的 FigureStyle）。

    font_size: 基础字号。本稿单栏图用 7.6；跨栏/整页图可用 15–16，
        大幅对比柱状图可用 24（参考仓库的会议版尺度）。
    axes_linewidth: 轴脊宽度。单栏紧凑图 1.2；大幅柱状图 3。
    use_tex: 仅在确需数学排版且本机装有 LaTeX 时置 True。
    font_family: 无衬线回退栈（Arial → Helvetica → DejaVu Sans）。
        实际生效的栈在 `resolve_fonts()` 里按本机已装字体裁剪——把没装的
        字体名留在 `font.family` 里，matplotlib 会对**每个字形**打一次
        `findfont` 警告，几分钟的日志全是噪音。
    """

    font_size: float = 7.6
    axes_linewidth: float = 1.2
    use_tex: bool = False
    font_family: tuple[str, ...] = ("Arial", "Helvetica", "DejaVu Sans", "sans-serif")


def resolve_fonts(family: Sequence[str]) -> list[str]:
    """按本机已装字体裁剪回退栈，末尾始终保留通用族 `sans-serif`。"""
    from matplotlib import font_manager

    installed = {f.name for f in font_manager.fontManager.ttflist}
    kept = [f for f in family if f in installed or f == "sans-serif"]
    return kept or ["DejaVu Sans", "sans-serif"]


def apply_publication_style(style: FigureStyle | None = None) -> None:
    """统一 rcParams：极简轴脊、无边框图例、矢量字体、白底、内嵌字体。"""
    st = style or FigureStyle()
    family = ["serif"] if st.use_tex else resolve_fonts(list(st.font_family))

    plt.rcParams.update(
        {
            "font.family": family,
            "font.size": st.font_size,
            "axes.titlesize": TITLE_PT,
            "axes.labelsize": LABEL_PT,
            "xtick.labelsize": TICK_PT,
            "ytick.labelsize": TICK_PT,
            "legend.fontsize": TICK_PT,
            "axes.spines.right": False,
            "axes.spines.top": False,
            "axes.linewidth": st.axes_linewidth,
            "axes.edgecolor": INK,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.major.width": 0.9,
            "ytick.major.width": 0.9,
            "xtick.major.size": 3.0,
            "ytick.major.size": 3.0,
            "xtick.major.pad": 2.2,
            "ytick.major.pad": 2.2,
            "legend.frameon": False,
            "legend.handlelength": 1.1,
            "legend.handletextpad": 0.5,
            "legend.columnspacing": 1.1,
            "legend.borderpad": 0.2,
            "svg.fonttype": "none",
            "pdf.fonttype": 42,  # 嵌入 TrueType（非 Type3），排版更稳
            "ps.fonttype": 42,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "lines.linewidth": 1.6,
            "patch.linewidth": 0.8,
            "errorbar.capsize": 2.0,
        }
    )
    if st.use_tex:
        plt.rcParams["text.usetex"] = True


def create_subplots(
    nrows: int = 1,
    ncols: int = 1,
    figsize: tuple[float, float] | None = None,
    **kwargs: Any,
) -> tuple[Figure, np.ndarray]:
    """返回 `(fig, 展平的一维 axes 数组)`（api.md）。"""
    fig, axes = plt.subplots(nrows, ncols, figsize=figsize, **kwargs)
    return fig, np.atleast_1d(axes).ravel()


def canvas_axes(fig: Figure) -> Axes:
    """铺满整张画布的"纸面"坐标系（0–1 数据单位），用于结构示意图。

    结构图的排版单位是"画布比例"，与数据无关；用独立坐标系可以把框、箭头、
    文字放在确定的相对位置上，不必和刻度争夺空间。
    """
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_axis_off()
    return ax


def figure_note(
    fig: Figure,
    text: str,
    y: float = 0.008,
    fontsize: float = NOTE_PT,
    margin: float = 0.010,
) -> None:
    """图底口径注（灰色小字，左对齐，自动折行）。

    口径注**不是**装饰：世代（withdrawn / regenerated）、分母口径、误差带含义
    都靠它落地，删掉等于让读者无法判断数字适用范围。

    折行是必须的：`fig.text` 不会自动换行，长口径注会笔直冲出画布右缘
    （v1 的多张图就是这样被裁掉的）。按画布宽度与字号估算每行字符数。
    """
    import textwrap

    width_pt = (fig.get_size_inches()[0] - 2 * margin * fig.get_size_inches()[0]) * 72.0
    # Arial 小字号的平均字宽 ≈ 0.50 em；保守取 0.52，宁窄勿宽。
    max_chars = max(40, int(width_pt / (0.52 * fontsize)))
    wrapped = "\n".join(textwrap.wrap(" ".join(text.split()), width=max_chars))
    fig.text(margin, y, wrapped, ha="left", va="bottom", fontsize=fontsize, color=INK_FAINT, linespacing=1.45)


def finalize_figure(
    fig: Figure,
    out_path: str | Path,
    formats: Sequence[str] | None = None,
    dpi: int = 600,
    close: bool = True,
    pad: float = 0.02,
    tight: bool = True,
    max_width_in: float | None = MAX_CANVAS_WIDTH_IN,
) -> list[Path]:
    """导出投稿产物（PDF 矢量 + PNG 预览），返回落盘路径列表。

    dpi 默认 600：本稿柱状图元素密集（柱顶数值 + 误差线 + 段内计数），
    300 dpi 下 6.6pt 的斜体 `n` 会糊；PNG 只是预览，PDF 才是投稿件。

    **画布宽度守卫**：画布过宽 ⇒ `\\includegraphics` 缩到栏宽后图内文字
    过小。超限直接抛错，把问题挡在出图阶段而不是审稿人屏幕上。
    """
    if max_width_in is not None:
        width_in = float(fig.get_size_inches()[0])
        if width_in > max_width_in + 1e-6:
            raise ValueError(
                f"画布宽 {width_in:.2f}in 超过上限 {max_width_in:.2f}in："
                f"缩到 {COLUMN_WIDTH_IN}in 栏宽后图内文字会过小。请按栏宽原生出图。"
            )

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if formats is None:
        formats = [out.suffix.lstrip(".").lower()] if out.suffix else ["pdf"]
    formats = [f.lower().lstrip(".") for f in formats]

    saved: list[Path] = []
    for fmt in formats:
        target = out.with_suffix(f".{fmt}")
        fig.savefig(
            target,
            dpi=dpi if fmt in {"png", "jpg", "jpeg", "tif", "tiff"} else None,
            bbox_inches="tight" if tight else None,
            pad_inches=pad,
            format=fmt,
        )
        saved.append(target)
    if close:
        plt.close(fig)
    return saved


# ── 轴面整理 ───────────────────────────────────────────────────────────────


def tidy_axes(
    ax: Axes,
    ylabel: str | None = None,
    xlabel: str | None = None,
    ylim: tuple[float, float] | None = None,
    grid_axis: str | None = None,
) -> None:
    """统一轴面：极简轴脊 + 可选极淡网格 + 轴标题。"""
    for side in ("left", "bottom"):
        ax.spines[side].set_linewidth(plt.rcParams["axes.linewidth"])
        ax.spines[side].set_color(INK)
    if ylim:
        ax.set_ylim(*ylim)
        ax.spines["left"].set_bounds(*ylim)
    if ylabel:
        ax.set_ylabel(ylabel, labelpad=4.0)
    if xlabel:
        ax.set_xlabel(xlabel, labelpad=3.0)
    if ylim:
        ax.set_ylim(*ylim)
    if grid_axis:
        ax.grid(axis=grid_axis, color="#D9D9D9", linewidth=0.5, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(axis=grid_axis, length=0)


# ── 定量图助手 ─────────────────────────────────────────────────────────────


def make_grouped_bar(
    ax: Axes,
    categories: Sequence[str],
    series: Sequence[Sequence[float]],
    labels: Sequence[str],
    ylabel: str = "Value",
    colors: Sequence[str] | None = None,
    annotate: bool = False,
    fmt: str = "{:.1f}",
    yerr: Sequence[Sequence[float]] | None = None,
    error_fmt: str = "yerr",
    bar_width: float = 0.78,
    edge_lw: float = 0.8,
) -> Any:
    """分组柱状图，返回最后一组 `BarContainer`（api.md 契约）。

    校验同 api.md：列数 = categories 长度、各组等长、labels 数 = 组数。
    """
    arrs = [np.asarray(s, dtype=float) for s in series]
    if any(a.ndim != 1 for a in arrs):
        raise ValueError("series 每项必须是一维数组")
    if len(categories) != len(arrs[0]):
        raise ValueError(f"len(categories)={len(categories)} 与 series 列数 {len(arrs[0])} 不一致")
    if any(len(a) != len(arrs[0]) for a in arrs):
        raise ValueError("series 各组长度必须一致")
    if len(labels) != len(arrs):
        raise ValueError(f"labels 数量 {len(labels)} 与 series 组数 {len(arrs)} 不一致")

    n_groups, n_cats = len(arrs), len(categories)
    x = np.arange(n_cats, dtype=float)
    width = bar_width / n_groups
    palette = list(colors) if colors else DEFAULT_COLORS
    if len(palette) < n_groups:
        raise ValueError(f"colors 至少需要 {n_groups} 个")

    containers = []
    for i, (arr, label) in enumerate(zip(arrs, labels, strict=True)):
        offset = (i - (n_groups - 1) / 2) * width
        kwargs: dict[str, Any] = {
            "width": width * 0.94,
            "color": palette[i],
            "edgecolor": BAR_EDGE,
            "linewidth": edge_lw,
            "label": label,
            "zorder": 3,
        }
        if yerr is not None:
            kwargs[error_fmt] = np.asarray(yerr[i], dtype=float)
            kwargs["capsize"] = 2.0
            kwargs["elinewidth"] = 0.9
            kwargs["ecolor"] = INK
        containers.append(ax.bar(x + offset, arr, **kwargs))
    ax.set_xticks(x)
    ax.set_xticklabels(list(categories))
    ax.set_ylabel(ylabel)
    if annotate:
        for container in containers:
            annotate_bars(ax, container, fmt=fmt)
    return containers[-1]


def annotate_bars(
    ax: Axes,
    bars: Any,
    fmt: str = "{:.2f}",
    fontsize: float = VALUE_PT,
    padding: float = 1.6,
    color: str = INK,
    weight: str = "normal",
) -> None:
    """柱顶原位标注（design-theory.md §5）。

    负值柱的标签落在柱**下方**（va=top），否则会压进 0 线。
    """
    for rect in bars:
        height = rect.get_height()
        ax.annotate(
            fmt.format(height),
            xy=(rect.get_x() + rect.get_width() / 2, height),
            xytext=(0, -padding if height < 0 else padding),
            textcoords="offset points",
            ha="center",
            va="top" if height < 0 else "bottom",
            fontsize=fontsize,
            color=color,
            fontweight=weight,
        )


def make_stacked_bar(
    ax: Axes,
    categories: Sequence[str],
    rows: Sequence[Sequence[float]],
    labels: Sequence[str],
    colors: Sequence[str] | None = None,
    ylabel: str = "Value",
    annotate: bool = True,
    fmt: str = "{:.0f}",
    bar_width: float = 0.62,
    min_label_frac: float = 0.055,
    label_inside_color: str = "white",
) -> None:
    """堆叠柱：`rows[i]` 是第 i 个 category 的分段值（自下而上）。

    段内数值只在段高 > `min_label_frac` × 轴上限时写进去（矮段写不下，
    写到外面会与相邻段重叠）；写进去的字用 `label_inside_color`。
    """
    arrs = np.asarray(rows, dtype=float)
    if arrs.ndim != 2:
        raise ValueError("rows 必须是二维（categories × segments）")
    if arrs.shape[0] != len(categories):
        raise ValueError(f"rows 行数 {arrs.shape[0]} 与 categories 数 {len(categories)} 不一致")
    if arrs.shape[1] != len(labels):
        raise ValueError(f"rows 列数 {arrs.shape[1]} 与 labels 数 {len(labels)} 不一致")

    palette = list(colors) if colors else DEFAULT_COLORS
    x = np.arange(len(categories), dtype=float)
    bottom = np.zeros(len(categories), dtype=float)
    top = arrs.sum(axis=1).max()
    for j in range(arrs.shape[1]):
        vals = arrs[:, j]
        ax.bar(
            x,
            vals,
            bottom=bottom,
            width=bar_width,
            color=palette[j],
            edgecolor=BAR_EDGE,
            linewidth=0.8,
            label=labels[j],
            zorder=3,
        )
        if annotate:
            for xi, b, v in zip(x, bottom, vals, strict=True):
                if v <= 0 or v < min_label_frac * top:
                    continue
                ax.text(
                    xi,
                    b + v / 2.0,
                    fmt.format(v),
                    ha="center",
                    va="center",
                    fontsize=VALUE_PT,
                    color=label_inside_color,
                    zorder=4,
                )
        bottom = bottom + vals
    ax.set_xticks(x)
    ax.set_xticklabels(list(categories))
    ax.set_ylabel(ylabel)


def make_hbar(
    ax: Axes,
    categories: Sequence[str],
    values: Sequence[float],
    colors: Sequence[str] | None = None,
    xlabel: str | None = None,
    annotate: bool = True,
    fmt: str = "{:.0f}",
    bar_height: float = 0.66,
    xlim_pad: float = 0.22,
) -> Any:
    """横向单序列条形：类别自下而上按传入顺序排（传序即读序）。"""
    vals = np.asarray(values, dtype=float)
    # 传入顺序 = 自上而下的读序（barh 的 y 轴向上增长，故倒序排）
    y = np.arange(len(categories) - 1, -1, -1, dtype=float)
    palette = list(colors) if colors else [DEFAULT_COLORS[0]] * len(categories)
    bars = ax.barh(y, vals, height=bar_height, color=palette, edgecolor=BAR_EDGE, linewidth=0.8, zorder=3)
    ax.set_yticks(y)
    ax.set_yticklabels(list(categories))
    ax.set_xlim(0, vals.max() * (1 + xlim_pad))
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_linewidth(0.9)
    if xlabel:
        ax.set_xlabel(xlabel, labelpad=3.0)
    if annotate:
        for rect, v in zip(bars, vals, strict=True):
            ax.annotate(
                fmt.format(v),
                xy=(v, rect.get_y() + rect.get_height() / 2),
                xytext=(2.2, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=VALUE_PT,
                color=INK,
            )
    return bars


def make_full_width_bar(
    ax: Axes,
    categories: Sequence[str],
    numerators: Sequence[float],
    denominators: Sequence[float],
    fill_color: str = PALETTE["green_3"],
    rest_color: str = PALETTE["neutral"],
    empty_color: str = "#EDEDED",
    xlabel: str | None = None,
    label_fmt: str = "{num:.0f}/{den:.0f}  ({pct:.0f}%)",
    bar_height: float = 0.62,
) -> list[float]:
    """100% 宽的"分割条"：左段 = 命中，右段 = 未命中，用于比例可视化。

    每条都拉满 100%，读者比较的是**分割点位置**而不是柱高——这种编码在
    分母不同的行之间比较时比长度编码更诚实（柱高会诱导读者比长度）。
    """
    n = len(categories)
    # 传入顺序 = 自上而下的读序
    y = np.arange(n - 1, -1, -1, dtype=float)
    pcts: list[float] = []
    for i, (num, den) in enumerate(zip(numerators, denominators, strict=True)):
        pct = 100.0 * num / den if den else 0.0
        pcts.append(pct)
        ax.barh(y[i], pct, height=bar_height, color=fill_color, edgecolor=BAR_EDGE, linewidth=0.8, zorder=3)
        ax.barh(
            y[i], 100 - pct, left=pct, height=bar_height, color=rest_color, edgecolor=BAR_EDGE, linewidth=0.8, zorder=3
        )
        label = label_fmt.format(num=num, den=den, pct=pct)
        inside = pct > 34
        ax.annotate(
            label,
            xy=(pct / 2 if inside else pct, y[i]),
            xytext=(0, 0) if inside else (2.4, 0),
            textcoords="offset points",
            ha="center" if inside else "left",
            va="center",
            fontsize=VALUE_PT,
            color="white" if inside else INK,
            zorder=5,
        )
    ax.set_yticks(y)
    ax.set_yticklabels(list(categories))
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    if xlabel:
        ax.set_xlabel(xlabel, labelpad=3.0)
    return pcts


def make_trend(
    ax: Axes,
    x: Sequence[float],
    y_series: Sequence[Sequence[float]],
    labels: Sequence[str],
    colors: Sequence[str] | None = None,
    ylabel: str | None = None,
    xlabel: str | None = None,
    show_shadow: bool = True,
) -> None:
    """多序列折线（可选不确定带）。每条序列长度须与 x 一致（api.md）。"""
    xs = np.asarray(x, dtype=float)
    if xs.ndim != 1:
        raise ValueError("x 必须是一维数组")
    arrs = [np.asarray(s, dtype=float) for s in y_series]
    if any(len(a) != len(xs) for a in arrs):
        raise ValueError("每条序列长度必须与 x 一致")
    if len(labels) != len(arrs):
        raise ValueError(f"labels 数量 {len(labels)} 与序列数 {len(arrs)} 不一致")

    palette = list(colors) if colors else DEFAULT_COLORS
    for i, (arr, label) in enumerate(zip(arrs, labels, strict=True)):
        color = palette[i % len(palette)]
        ax.plot(
            xs,
            arr,
            color=color,
            linewidth=1.8,
            label=label,
            zorder=3,
            marker="o",
            markersize=3.2,
            markeredgecolor="white",
            markeredgewidth=0.6,
        )
        if show_shadow and len(arr) > 1:
            ax.fill_between(xs, arr, arr, color=color, alpha=0.12)
    if ylabel:
        ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)


def make_heatmap(
    ax: Axes,
    matrix: Sequence[Sequence[float]],
    x_labels: Sequence[str] | None = None,
    y_labels: Sequence[str] | None = None,
    cmap: str = "magma",
    cbar_label: str | None = None,
    annotate: bool = False,
) -> Any:
    """二维热力图（api.md）。"""
    m = np.asarray(matrix, dtype=float)
    if m.ndim != 2:
        raise ValueError("matrix 必须是二维数组")
    im = ax.imshow(m, cmap=cmap, aspect="auto")
    if x_labels is not None:
        ax.set_xticks(range(len(x_labels)))
        ax.set_xticklabels(list(x_labels), rotation=30, ha="right")
    if y_labels is not None:
        ax.set_yticks(range(len(y_labels)))
        ax.set_yticklabels(list(y_labels))
    if annotate:
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=5.6, color="white")
    if cbar_label:
        cbar = ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
        cbar.set_label(cbar_label)
        cbar.outline.set_linewidth(0.6)
    return im


def make_scatter(
    ax: Axes,
    x: Sequence[float],
    y: Sequence[float],
    label: str | None = None,
    color: str | None = None,
    size: float = 26,
    alpha: float = 0.75,
) -> Any:
    """单序列散点（api.md）。"""
    xs = np.asarray(x, dtype=float)
    ys = np.asarray(y, dtype=float)
    if xs.ndim != 1 or ys.ndim != 1:
        raise ValueError("x / y 必须是一维数组")
    if len(xs) != len(ys):
        raise ValueError(f"x 长度 {len(xs)} 与 y 长度 {len(ys)} 不一致")
    return ax.scatter(
        xs,
        ys,
        s=size,
        alpha=alpha,
        color=color or PALETTE["blue_main"],
        label=label,
        edgecolors=BAR_EDGE,
        linewidths=0.7,
        zorder=3,
    )


# ── 结构示意图助手 ─────────────────────────────────────────────────────────


def flow_box(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    sub: str | None = None,
    face: str = PALETTE["neutral"],
    edge: str = INK,
    text_color: str | None = None,
    title_pt: float = 7.0,
    sub_pt: float = 6.2,
    rounding: float = 0.012,
    lw: float = 1.0,
    align: str = "center",
    pad_x: float = 0.012,
) -> FancyBboxPatch:
    """圆角说明框（可带第二行小字）。

    文字默认居中；`align="left"` 时左对齐（行首标签 + 右侧说明的两段式布局）。
    """
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={rounding}",
        linewidth=lw,
        facecolor=face,
        edgecolor=edge,
        mutation_aspect=1.0,
        zorder=2,
    )
    ax.add_patch(patch)

    color = text_color or ("white" if _is_dark(face) else INK)
    tx = x + pad_x if align == "left" else x + w / 2
    ha = "left" if align == "left" else "center"
    if sub:
        # 两行作为一个整体居中：行距按"点"换算成 canvas 单位（1 单位 = 图高英寸），
        # 否则高框里的标题与副标题会被拉开成两行孤立文字。
        h_in = float(ax.get_figure().get_size_inches()[1])
        line = (max(title_pt, sub_pt) * 1.32 / 72.0) / h_in
        cy = y + h / 2.0
        ax.text(
            tx, cy + line * 0.5, title, ha=ha, va="center", fontsize=title_pt, color=color, fontweight="bold", zorder=3
        )
        ax.text(tx, cy - line * 0.5, sub, ha=ha, va="center", fontsize=sub_pt, color=color, zorder=3)
    else:
        ax.text(tx, y + h / 2, title, ha=ha, va="center", fontsize=title_pt, color=color, zorder=3, linespacing=1.3)
    return patch


def _is_dark(hex_color: str) -> bool:
    """判断底色是否需要反白字（相对亮度阈值 0.55）。"""
    c = hex_color.lstrip("#")
    if len(c) != 6:
        return False
    r, g, b = (int(c[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) < 0.55


def arrow(
    ax: Axes,
    xy_from: tuple[float, float],
    xy_to: tuple[float, float],
    color: str = INK,
    lw: float = 0.9,
    scale: float = 7.0,
    style: str = "-|>",
    ls: str = "-",
    shrink: float = 0.0,
) -> FancyArrowPatch:
    """细箭头（结构图的连接线）。"""
    patch = FancyArrowPatch(
        xy_from,
        xy_to,
        arrowstyle=style,
        mutation_scale=scale,
        linewidth=lw,
        linestyle=ls,
        color=color,
        shrinkA=shrink,
        shrinkB=shrink,
        zorder=1,
    )
    ax.add_patch(patch)
    return patch


def chip(
    ax: Axes,
    x: float,
    y: float,
    text: str,
    face: str = "#FFFFFF",
    edge: str = INK_FAINT,
    color: str = INK,
    fontsize: float = 5.9,
    pad: float = 0.008,
    lw: float = 0.7,
) -> None:
    """小标签块（"zero-LLM" / "historical" 这类属性标记）。"""
    ax.text(
        x,
        y,
        text,
        ha="left",
        va="center",
        fontsize=fontsize,
        color=color,
        zorder=4,
        bbox=dict(boxstyle=f"round,pad={pad},rounding_size=0.006", facecolor=face, edgecolor=edge, linewidth=lw),
    )


def panel_tag(ax: Axes, tag: str, x: float = -0.02, y: float = 1.03, fontsize: float = 8.0) -> None:
    """面板编号（a / b / c），置于轴外左上。"""
    ax.text(x, y, tag, transform=ax.transAxes, ha="right", va="bottom", fontsize=fontsize, fontweight="bold", color=INK)


def legend_row(
    ax: Axes,
    handles: Sequence[Any],
    labels: Sequence[str],
    y: float = 1.02,
    ncols: int | None = None,
    fontsize: float = TICK_PT,
    anchor: tuple[float, float] = (0.5, 1.0),
) -> None:
    """单行无框图例（放在轴上方，不占数据区）。"""
    ax.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=anchor,
        ncols=ncols or len(labels),
        frameon=False,
        fontsize=fontsize,
        handlelength=0.9,
        columnspacing=1.0,
        borderaxespad=0.0,
    )


def set_ticks(ax: Axes, ticks: Sequence[float], axis: str = "x") -> None:
    """固定刻度位置（design-theory.md 的 Manual Tick Positioning）。"""
    from matplotlib.ticker import FixedLocator

    target = ax.xaxis if axis == "x" else ax.yaxis
    target.set_major_locator(FixedLocator(list(ticks)))


def annotate_span(
    ax: Axes,
    x0: float,
    x1: float,
    y: float,
    text: str,
    fontsize: float = VALUE_PT,
    color: str = INK_SOFT,
    lw: float = 0.6,
    tick_frac: float = 0.03,
    text_pad: float = 1.2,
) -> None:
    """跨柱的水平括注（用于"配对差值 / 倍数"这类跨组标注）。

    括注两端的短竖线长度按**轴跨度比例**取（`tick_frac`），不按数据单位取：
    USD 轴的跨度是 0.0028、token 轴是 4136，同一个绝对偏移量在前者会画出
    比整条轴还长的线。
    """
    lo, hi = ax.get_ylim()
    off = tick_frac * (hi - lo)
    ax.plot(
        [x0, x0, x1, x1],
        [y - off, y, y, y - off],
        color=color,
        linewidth=lw,
        clip_on=False,
        zorder=4,
        solid_capstyle="butt",
    )
    ax.annotate(
        text,
        xy=((x0 + x1) / 2.0, y),
        xytext=(0, text_pad),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=fontsize,
        color=color,
        zorder=4,
    )


def rect(
    ax: Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    face: str,
    edge: str | None = None,
    lw: float = 0.8,
    alpha: float = 1.0,
) -> Rectangle:
    """直角矩形（底色带 / 分隔条）。"""
    patch = Rectangle((x, y), w, h, facecolor=face, edgecolor=edge or "none", linewidth=lw, alpha=alpha, zorder=1)
    ax.add_patch(patch)
    return patch
