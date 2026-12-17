"""线上 FastAPI 与本机 Orange .pkcls 推理概率一致性校验脚本（断言误差 < 1e-6）。"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path


def verify_parity(base_url: str, golden_path: Path, tol: float = 1e-6) -> None:
    """逐条比对 FastAPI `/ai/debug/parity-check` 与本机 Orange 导出概率。"""
    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    samples = golden["samples"]
    expected_classes = golden["class_values"]
    endpoint = base_url.rstrip("/") + "/ai/debug/parity-check"

    max_diff = 0.0
    for idx, sample in enumerate(samples, start=1):
        body = json.dumps({"features": sample["features"]}).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"第 {idx} 条样本请求失败 HTTP {err.code}: {detail}") from err

        if result["class_values"] != expected_classes:
            raise AssertionError(f"类别顺序不一致：API={result['class_values']} vs Orange={expected_classes}")

        p_orange = float(sample["p_error_orange"])
        p_api = float(result["p_error"])
        diff = abs(p_api - p_orange)
        max_diff = max(max_diff, diff)
        print(f"  [样本 {idx:02d}] round={sample['round_id']} Orange={p_orange:.6f} API={p_api:.6f} diff={diff:.2e}")
        if diff >= tol:
            raise AssertionError(f"样本 {idx} 误差超限：{diff} >= {tol}")

    print(f"一致性校验通过！共核对 {len(samples)} 条样本，最大绝对误差 = {max_diff:.2e} (< {tol:.1e})。")


def main() -> None:
    parser = argparse.ArgumentParser(description="核对 FastAPI 推理与本机 Orange 导出概率完全一致")
    parser.add_argument("--base-url", required=True, help="推理服务根地址，例如 http://8.153.177.51:18080")
    parser.add_argument("--golden", required=True, help="Orange 导出的 golden_predictions.json 路径")
    parser.add_argument("--tol", type=float, default=1e-6)
    args = parser.parse_args()
    verify_parity(args.base_url, Path(args.golden), args.tol)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"一致性校验失败：{exc}", file=sys.stderr)
        sys.exit(1)
