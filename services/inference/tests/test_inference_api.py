"""FastAPI 自适应复习与推理服务真实集成测试。

测试直接连接临时启动的真实 PocketBase 0.40.4 实例（不使用 mock 仓储），
验证账号隔离、服务端判分、幂等去重、采集默认分支以及加载真实 Orange .pkcls 的高低风险双分支。
"""

from __future__ import annotations

import json
import os
import pickle
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import InferenceSettings  # noqa: E402
from src.main import create_app  # noqa: E402


PB_BINARY = Path(os.environ.get("PB_BINARY", "pocketbase"))
REPO_ROOT = Path(__file__).resolve().parents[3]
PB_MIGRATIONS = REPO_ROOT / "pb_migrations"
SEED_SCRIPT = REPO_ROOT / "scripts" / "seed_course_data.py"


def _find_free_port() -> int:
    """申请本机空闲回环端口，避免与开发库冲突。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def live_pb(tmp_path_factory: pytest.TempPathFactory) -> str:
    """启动独立的临时 PocketBase 实例并导入 32 道示范题目。"""
    assert PB_BINARY.exists(), f"未找到 PocketBase 二进制：{PB_BINARY}"
    pb_dir = tmp_path_factory.mktemp("pb_test_data")
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    subprocess.run(
        [
            str(PB_BINARY),
            "superuser",
            "upsert",
            "testadmin@cuelearn.local",
            "TestAdminPass123!",
            f"--dir={pb_dir}",
            f"--migrationsDir={PB_MIGRATIONS}",
        ],
        check=True,
        capture_output=True,
    )

    proc = subprocess.Popen(
        [
            str(PB_BINARY),
            "serve",
            f"--http=127.0.0.1:{port}",
            f"--dir={pb_dir}",
            f"--migrationsDir={PB_MIGRATIONS}",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(40):
            try:
                r = httpx.get(f"{base_url}/api/health", timeout=1.0)
                if r.status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.2)
        else:
            raise RuntimeError("测试 PocketBase 启动超时")

        subprocess.run(
            [
                sys.executable,
                str(SEED_SCRIPT),
                "--pb-url",
                base_url,
                "--email",
                "testadmin@cuelearn.local",
                "--password",
                "TestAdminPass123!",
            ],
            check=True,
        )
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _register_and_login(pb_url: str, email: str, password: str) -> tuple[str, str]:
    """在真实 PocketBase 注册普通学习者账号并换取登录 Token。"""
    resp = httpx.post(
        f"{pb_url}/api/collections/users/records",
        json={"email": email, "password": password, "passwordConfirm": password},
        timeout=10.0,
    )
    assert resp.status_code in (200, 201), resp.text
    auth = httpx.post(
        f"{pb_url}/api/collections/users/auth-with-password",
        json={"identity": email, "password": password},
        timeout=10.0,
    )
    assert auth.status_code == 200, auth.text
    data = auth.json()
    return str(data["record"]["id"]), str(data["token"])


def _create_word(pb_url: str, user_id: str, token: str, word: str, meaning: str) -> str:
    """以当前登录学生身份收藏一个生词并返回词条 ID。"""
    resp = httpx.post(
        f"{pb_url}/api/collections/vocabulary_items/records",
        headers={"Authorization": token},
        json={"owner": user_id, "word": word, "meaning": meaning},
        timeout=10.0,
    )
    assert resp.status_code in (200, 201), resp.text
    return str(resp.json()["id"])


def test_采集模式完整闭环与跨账号隔离及幂等防重(live_pb: str) -> None:
    """未部署模型时应显式走 default 普通复习，且严格保证跨账号隔离、首答幂等与题库保密。"""
    user_a, token_a = _register_and_login(live_pb, "alice@test.local", "Password123!")
    user_b, token_b = _register_and_login(live_pb, "bob@test.local", "Password123!")

    # 普通用户无法直接从 PocketBase 读取题库答案
    direct_q = httpx.get(
        f"{live_pb}/api/collections/course_questions/records",
        headers={"Authorization": token_a},
        timeout=10.0,
    )
    assert direct_q.status_code in (401, 403)

    word_a = _create_word(live_pb, user_a, token_a, "context", "上下文；语境")
    settings = InferenceSettings(
        pb_url=live_pb,
        pb_admin_email="testadmin@cuelearn.local",
        pb_admin_password="TestAdminPass123!",
        model_pkcls_path=None,
        model_meta_path=None,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        # 1. 健康探针
        h = client.get("/ai/health")
        assert h.status_code == 200
        assert h.json()["pb_connected"] is True
        assert h.json()["model_loaded"] is False

        # 2. 跨账号越权必须返回 403
        forbidden = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token_b}"},
            json={"word_item_id": word_a},
        )
        assert forbidden.status_code == 403

        # 3. 账号 A 发起复习：只拿到脱敏诊断题，不含答案
        started = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"word_item_id": word_a},
        )
        assert started.status_code == 200, started.text
        start_body = started.json()
        assert start_body["decision_source"] == "default"
        assert "answer_index" not in start_body["question"]
        round_id = start_body["round_id"]

        # 4. 重复 start（切后台/重进）应幂等恢复同一轮，不新建第二轮
        resumed = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"word_item_id": word_a},
        )
        assert resumed.status_code == 200
        assert resumed.json()["round_id"] == round_id
        assert resumed.json()["resumed"] is True

        # 5. 提交无提示首答（答错选项 2），服务端判分为 first_answer_wrong=1
        sub1 = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"round_id": round_id, "selected_index": 2, "client_event_id": "evt-1"},
        )
        assert sub1.status_code == 200, sub1.text
        body1 = sub1.json()
        assert body1["first_answer_wrong"] == 1
        assert body1["feedback_mode"] == "error_remediation"
        assert body1["duplicate_submit"] is False
        assert body1["next_task"]["stage"] == "consolidation"

        # 6. 重复提交即使改选正确选项 0，也不得篡改首答判分
        sub2 = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"round_id": round_id, "selected_index": 0, "client_event_id": "evt-2"},
        )
        assert sub2.status_code == 200
        assert sub2.json()["duplicate_submit"] is True
        assert sub2.json()["first_answer_wrong"] == 1

        # 7. 提交后续巩固与自评，同步写入 review_events
        fu = client.post(
            "/ai/review/followup",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "round_id": round_id,
                "action_taken": "replay_and_consolidate",
                "replay_succeeded": True,
                "followup_selected_index": 0,
                "followup_stage": "consolidation",
                "followup_item_version": body1["next_task"]["item_version"],
                "self_rating": "unsure",
            },
        )
        assert fu.status_code == 200, fu.text
        assert fu.json()["followup_correct"] is True
        assert fu.json()["self_rating"] == "unsure"


def test_加载真实Orange模型区分高低风险与冷启动(live_pb: str, tmp_path: Path) -> None:
    """使用真实 Orange3 训练微型 .pkcls，验证同为首答正确时高低风险返回不同推荐动作。"""
    import Orange
    from Orange.classification import LogisticRegressionLearner
    from Orange.data import ContinuousVariable, DiscreteVariable, Domain, Table

    # 用真实 Orange3 构造有明确区分规律的小样本并保存 .pkcls
    domain = Domain(
        [
            ContinuousVariable("prior_review_count"),
            ContinuousVariable("hours_since_last_review"),
            ContinuousVariable("prior_unaided_count"),
            ContinuousVariable("prior_unaided_accuracy"),
            DiscreteVariable("last_rating", values=("forgot", "unsure", "remembered", "none")),
            ContinuousVariable("pre_word_lookup_count"),
            ContinuousVariable("pre_context_replay_count"),
            ContinuousVariable("pre_study_seconds"),
            ContinuousVariable("word_difficulty_level"),
        ],
        DiscreteVariable("first_answer_wrong", values=("0", "1")),
    )
    rows = [
        # 高风险样本（多次查词、难度高、上次忘记、正确率低） -> 1
        [1, 72.0, 1, 0.0, "forgot", 6, 0, 12.0, 3, "1"],
        [1, 96.0, 1, 0.0, "forgot", 5, 0, 10.0, 3, "1"],
        [0, None, 0, None, "none", 7, 0, 8.0, 3, "1"],
        [1, 60.0, 2, 0.0, "unsure", 6, 1, 15.0, 3, "1"],
        [0, None, 0, None, "none", 8, 0, 9.0, 3, "1"],
        # 低风险样本（查词少、回听多、上次记得、正确率高） -> 0
        [3, 4.0, 3, 1.0, "remembered", 1, 4, 80.0, 1, "0"],
        [4, 2.0, 4, 1.0, "remembered", 0, 5, 95.0, 1, "0"],
        [2, 6.0, 2, 1.0, "remembered", 1, 3, 70.0, 1, "0"],
        [3, 5.0, 3, 1.0, "remembered", 1, 4, 85.0, 1, "0"],
        [2, 3.0, 2, 1.0, "remembered", 0, 4, 90.0, 1, "0"],
    ]
    table = Table.from_list(domain, rows)
    model = LogisticRegressionLearner(C=1.0)(table)

    pkcls_path = tmp_path / "test_review_model.pkcls"
    meta_path = tmp_path / "model_meta.json"
    with pkcls_path.open("wb") as fh:
        pickle.dump(model, fh)
    meta_path.write_text(json.dumps({"model_version": "unit-test-v1", "threshold": 0.5}), encoding="utf-8")

    user_id, token = _register_and_login(live_pb, "carol@test.local", "Password123!")
    word_cold = _create_word(live_pb, user_id, token, "retain", "记住")
    word_high = _create_word(live_pb, user_id, token, "ambiguous", "模棱两可的")
    word_low = _create_word(live_pb, user_id, token, "context", "语境")

    now_past = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S.000Z")
    # 给 ambiguous 写入高风险作答前行为（多次查词、无回听）
    for idx in range(7):
        r = httpx.post(
            f"{live_pb}/api/collections/study_behaviors/records",
            headers={"Authorization": token},
            json={
                "owner": user_id,
                "word_item": word_high,
                "word": "ambiguous",
                "event_type": "word_lookup",
                "duration_ms": 1200,
                "client_event_id": f"high-lookup-{idx}",
                "occurred_at": now_past,
            },
            timeout=10.0,
        )
        assert r.status_code in (200, 201), r.text

    # 给 context 写入低风险行为（多次原句回听、长停留 + 历史记得）
    for idx in range(4):
        r = httpx.post(
            f"{live_pb}/api/collections/study_behaviors/records",
            headers={"Authorization": token},
            json={
                "owner": user_id,
                "word_item": word_low,
                "word": "context",
                "event_type": "context_replay",
                "duration_ms": 22000,
                "client_event_id": f"low-replay-{idx}",
                "occurred_at": now_past,
            },
            timeout=10.0,
        )
        assert r.status_code in (200, 201), r.text
    for idx in range(3):
        rev_time = (datetime.now(timezone.utc) - timedelta(hours=3 + idx)).strftime("%Y-%m-%d %H:%M:%S.000Z")
        r = httpx.post(
            f"{live_pb}/api/collections/review_events/records",
            headers={"Authorization": token},
            json={"owner": user_id, "word_item": word_low, "rating": "remembered", "reviewed_at": rev_time},
            timeout=10.0,
        )
        assert r.status_code in (200, 201), r.text

    settings = InferenceSettings(
        pb_url=live_pb,
        pb_admin_email="testadmin@cuelearn.local",
        pb_admin_password="TestAdminPass123!",
        model_pkcls_path=pkcls_path,
        model_meta_path=meta_path,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        # 1. 冷启动新词（无任何行为与历史） -> default + no_prior_history
        s_cold = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token}"},
            json={"word_item_id": word_cold},
        ).json()
        assert s_cold["decision_source"] == "default"
        sub_cold = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token}"},
            json={"round_id": s_cold["round_id"], "selected_index": 0, "client_event_id": "cold-sub"},
        ).json()
        assert sub_cold["feedback_mode"] == "normal_review"
        assert sub_cold["fallback_reason"] == "no_prior_history"

        # 2. 高风险词 ambiguous（首答选对索引 1） -> high_risk_replay + 巩固题
        s_high = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token}"},
            json={"word_item_id": word_high},
        ).json()
        assert s_high["decision_source"] == "model"
        sub_high = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token}"},
            json={"round_id": s_high["round_id"], "selected_index": 1, "client_event_id": "high-sub"},
        ).json()
        assert sub_high["first_answer_wrong"] == 0
        assert sub_high["p_error"] >= 0.5
        assert sub_high["recommended_action"] == "replay_context"
        assert sub_high["feedback_mode"] == "high_risk_replay"
        assert sub_high["next_task"]["stage"] == "consolidation"

        # 3. 低风险词 context（首答选对索引 0） -> low_risk_transfer + 迁移题
        s_low = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token}"},
            json={"word_item_id": word_low},
        ).json()
        assert s_low["decision_source"] == "model"
        sub_low = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token}"},
            json={"round_id": s_low["round_id"], "selected_index": 0, "client_event_id": "low-sub"},
        ).json()
        assert sub_low["first_answer_wrong"] == 0
        assert sub_low["p_error"] < 0.5
        assert sub_low["recommended_action"] == "transfer_challenge"
        assert sub_low["feedback_mode"] == "low_risk_transfer"
        assert sub_low["next_task"]["stage"] == "transfer"

        # 4. 独立 /ai/review/predict 与 /ai/debug/parity-check 一致性核对
        pred_resp = client.post(
            "/ai/review/predict",
            headers={"Authorization": f"Bearer {token}"},
            json={"round_id": s_high["round_id"], "word_item_id": word_high},
        ).json()
        assert pred_resp["p_error"] == sub_high["p_error"]

        parity_resp = client.post(
            "/ai/debug/parity-check",
            json={"features": sub_high["features_used"]},
        ).json()
        assert abs(parity_resp["p_error"] - sub_high["p_error"]) < 1e-6


def test_正式19维校准模型推理与黄金样例一致性(live_pb: str) -> None:
    """加载真实导出的 19 维 review-risk-v2 模型，校验全 19 维在线特征与 10 条黄金样例 <1e-6 一致性。"""
    pkcls_path = REPO_ROOT / "ml" / "review_model.pkcls"
    meta_path = REPO_ROOT / "ml" / "model_meta.json"
    golden_path = REPO_ROOT / "ml" / "golden_predictions.json"
    assert pkcls_path.exists() and meta_path.exists() and golden_path.exists()

    golden = json.loads(golden_path.read_text(encoding="utf-8"))
    settings = InferenceSettings(
        pb_url=live_pb,
        pb_admin_email="testadmin@cuelearn.local",
        pb_admin_password="TestAdminPass123!",
        model_pkcls_path=pkcls_path,
        model_meta_path=meta_path,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        h = client.get("/ai/health").json()
        assert h["model_loaded"] is True
        assert h["model_version"] == "review-risk-v2"

        # 逐条核对 10 条 19 维黄金样例，误差严格 < 1e-6
        for sample in golden["samples"]:
            resp = client.post("/ai/debug/parity-check", json={"features": sample["features"]})
            assert resp.status_code == 200, resp.text
            body = resp.json()
            assert body["class_values"] == golden["class_values"]
            assert abs(body["p_error"] - sample["p_error_orange"]) < 1e-6

        # 验证在线 /ai/review/start 真实输出全部 19 维特征字段（含 v2 派生字段）
        user_id, token = _register_and_login(live_pb, "dave_v2@test.local", "Password123!")
        word_id = _create_word(live_pb, user_id, token, "coherent", "连贯的")
        # 写入语境原句与查词行为
        ctx_r = httpx.post(
            f"{live_pb}/api/collections/word_contexts/records",
            headers={"Authorization": token},
            json={
                "owner": user_id,
                "word_item": word_id,
                "media_key": "demo_video_01",
                "media_title": "cuelearn_demo_context",
                "sentence_index": 5,
                "start_seconds": 24,
                "end_seconds": 29,
                "sentence": "Good notes turn scattered words into a coherent study plan.",
            },
            timeout=10.0,
        )
        assert ctx_r.status_code in (200, 201), ctx_r.text
        past = (datetime.now(timezone.utc) - timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S.000Z")
        httpx.post(
            f"{live_pb}/api/collections/study_behaviors/records",
            headers={"Authorization": token},
            json={
                "owner": user_id,
                "word_item": word_id,
                "word": "coherent",
                "event_type": "word_lookup",
                "duration_ms": 1500,
                "client_event_id": "v2-lookup-1",
                "occurred_at": past,
            },
            timeout=10.0,
        )
        started = client.post(
            "/ai/review/start",
            headers={"Authorization": f"Bearer {token}"},
            json={"word_item_id": word_id},
        ).json()
        assert started["decision_source"] == "model"
        assert started["model_version"] == "review-risk-v2"
        sub = client.post(
            "/ai/review/submit",
            headers={"Authorization": f"Bearer {token}"},
            json={"round_id": started["round_id"], "selected_index": 0, "client_event_id": "v2-sub-1"},
        ).json()
        feats = sub["features_used"]
        assert len(feats) == 19
        assert feats["context_sentence_word_count"] == 10
        assert feats["lookup_to_replay_ratio"] == 1.0
        assert feats["last_first_answer_wrong"] == -1

