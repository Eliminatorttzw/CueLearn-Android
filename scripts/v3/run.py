"""CueLearn v3 统一可执行检查、测试、评估、构建与验收汇报入口（scripts/v3/run.py）。

用法示例：
  python scripts/v3/run.py doctor
  python scripts/v3/run.py test --suite contract
  python scripts/v3/run.py test --suite learning
  python scripts/v3/run.py test --suite ui
  python scripts/v3/run.py evaluate --target now --config ml/v3/config.json
  python scripts/v3/run.py evaluate --target retention_24h --config ml/v3/config.json
  python scripts/v3/run.py verify-parity [--base-url http://8.153.177.51:18080]
  python scripts/v3/run.py build-android --profile local|eas
  python scripts/v3/run.py report
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
MOBILE_DIR = REPO_ROOT / "frontend" / "mobile"
INFERENCE_DIR = REPO_ROOT / "services" / "inference"
ARTIFACTS_DIR = REPO_ROOT / "artifacts" / "v3"
DOCS_DIR = REPO_ROOT / "docs" / "v3"


def _resolve_python() -> str:
    candidates = [
        REPO_ROOT / "services" / "inference" / ".venv" / "Scripts" / "python.exe",
        Path(r"D:\CueLearn-Final\CueLearn-final-android\services\inference\.venv\Scripts\python.exe"),
        Path(sys.executable),
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return sys.executable


def _resolve_pb_binary() -> str | None:
    env_pb = os.environ.get("PB_BINARY", "").strip()
    if env_pb and Path(env_pb).exists():
        return env_pb
    default_d = Path(r"D:\CueLearn-Final\local-storage\bin\pocketbase.exe")
    if default_d.exists():
        return str(default_d)
    return shutil.which("pocketbase")


def _run(cmd: list[str], cwd: Path | None = None, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(cmd, cwd=str(cwd or REPO_ROOT), env=env, text=True, capture_output=False)


def cmd_doctor() -> int:
    py = _resolve_python()
    pb = _resolve_pb_binary()
    info = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(REPO_ROOT),
        "platform": platform.platform(),
        "python": py,
        "pocketbase_binary": pb or "MISSING",
        "node": shutil.which("node") or "MISSING",
        "npm": shutil.which("npm") or "MISSING",
        "git": shutil.which("git") or "MISSING",
        "gh": shutil.which("gh") or "MISSING",
        "java": shutil.which("java") or "MISSING",
        "adb": shutil.which("adb") or "MISSING",
        "android_home": os.environ.get("ANDROID_HOME") or "MISSING",
        "model_pkcls_exists": (REPO_ROOT / "ml" / "review_model.pkcls").exists(),
        "v3_workflows": {
            "review_now": (REPO_ROOT / "ml" / "v3" / "review_now.ows").exists(),
            "retention_24h": (REPO_ROOT / "ml" / "v3" / "retention_24h.ows").exists(),
        },
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS_DIR / "doctor.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def cmd_test(suite: str) -> int:
    py = _resolve_python()
    pb = _resolve_pb_binary()
    env_extra = {"PB_BINARY": pb} if pb else {}

    if suite == "contract":
        r1 = _run([py, "-m", "pytest", str(INFERENCE_DIR / "tests" / "test_inference_api.py"), str(INFERENCE_DIR / "tests" / "test_v3_adaptive_ring.py"), "-v"], env_extra=env_extra)
        return r1.returncode
    if suite == "learning":
        r1 = _run([py, "-m", "pytest", str(INFERENCE_DIR / "tests" / "test_v3_learning_integrity.py"), "-v"], env_extra=env_extra)
        return r1.returncode
    if suite == "ui":
        r_tsc = _run(["node", str(MOBILE_DIR / "node_modules" / "typescript" / "bin" / "tsc"), "--noEmit"], cwd=MOBILE_DIR)
        if r_tsc.returncode != 0:
            return r_tsc.returncode
        r_unit = _run(["node", str(MOBILE_DIR / "tests" / "ringMath.test.mjs")], cwd=MOBILE_DIR)
        return r_unit.returncode
    raise ValueError(f"未知测试套件：{suite}")


def cmd_evaluate(target: str, config: str) -> int:
    py = _resolve_python()
    return _run([py, str(REPO_ROOT / "ml" / "v3" / "evaluate_v3.py"), "--target", target, "--config", config]).returncode


def cmd_verify_parity(base_url: str | None) -> int:
    py = _resolve_python()
    golden = REPO_ROOT / "ml" / "golden_predictions.json"
    if base_url:
        return _run([py, str(REPO_ROOT / "scripts" / "verify_model_parity.py"), "--base-url", base_url, "--golden", str(golden)]).returncode
    # 无远程地址时执行本地加载器与 10 条黄金样例 <1e-6 校验
    return _run([py, "-m", "pytest", str(INFERENCE_DIR / "tests" / "test_v3_learning_integrity.py"), "-k", "T14", "-v"]).returncode


def cmd_build_android(profile: str) -> int:
    if profile == "local":
        if not os.environ.get("ANDROID_HOME") or not shutil.which("adb"):
            print("ENVIRONMENT_BLOCKED: 本机缺少 ANDROID_HOME / Android SDK，请使用已授权的 --profile eas 执行 Expo EAS 云构建。")
            return 2
        return _run(["npx", "expo", "prebuild", "--platform", "android", "--non-interactive"], cwd=MOBILE_DIR).returncode
    if profile == "eas":
        env_extra = {"npm_config_cache": r"D:\CueLearn-Final\local-storage\cache\npm"}
        return _run(["npx", "eas-cli", "build", "--platform", "android", "--profile", "preview", "--non-interactive"], cwd=MOBILE_DIR, env_extra=env_extra).returncode
    raise ValueError(f"未知构建配置：{profile}")


def cmd_report() -> int:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {"generated_at_utc": datetime.now(timezone.utc).isoformat(), "checks": {}}
    checks = [
        ("doctor", lambda: cmd_doctor()),
        ("test_ui", lambda: cmd_test("ui")),
        ("test_learning", lambda: cmd_test("learning")),
        ("test_contract", lambda: cmd_test("contract")),
        ("eval_now", lambda: cmd_evaluate("now", str(REPO_ROOT / "ml" / "v3" / "config.json"))),
        ("eval_retention_24h", lambda: cmd_evaluate("retention_24h", str(REPO_ROOT / "ml" / "v3" / "config.json"))),
        ("verify_parity_local", lambda: cmd_verify_parity(None)),
    ]
    all_ok = True
    for name, fn in checks:
        rc = fn()
        status = "PASSED" if rc == 0 else "FAILED"
        if rc != 0:
            all_ok = False
        results["checks"][name] = {"exit_code": rc, "status": status}

    (ARTIFACTS_DIR / "verification_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_lines = [
        "# CueLearn v3 自动化验收报告（test-report.md）",
        "",
        f"- **生成时间（UTC）**：`{results['generated_at_utc']}`",
        f"- **总体结论**：`{'ALL_PASSED' if all_ok else 'HAS_FAILURES'}`",
        "",
        "| 检查项 | 返回码 | 状态 |",
        "| --- | ---: | --- |",
    ]
    for name, val in results["checks"].items():
        md_lines.append(f"| `{name}` | `{val['exit_code']}` | **{val['status']}** |")
    (DOCS_DIR / "test-report.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\n[REPORT] 汇总已写入 {ARTIFACTS_DIR / 'verification_report.json'} 与 {DOCS_DIR / 'test-report.md'}")
    return 0 if all_ok else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="CueLearn v3 统一执行与验证脚本")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    p_test = sub.add_parser("test")
    p_test.add_argument("--suite", choices=["contract", "learning", "ui"], required=True)
    p_eval = sub.add_parser("evaluate")
    p_eval.add_argument("--target", choices=["now", "retention_24h"], required=True)
    p_eval.add_argument("--config", default=str(REPO_ROOT / "ml" / "v3" / "config.json"))
    p_par = sub.add_parser("verify-parity")
    p_par.add_argument("--base-url", default=None)
    p_bld = sub.add_parser("build-android")
    p_bld.add_argument("--profile", choices=["local", "eas"], default="local")
    sub.add_parser("report")

    args = parser.parse_args()
    if args.command == "doctor":
        rc = cmd_doctor()
    elif args.command == "test":
        rc = cmd_test(args.suite)
    elif args.command == "evaluate":
        rc = cmd_evaluate(args.target, args.config)
    elif args.command == "verify-parity":
        rc = cmd_verify_parity(args.base_url)
    elif args.command == "build-android":
        rc = cmd_build_android(args.profile)
    else:
        rc = cmd_report()
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
