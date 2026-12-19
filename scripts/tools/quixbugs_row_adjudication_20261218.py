#!/usr/bin/python3
"""QuixBugs 逐行裁决工件（零 LLM）：为稿件裁决表（Table 10）生成逐 declared pass 的记录。

背景：此前的聚合 JSON（ADJUDICATION.json）没有逐行 verdict 文件，无法把
78 accepted / 3 rejected / 4 no repair 的汇总逐行对齐到 task_id。本脚本用
已归档的 shipped patch 与官方 QuixBugs 测试模块在本地重跑裁决，输出逐行工件。

口径（与稿件 §3.6、附录 A 一致）：
- 只统计 declared pass 行（passed == True）；
- iterations == 0 且 patch 为空 → no_repair（不跑官方测试）；
- iterations >= 1 且 patch 为空 → undecided（补丁未落盘，不猜测）；
- patch 非空 → normalize_patch_text 后应用为候选代码，调用
  src.tools.detection_gates.run_official_tests 在官方 test_cases 上执行：
  verdict gold → accepted；red → rejected；unavailable → undecided。

输出：experiments/manifests/quixbugs_adjudication_rows_20261218.json
零模型调用；只依赖本地 Python 环境与已归档的 JSONL 行。
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments._m1_metrics import _target_code_after_patch  # noqa: E402
from src.tools.detection_gates import run_official_tests  # noqa: E402

# 四个来源文件：两个 single_agent 替换格与两个 pipeline 主批格；
# 另加两个 plain 格用于核对全臂 85 个 declared pass（稿件 Table 10 合计）。
SOURCES: tuple[tuple[str, str, str], ...] = (
    (
        "deepseek",
        "single_agent",
        "experiments/results/test_run_20261122T162000Z/llm_sweep/deepseek-flash__single_agent__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
    (
        "mimo",
        "single_agent",
        "experiments/results/test_run_20261122T162000Z/llm_sweep/mimo-v2-6-pro__single_agent__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
    (
        "deepseek",
        "aitester",
        "experiments/results/test_run_20261106T101605Z/llm_sweep/deepseek-flash__aitester__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
    (
        "mimo",
        "aitester",
        "experiments/results/test_run_20261106T101605Z/llm_sweep/mimo-v2-6-pro__aitester__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
    (
        "deepseek",
        "plain_llm",
        "experiments/results/test_run_20261106T101605Z/llm_sweep/deepseek-flash__plain_llm__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
    (
        "mimo",
        "plain_llm",
        "experiments/results/test_run_20261106T101605Z/llm_sweep/mimo-v2-6-pro__plain_llm__quixbugs/INCREMENTAL_RESULTS.jsonl",
    ),
)

OUT_PATH = ROOT / "experiments/manifests/quixbugs_adjudication_rows_20261218.json"


def _module_name(task_id: str) -> str:
    """从 task_id 末段派生模块名（与 _extract_gold_material 同口径）。"""
    return task_id.split("__")[-1].replace("-", "_")[:50]


def _public_test_cases(task_id: str) -> str:
    """从公开 QuixBugs 包的 testcases 目录读取官方测试（R23 deposit 不含 task_metadata）。"""
    prog = task_id.split("__")[-1]
    root = Path(os.environ.get("AITESTER_QUIXBUGS_DATA", str(Path.home() / ".cache" / "aitester" / "quixbugs")))
    for base in (root / "python_testcases", root / "repo" / "python_testcases"):
        for name in (f"test_{prog}.py", f"{prog}_test.py"):
            path = base / name
            if path.is_file():
                return path.read_text(encoding="utf-8")
    return ""


def adjudicate_row(task_id: str, res: dict[str, Any]) -> dict[str, Any]:
    """对一行 declared pass 生成逐行裁决记录。

    Args:
        task_id: QuixBugs 任务标识。
        res: JSONL 行里的 results[arm] 字典。

    Returns:
        含 task_id、iterations、patch_present、patch_sha256_12、verdict、
        rc、passed、failed、error、skipped、reason 的字典。
    """
    patch = str(res.get("patch") or "")
    iterations = res.get("iterations")
    md = res.get("task_metadata") or {}
    base = {
        "task_id": task_id,
        "iterations": iterations,
        "patch_present": bool(patch.strip()),
        "patch_sha256_12": hashlib.sha256(patch.encode("utf-8")).hexdigest()[:12] if patch.strip() else "",
    }
    if not patch.strip():
        if iterations in (0, None):
            return {
                **base,
                "verdict": "no_repair",
                "rc": None,
                "passed": 0,
                "failed": 0,
                "error": 0,
                "skipped": 0,
                "reason": "no_repair_attempted",
            }
        return {
            **base,
            "verdict": "undecided",
            "rc": None,
            "passed": 0,
            "failed": 0,
            "error": 0,
            "skipped": 0,
            "reason": "repair_ran_no_patch_archived",
        }
    patched_code = _target_code_after_patch("", patch)
    test_cases = str(md.get("test_cases") or "") or _public_test_cases(task_id)
    out = run_official_tests(
        test_cases,
        patched_code,
        _module_name(task_id),
        md,
    )
    verdict_raw = out.get("verdict")
    if verdict_raw == "gold":
        verdict = "accepted"
    elif verdict_raw == "red":
        verdict = "rejected"
    else:
        verdict = "undecided"
    return {
        **base,
        "verdict": verdict,
        "rc": out.get("rc"),
        "passed": int(out.get("passed") or 0),
        "failed": int(out.get("failed") or 0),
        "error": int(out.get("error") or 0),
        "skipped": int(out.get("skipped") or 0),
        "reason": str(out.get("reason") or ""),
    }


def main() -> int:
    """生成逐行裁决工件并打印与稿件 Table 10 的对账汇总。"""
    rows: list[dict[str, Any]] = []
    per_cell: dict[str, dict[str, int]] = {}
    rows_root = Path(os.environ.get("AITESTER_RESULTS_ROOT", str(ROOT)))
    for model, arm, rel in SOURCES:
        path = rows_root / rel
        if not path.is_file():
            raise SystemExit(f"missing source file: {rel}")
        cell_key = f"{model}|{arm}"
        counts = per_cell.setdefault(
            cell_key, {"declared": 0, "accepted": 0, "rejected": 0, "no_repair": 0, "undecided": 0}
        )
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            task_id = row.get("task_id")
            results = row.get("results") or {}
            res = results.get(arm) or next(iter(results.values()), {})
            if res.get("passed") is not True:
                continue
            rec = adjudicate_row(str(task_id), res)
            rec.update({"model": model, "arm": arm})
            rows.append(rec)
            counts["declared"] += 1
            counts[rec["verdict"]] += 1
    totals = {
        k: sum(c[k] for c in per_cell.values()) for k in ("declared", "accepted", "rejected", "no_repair", "undecided")
    }
    payload = {
        "generated_at": "2026-12-18",
        "caliber": "declared pass rows adjudicated with shipped patch + official QuixBugs test_cases; zero model calls",
        "sources": [rel for _, _, rel in SOURCES],
        "totals": totals,
        "per_cell": per_cell,
        "rows": rows,
    }
    out_path = Path(os.environ.get("AITESTER_MANIFEST_OUT", str(OUT_PATH)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    try:
        shown = out_path.relative_to(ROOT)
    except ValueError:
        shown = out_path
    print(f"[rows] {len(rows)} declared passes -> {shown}")
    print(f"[totals] {totals}")
    for k, v in per_cell.items():
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
