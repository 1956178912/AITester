#!/usr/bin/python3
"""QuixBugs 官方 oracle 阳性/阴性对照（零 LLM）。

为官方 QuixBugs oracle 提供阳性/阴性对照。
本脚本对 41 个有 gold 材料的 QuixBugs 程序任务逐一执行两类零模型调用对照：

- 阴性对照（negative）：把官方测试跑在**缺陷版**源码上
  （`~/.cache/aitester/quixbugs/python_programs/<prog>.py`，与数据集加载
  器同源），期望 verdict == red（测试应当失败）。
- 阳性对照（positive）：把官方测试跑在 **gold 修复版**源码上
  （JSONL 行内 `task_metadata.fixed`，与 `correct_python_programs/<prog>.py`
  逐字节一致），期望 verdict == gold（测试应当全绿）。

执行原语与稿件 Table 10（false-fix 裁决表）完全同源：
`src.tools.detection_gates.run_official_tests`。零模型调用；
只需要本地 QuixBugs 数据目录（`AITESTER_QUIXBUGS_DATA` 或默认缓存）与
这份已归档的 JSONL 行。

输出：experiments/manifests/quixbugs_oracle_controls_20261218.json
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.tools.detection_gates import run_official_tests  # noqa: E402

SOURCE = Path(os.environ.get("AITESTER_RESULTS_ROOT", str(ROOT))) / (
    "experiments/results/test_run_20261122T162000Z/llm_sweep/"
    "deepseek-flash__single_agent__quixbugs/INCREMENTAL_RESULTS.jsonl"
)
OUT_PATH = ROOT / "experiments/manifests/quixbugs_oracle_controls_20261218.json"


def _quixbugs_root() -> Path:
    """与 QuixBugsDataset 同口径解析数据根目录（env > 默认缓存目录）。"""
    env = os.getenv("AITESTER_QUIXBUGS_DATA", "").strip()
    if env:
        return Path(env)
    return Path.home() / ".cache" / "aitester" / "quixbugs"


def _public_test_cases(root: Path, prog: str) -> str:
    """R23 deposit strips task_metadata; load official tests from the public package."""
    for base in (root / "python_testcases", root / "repo" / "python_testcases"):
        for name in (f"test_{prog}.py", f"{prog}_test.py", f"{prog}.py"):
            path = base / name
            if path.is_file():
                return path.read_text(encoding="utf-8")
    return ""


def _public_fixed_code(root: Path, prog: str) -> str:
    """R23 deposit strips task_metadata; load gold code from the public package."""
    for base in (root / "correct_python_programs", root / "repo" / "correct_python_programs"):
        path = base / f"{prog}.py"
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return ""


def main() -> int:
    """对 41 个 gold 任务跑阴性/阳性对照并写盘。"""
    root = _quixbugs_root()
    rows: list[dict[str, Any]] = []
    for line in SOURCE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        task_id = row.get("task_id", "")
        if task_id.endswith("_test"):
            continue  # 9 个 *_test 模块无 gold 材料，不在对照范围
        res = (row.get("results") or {}).get("single_agent") or {}
        md = res.get("task_metadata") or {}
        prog = md.get("program") or task_id.split("__")[-1]
        test_code = md.get("test_cases") or _public_test_cases(root, prog)
        fixed_code = md.get("fixed") or _public_fixed_code(root, prog)
        buggy_path = root / "python_programs" / f"{prog}.py"
        buggy_code = buggy_path.read_text(encoding="utf-8") if buggy_path.is_file() else ""
        neg = run_official_tests(test_code, buggy_code, prog, md)
        pos = run_official_tests(test_code, fixed_code, prog, md)
        rows.append(
            {
                "task_id": task_id,
                "program": prog,
                "negative_expected": "red",
                "negative_verdict": neg.get("verdict"),
                "negative_reason": neg.get("reason"),
                "negative_rc": neg.get("rc"),
                "negative_passed": int(neg.get("passed") or 0),
                "negative_failed": int(neg.get("failed") or 0),
                "positive_expected": "gold",
                "positive_verdict": pos.get("verdict"),
                "positive_reason": pos.get("reason"),
                "positive_rc": pos.get("rc"),
                "positive_passed": int(pos.get("passed") or 0),
                "positive_failed": int(pos.get("failed") or 0),
            }
        )
    n = len(rows)
    summary = {
        "tasks": n,
        "negative_red": sum(1 for r in rows if r["negative_verdict"] == "red"),
        "negative_not_red": sum(1 for r in rows if r["negative_verdict"] != "red"),
        "positive_gold": sum(1 for r in rows if r["positive_verdict"] == "gold"),
        "positive_not_gold": sum(1 for r in rows if r["positive_verdict"] != "gold"),
        "both_as_expected": sum(1 for r in rows if r["negative_verdict"] == "red" and r["positive_verdict"] == "gold"),
    }
    payload = {
        "generated_at": "2026-12-18",
        "caliber": (
            "official QuixBugs tests via run_official_tests on defective source "
            "(negative control, expect red) and gold-fixed source (positive control, "
            "expect gold); zero model calls"
        ),
        "source": "experiments/results/" + str(SOURCE).split("experiments/results/")[-1],
        "quixbugs_root": str(root),
        "summary": summary,
        "rows": rows,
    }
    out_path = Path(os.environ.get("AITESTER_MANIFEST_OUT", str(OUT_PATH)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
