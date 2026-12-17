"""PocketBase HTTP 封装：负责验证学生 Token 与超级管理员受控读写。"""

from __future__ import annotations

import base64
import json
import threading
import time
from typing import Any
from urllib.parse import quote

import httpx


class PocketBaseAuthError(RuntimeError):
    """用户 Token 无效或过期异常。"""


class PocketBaseNotFoundError(RuntimeError):
    """目标记录不存在异常。"""


def _extract_jwt_exp(token: str) -> float | None:
    """解析 JWT 载荷中的 exp 过期时间戳，失败时返回 None。"""
    try:
        parts = token.split(".")
        if len(parts) < 2:
            return None
        payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
        exp = payload.get("exp")
        return float(exp) if isinstance(exp, (int, float)) else None
    except Exception:
        return None


class PocketBaseClient:
    """面向 FastAPI 的 PocketBase 同步客户端（带超管 Token 过期主动刷新与 401/403/404 失效重试）。"""

    def __init__(
        self,
        base_url: str,
        admin_email: str,
        admin_password: str,
        timeout: float = 10.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        """初始化 PocketBase 客户端连接参数。"""
        self._base_url = base_url.rstrip("/")
        self._admin_email = admin_email
        self._admin_password = admin_password
        self._timeout = timeout
        self._client = http_client or httpx.Client(timeout=timeout)
        self._owns_client = http_client is None
        self._admin_token: str | None = None
        self._admin_token_exp: float = 0.0
        self._admin_token_fetched_at: float = 0.0
        self._lock = threading.Lock()

    def close(self) -> None:
        """关闭内部持有的 HTTP 连接池。"""
        if self._owns_client:
            self._client.close()

    def check_health(self) -> bool:
        """探测 PocketBase `/api/health` 是否正常响应。"""
        try:
            resp = self._client.get(f"{self._base_url}/api/health")
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    def verify_user_token(self, raw_auth_header: str | None) -> dict[str, Any]:
        """校验前端携带的 PocketBase 用户 Token，返回已认证用户记录。"""
        if not raw_auth_header or not raw_auth_header.strip():
            raise PocketBaseAuthError("缺少 Authorization 登录凭据")
        token = raw_auth_header.strip()
        if token.lower().startswith("bearer "):
            token = token[7:].strip()
        if not token:
            raise PocketBaseAuthError("Authorization Token 为空")

        resp = self._client.post(
            f"{self._base_url}/api/collections/users/auth-refresh",
            headers={"Authorization": token},
        )
        if resp.status_code != 200:
            raise PocketBaseAuthError("用户登录状态无效或已过期，请重新登录")
        data = resp.json()
        record = data.get("record")
        if not isinstance(record, dict) or not record.get("id"):
            raise PocketBaseAuthError("无法解析当前登录用户信息")
        return record

    def _ensure_admin_token(self, force_refresh: bool = False) -> str:
        """获取或主动刷新超级管理员 Token，提前 5 分钟续期避免受保护集合误报 404。"""
        with self._lock:
            now = time.time()
            # 距过期不足 300 秒或已缓存超过 1800 秒时主动重新签发，彻底规避过期 Token 退化为游客权限
            stale = (
                self._admin_token is None
                or (self._admin_token_exp > 0 and now >= self._admin_token_exp - 300)
                or (now - self._admin_token_fetched_at >= 1800)
            )
            if not force_refresh and not stale and self._admin_token is not None:
                return self._admin_token
            resp = self._client.post(
                f"{self._base_url}/api/collections/_superusers/auth-with-password",
                json={"identity": self._admin_email, "password": self._admin_password},
            )
            if resp.status_code != 200:
                raise RuntimeError(f"PocketBase 超级管理员认证失败: HTTP {resp.status_code} {resp.text}")
            token = str(resp.json()["token"])
            self._admin_token = token
            self._admin_token_fetched_at = now
            self._admin_token_exp = _extract_jwt_exp(token) or (now + 1800)
            return token

    def _admin_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """以超级管理员身份执行 PocketBase API 请求；遇 401/403/404 时强刷一次 Token 后重试。"""
        fetched_before = self._admin_token_fetched_at
        token = self._ensure_admin_token()
        url = f"{self._base_url}{path}"
        resp = self._client.request(method, url, headers={"Authorization": token}, params=params, json=json_body)
        # PocketBase 超管 Token 失效访问受 owner 规则保护的记录时会返回 404/403，因此一并触发强刷重试
        if resp.status_code in (401, 403, 404) and (time.time() - fetched_before >= 3.0):
            token = self._ensure_admin_token(force_refresh=True)
            resp = self._client.request(method, url, headers={"Authorization": token}, params=params, json=json_body)
        if resp.status_code == 404:
            raise PocketBaseNotFoundError(f"记录不存在: {path}")
        if resp.status_code >= 400:
            raise RuntimeError(f"PocketBase 请求失败 [{method} {path}] HTTP {resp.status_code}: {resp.text}")
        return resp.json() if resp.content else {}

    def get_record(self, collection: str, record_id: str) -> dict[str, Any]:
        """按集合与主键读取单条记录。"""
        return self._admin_request("GET", f"/api/collections/{quote(collection)}/records/{quote(record_id)}")

    def list_records(
        self,
        collection: str,
        *,
        filter_expr: str = "",
        sort: str = "",
        per_page: int = 200,
    ) -> list[dict[str, Any]]:
        """分页拉取指定集合中满足筛选条件的全部记录。"""
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            params: dict[str, Any] = {"page": page, "perPage": per_page}
            if filter_expr:
                params["filter"] = filter_expr
            if sort:
                params["sort"] = sort
            data = self._admin_request("GET", f"/api/collections/{quote(collection)}/records", params=params)
            batch = data.get("items", [])
            items.extend(batch)
            total_pages = int(data.get("totalPages", 1))
            if page >= total_pages or not batch:
                break
            page += 1
        return items

    def create_record(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        """向指定集合写入一条新记录。"""
        return self._admin_request("POST", f"/api/collections/{quote(collection)}/records", json_body=payload)

    def update_record(self, collection: str, record_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """更新指定集合中的已有记录。"""
        return self._admin_request(
            "PATCH",
            f"/api/collections/{quote(collection)}/records/{quote(record_id)}",
            json_body=payload,
        )
