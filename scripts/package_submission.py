"""CueLearn 期末大作业最终提交包一键打包与干净复现校验脚本。"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path


EXCLUDE_DIR_NAMES = {
    ".git",
    ".venv",
    "node_modules",
    ".expo",
    "__pycache__",
    ".pytest_cache",
    ".local",
    "pb_data",
    "outputs",
    "delivery",
    "dev_synthetic",
    "dist",
}

EXCLUDE_FILE_SUFFIXES = {".keystore", ".jks", ".pem", ".key", ".pyc"}
EXCLUDE_FILE_NAMES = {".env", ".env.local", ".env.production"}


def sha256_file(path: Path) -> str:
    """计算指定文件的 SHA-256 校验值。"""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_clean_source_zip(repo_root: Path, zip_path: Path) -> int:
    """将完整工程源码（RN + FastAPI + PB 迁移 + 部署配置 + ML 脚本）打包为干净 ZIP，剔除敏感与缓存文件。"""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    file_count = 0
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(repo_root.rglob("*")):
            if p.is_dir():
                continue
            rel = p.relative_to(repo_root)
            if any(part in EXCLUDE_DIR_NAMES for part in rel.parts):
                continue
            if p.name in EXCLUDE_FILE_NAMES or p.suffix.lower() in EXCLUDE_FILE_SUFFIXES:
                continue
            zf.write(p, arcname=str(Path("CueLearn-Source") / rel))
            file_count += 1
    return file_count


def package_all(repo_root: Path, allow_missing_real_ml: bool = False) -> Path:
    """按老师提交物清单组装 delivery/final_submission/ 并输出校验和 README。"""
    sub_root = repo_root / "delivery" / "final_submission"
    dir_code = sub_root / "1_源码与安装包"
    dir_ml = sub_root / "2_机器学习模型与数据"
    dir_doc = sub_root / "3_项目设计报告"
    dir_vid = sub_root / "4_讲解录像"
    for d in (dir_code, dir_ml, dir_ml / "data", dir_doc, dir_vid):
        d.mkdir(parents=True, exist_ok=True)

    # 1. 干净源码 ZIP + APK + 示范短片
    zip_path = dir_code / "CueLearn-SourceCode.zip"
    n_files = build_clean_source_zip(repo_root, zip_path)

    # 优先打包最新 v2.0 Liquid Glass 签名 APK，不存在时回退 v1.0
    apk_v2 = repo_root / "delivery" / "apk" / "CueLearn-Android-v2.0-LiquidGlass.apk"
    apk_v1 = repo_root / "delivery" / "apk" / "CueLearn-Android-v1.0.apk"
    apk_src = apk_v2 if apk_v2.exists() else apk_v1
    apk_dst = dir_code / apk_src.name
    for old_apk in dir_code.glob("*.apk"):
        if old_apk.name != apk_dst.name:
            old_apk.unlink()
    if apk_src.exists():
        shutil.copy2(apk_src, apk_dst)

    demo_dir_src = repo_root / "delivery" / "demo_media"
    demo_dir_dst = dir_code / "demo_media"
    if demo_dir_src.exists():
        shutil.copytree(demo_dir_src, demo_dir_dst, dirs_exist_ok=True)

    # 2. 真实模型、匿名 CSV、元数据、黄金样例与评估图表
    real_ows = repo_root / "ml" / "review_risk.ows"
    real_pkcls = repo_root / "ml" / "review_model.pkcls"
    real_csv = repo_root / "ml" / "data" / "real_learning_data.csv"
    real_summary = repo_root / "ml" / "data" / "dataset_summary.md"
    real_eval_md = repo_root / "ml" / "evaluation_report.md"
    real_meta = repo_root / "ml" / "model_meta.json"
    real_golden = repo_root / "ml" / "golden_predictions.json"
    assets_dir = repo_root / "delivery" / "assets"

    if real_ows.exists() and real_pkcls.exists() and real_csv.exists():
        shutil.copy2(real_ows, dir_ml / "review_risk.ows")
        shutil.copy2(real_pkcls, dir_ml / "review_model.pkcls")
        shutil.copy2(real_csv, dir_ml / "data" / "real_learning_data.csv")
        if real_summary.exists():
            shutil.copy2(real_summary, dir_ml / "data" / "dataset_summary.md")
        if real_eval_md.exists():
            shutil.copy2(real_eval_md, dir_ml / "字段字典与评估报告.md")
        if real_meta.exists():
            shutil.copy2(real_meta, dir_ml / "model_meta.json")
        if real_golden.exists():
            shutil.copy2(real_golden, dir_ml / "golden_predictions.json")
        charts_dst = dir_ml / "charts"
        charts_dst.mkdir(parents=True, exist_ok=True)
        for chart_name in ("ml_roc_comparison.png", "ml_feature_rank.png", "ml_calibration_confusion.png"):
            src_chart = assets_dir / chart_name
            if src_chart.exists():
                shutil.copy2(src_chart, charts_dst / chart_name)
    elif not allow_missing_real_ml:
        raise FileNotFoundError("缺少正式真实模型产物（ml/review_risk.ows, ml/review_model.pkcls, ml/data/real_learning_data.csv），请先完成真实采集与阶段 5 重训！")

    # 3. 写入一页复现 README 与关键文件 SHA-256 校验值
    checksums: list[str] = [f"- `CueLearn-SourceCode.zip`（{n_files} 个源码文件）: `{sha256_file(zip_path)}`"]
    if apk_dst.exists():
        checksums.append(f"- `{apk_dst.name}`: `{sha256_file(apk_dst)}`")
    if (dir_ml / "review_model.pkcls").exists():
        checksums.append(f"- `review_model.pkcls`: `{sha256_file(dir_ml / 'review_model.pkcls')}`")

    readme = [
        "# CueLearn 期末大作业最终提交说明（README）",
        "",
        "## 1. 交付目录清单",
        "- `1_源码与安装包/`：独立签名 APK、完整源码 ZIP（含 RN 移动端、FastAPI 推理服务、PocketBase 迁移、ECS 部署脚本与示范短片 `demo_media/`）。",
        "- `2_机器学习模型与数据/`：Orange 工作流 `review_risk.ows`（相对路径读取同目录 `data/real_learning_data.csv`）、导出模型 `review_model.pkcls` 与评估报告。",
        "- `3_项目设计报告/`：按老师模板生成的项目报告 `.docx`。",
        "- `4_讲解录像/`：5–8 分钟演示视频与分镜逐字稿。",
        "",
        "## 2. 线上服务入口（上海阿里云 ECS）",
        "- 统一入口：`http://8.153.177.51:18080`",
        "- PocketBase 管理后台：`http://8.153.177.51:18080/_/`",
        "- FastAPI 健康探针：`http://8.153.177.51:18080/ai/health`",
        "",
        "## 3. 本地一键复现顺序",
        "1. 启动 PocketBase：`pocketbase serve --http=127.0.0.1:18090 --dir=./pb_data --migrationsDir=./pb_migrations`。",
        "2. 导入题库：`python scripts/seed_course_data.py --pb-url http://127.0.0.1:18090`。",
        "3. 启动 FastAPI：在 `services/inference/` 下配置 `PB_URL`、`PB_ADMIN_EMAIL`、`PB_ADMIN_PASSWORD`、`MODEL_PKCLS_PATH`，运行 `uvicorn --factory src.main:get_asgi_app --host 127.0.0.1 --port 18000`。",
        "4. 打开 Orange 模型：使用 Orange3 3.41.0 直接双击 `2_机器学习模型与数据/review_risk.ows`。",
        f"5. 手机端体验：安装 `{apk_dst.name}`，将 `demo_media/cuelearn_demo_context.mp4` 与 `.srt` 传入手机导入即可体验完整闭环。",
        "",
        "## 4. 关键产物校验值（SHA-256）",
        *checksums,
        "",
        "## 5. 环境锁定版本",
        "- Python `3.13.18` · Orange3 `3.41.0` · scikit-learn `1.7.2` · NumPy `2.3.5` · PocketBase `0.40.4` · Expo SDK `58`",
    ]
    (dir_code / "README-复现与运行说明.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    return sub_root


def main() -> None:
    parser = argparse.ArgumentParser(description="打包 CueLearn 期末提交物")
    parser.add_argument("--allow-skeleton", action="store_true", help="Pass 1 骨架打包模式（允许尚未生成正式真实模型）")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    out = package_all(root, allow_missing_real_ml=args.allow_skeleton)
    print(f"提交包已更新：{out}")


if __name__ == "__main__":
    main()
