"""幂等导入 CueLearn 示范课程题库到 PocketBase（course_questions 集合）。"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from course_catalog import COURSE_QUESTIONS  # noqa: E402


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, object] | None = None,
    token: str | None = None,
) -> dict[str, object]:
    """向 PocketBase 发起 JSON 请求，遇非 2xx 直接显式抛出异常。"""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = token
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"PocketBase 请求失败 [{method} {url}] HTTP {err.code}: {detail}") from err


def seed_questions(pb_url: str, email: str, password: str) -> tuple[int, int]:
    """登录 PocketBase 超级管理员并幂等写入或更新全部 32 道课程题目。"""
    base = pb_url.rstrip("/")
    auth = _http_json(
        f"{base}/api/collections/_superusers/auth-with-password",
        method="POST",
        payload={"identity": email, "password": password},
    )
    token = str(auth["token"])

    existing_resp = _http_json(
        f"{base}/api/collections/course_questions/records?perPage=200",
        method="GET",
        token=token,
    )
    existing_map: dict[tuple[str, str, str], str] = {}
    for item in existing_resp.get("items", []):
        key = (str(item["word"]), str(item["stage"]), str(item["item_version"]))
        existing_map[key] = str(item["id"])

    created = 0
    updated = 0
    for q in COURSE_QUESTIONS:
        key = (q["word"], q["stage"], q["item_version"])
        record_payload = dict(q)
        if key in existing_map:
            rec_id = existing_map[key]
            _http_json(
                f"{base}/api/collections/course_questions/records/{urllib.parse.quote(rec_id)}",
                method="PATCH",
                payload=record_payload,
                token=token,
            )
            updated += 1
        else:
            _http_json(
                f"{base}/api/collections/course_questions/records",
                method="POST",
                payload=record_payload,
                token=token,
            )
            created += 1
    return created, updated


def main() -> None:
    """命令行入口：支持指定 PocketBase 地址与超级管理员凭据。"""
    parser = argparse.ArgumentParser(description="幂等导入 CueLearn 示范课程题库")
    parser.add_argument("--pb-url", default=os.environ.get("PB_URL", "http://127.0.0.1:18090"))
    parser.add_argument("--email", default=os.environ.get("PB_ADMIN_EMAIL", "admin@cuelearn.local"))
    parser.add_argument("--password", default=os.environ.get("PB_ADMIN_PASSWORD", ""))
    args = parser.parse_args()

    created, updated = seed_questions(args.pb_url, args.email, args.password)
    print(f"course_questions 种子同步完成：新增 {created} 条，更新 {updated} 条，总计 {len(COURSE_QUESTIONS)} 条。")


if __name__ == "__main__":
    main()
