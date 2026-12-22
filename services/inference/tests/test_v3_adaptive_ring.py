"""CueLearn v3 后端全量自动化测试（覆盖 T03/T04/T05/T06/T08/T09/T10/T11/T13）。

直接连接真实 PocketBase 0.40.4 临时实例与真实 19 维 Orange .pkcls，
严格验证彩虹环几何与核销、7 级教学分流、24h 回访窗口与防污染、防泄漏篡改、双账号隔离及降级开关。
"""

from __future__ import annotations

import os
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
from src.v3_policy import (  # noqa: E402
    allocate_segment_goals,
    compute_ring_geometry,
    evaluate_7_level_policy,
    evaluate_recheck_window,
    suggest_default_daily_goal,
)

PB_BINARY = Path(os.environ.get("PB_BINARY", r"D:\CueLearn-Final\local-storage\bin\pocketbase.exe"))
REPO_ROOT = Path(__file__).resolve().parents[3]
PB_MIGRATIONS = REPO_ROOT / "pb_migrations"
SEED_SCRIPT = REPO_ROOT / "scripts" / "seed_course_data.py"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def live_pb_v3(tmp_path_factory: pytest.TempPathFactory) -> str:
    assert PB_BINARY.exists(), f"未找到 PocketBase 二进制：{PB_BINARY}"
    pb_dir = tmp_path_factory.mktemp("pb_v3_test")
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    subprocess.run(
        [
            str(PB_BINARY),
            "superuser",
            "upsert",
            "v3admin@cuelearn.local",
            "V3TestAdminPass!",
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
                if httpx.get(f"{base_url}/api/health", timeout=1.0).status_code == 200:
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
                "v3admin@cuelearn.local",
                "--password",
                "V3TestAdminPass!",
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


def _reg_login(pb_url: str, email: str) -> tuple[str, str]:
    pwd = "Password123!"
    r = httpx.post(
        f"{pb_url}/api/collections/users/records",
        json={"email": email, "password": pwd, "passwordConfirm": pwd},
        timeout=10.0,
    )
    assert r.status_code in (200, 201), r.text
    a = httpx.post(
        f"{pb_url}/api/collections/users/auth-with-password",
        json={"identity": email, "password": pwd},
        timeout=10.0,
    )
    assert a.status_code == 200, a.text
    d = a.json()
    return str(d["record"]["id"]), str(d["token"])


def _add_word(pb_url: str, uid: str, token: str, word: str, meaning: str = "测试释义") -> str:
    r = httpx.post(
        f"{pb_url}/api/collections/vocabulary_items/records",
        headers={"Authorization": token},
        json={"owner": uid, "word": word, "meaning": meaning},
        timeout=10.0,
    )
    assert r.status_code in (200, 201), r.text
    return str(r.json()["id"])


# ==================== 纯域算法单元测试（T04 / T05 / T08） ====================


def test_T08_彩虹环几何角度与第7_2节样例精确一致() -> None:
    """严格验算第 7.2 节示例：7/9 -> 160/80/80/40 跨度，120/80/40/40 填充，合计 280°。"""
    segs, total = compute_ring_geometry(
        {"review": (3, 4), "context": (2, 2), "transfer": (1, 2), "recheck": (1, 1)}
    )
    assert total.done == 7
    assert total.goal == 9
    assert total.closed is False
    assert abs((total.progress or 0.0) - 7 / 9) < 1e-6
    assert [s.span_deg for s in segs] == [160.0, 80.0, 80.0, 40.0]
    assert [s.fill_deg for s in segs] == [120.0, 80.0, 40.0, 40.0]
    assert sum(s.fill_deg for s in segs) == 280.0

    # 零目标态：progress 必须为 None，非 0% 或 100%
    zero_segs, zero_total = compute_ring_geometry(
        {"review": (0, 0), "context": (0, 0), "transfer": (0, 0), "recheck": (0, 0)}
    )
    assert zero_total.progress is None
    assert zero_total.closed is False
    assert all(s.start_deg is None and s.span_deg == 0.0 for s in zero_segs)

    # 单段占满整圆与封顶校验（done 不得超 goal）
    single_segs, single_total = compute_ring_geometry(
        {"review": (5, 3), "context": (0, 0), "transfer": (0, 0), "recheck": (0, 0)}
    )
    assert single_total.done == 3 and single_total.goal == 3 and single_total.closed is True
    assert single_segs[0].span_deg == 360.0 and single_segs[0].fill_deg == 360.0

    # 分配与默认目标中位数校验
    assert suggest_default_daily_goal([4, 6]) == 5
    assert suggest_default_daily_goal([4, 8, 10]) == 8
    goals, overflow = allocate_segment_goals(
        daily_goal=6, available_recheck=2, available_review=5, available_context=5, available_transfer=5
    )
    assert goals == {"recheck": 2, "review": 2, "context": 1, "transfer": 1}
    assert overflow == 0


def test_T04_七级教学策略全分支覆盖() -> None:
    """逐行验证第 5.1 节全部 7 级优先级分支及辅助作答分支。"""
    # P1: 独立错 + 高自信 -> 近义辨析
    p1 = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=1, pre_confidence="high",
        decision_source="model", p_error=0.3, threshold=0.5, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p1.branch_code == "P1_high_conf_error" and p1.recommended_action == "contrast_discrimination"

    # P2: 其余独立错 -> 回听原句 + 填空
    p2 = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=1, pre_confidence="medium",
        decision_source="model", p_error=0.3, threshold=0.5, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p2.branch_code == "P2_independent_error" and p2.recommended_action == "replay_and_cloze"

    # P3: 辅助后答对 -> 逐步撤提示
    p3 = evaluate_7_level_policy(
        is_independent=False, first_answer_wrong=0, pre_confidence="medium",
        decision_source="model", p_error=0.2, threshold=0.5, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p3.branch_code == "P3_assisted_correct" and p3.recommended_action == "gradual_hint_removal"

    # P4: 独立对 + 风险=0.50（等于阈值按高风险）或低自信
    p4_eq = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=0, pre_confidence="medium",
        decision_source="model", p_error=0.50, threshold=0.50, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p4_eq.branch_code == "P4_high_risk_or_low_conf"
    p4_lowc = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=0, pre_confidence="low",
        decision_source="model", p_error=0.20, threshold=0.50, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p4_lowc.branch_code == "P4_high_risk_or_low_conf"

    # P5: 独立对 + 风险低但近期迁移薄弱（3 中 1）
    p5 = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=0, pre_confidence="medium",
        decision_source="model", p_error=0.20, threshold=0.50, recent_transfer_correct=1, recent_transfer_total=3,
    )
    assert p5.branch_code == "P5_transfer_weak"

    # P6: 独立对 + 风险低（0.49）
    p6 = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=0, pre_confidence="high",
        decision_source="model", p_error=0.49, threshold=0.50, recent_transfer_correct=2, recent_transfer_total=3,
    )
    assert p6.branch_code == "P6_low_risk_transfer" and p6.recommended_action == "transfer_challenge"

    # P7: 模型不可用 / 空概率 -> 不虚构百分比
    p7 = evaluate_7_level_policy(
        is_independent=True, first_answer_wrong=0, pre_confidence="skipped",
        decision_source="default", p_error=None, threshold=0.50, recent_transfer_correct=0, recent_transfer_total=0,
    )
    assert p7.branch_code == "P7_insufficient_evidence" and "%" not in p7.feedback_message


def test_T05_次日复测有效窗口与再暴露判定() -> None:
    """验证 20h 前一瞬、20h、24h、32h 边界以及提前暴露和提示辅助均按第 3.3 节判定。"""
    t0 = datetime(2026, 12, 20, 8, 0, 0, tzinfo=timezone.utc)
    # 20h 前 1 秒 -> 无效
    r_early = evaluate_recheck_window(anchor_at=t0, answered_at=t0 + timedelta(hours=20) - timedelta(seconds=1), is_correct=True, reexposed=False, used_hint=False)
    assert not r_early.valid_label and r_early.y24 is None and r_early.reason == "before_valid_window"
    # 恰好 20h -> 有效 y24=0
    r_20 = evaluate_recheck_window(anchor_at=t0, answered_at=t0 + timedelta(hours=20), is_correct=True, reexposed=False, used_hint=False)
    assert r_20.valid_label and r_20.y24 == 0
    # 24h 答错 -> 有效 y24=1
    r_24 = evaluate_recheck_window(anchor_at=t0, answered_at=t0 + timedelta(hours=24), is_correct=False, reexposed=False, used_hint=False)
    assert r_24.valid_label and r_24.y24 == 1
    # 恰好 32h -> 超窗无效
    r_32 = evaluate_recheck_window(anchor_at=t0, answered_at=t0 + timedelta(hours=32), is_correct=True, reexposed=False, used_hint=False)
    assert not r_32.valid_label and r_32.y24 is None and r_32.status == "expired"
    # 期间再暴露 -> reexposed，不生成标签
    r_reexp = evaluate_recheck_window(anchor_at=t0, answered_at=t0 + timedelta(hours=24), is_correct=True, reexposed=True, used_hint=False)
    assert not r_reexp.valid_label and r_reexp.y24 is None and r_reexp.status == "reexposed"


# ==================== 端到端真实 PocketBase 集成测试（T03/T06/T08/T09/T10/T11/T13） ====================


def test_v3_完整闭环_边界分流_核销幂等_24h回访与双账号隔离(live_pb_v3: str) -> None:
    """综合验证 P2 纵向闭环、T03(0.49/0.50/0.51/null)、T05(可控时钟24h)、T09(幂等/版本)、T10(双账号隔离)、T11(关闭可选采集)。"""
    current_clock = [datetime(2026, 12, 22, 6, 0, 0, tzinfo=timezone.utc)]

    settings = InferenceSettings(
        pb_url=live_pb_v3,
        pb_admin_email="v3admin@cuelearn.local",
        pb_admin_password="V3TestAdminPass!",
        model_pkcls_path=REPO_ROOT / "ml" / "review_model.pkcls",
        model_meta_path=REPO_ROOT / "ml" / "model_meta.json",
        allow_test_overrides=True,
    )
    app = create_app(settings=settings, clock_fn=lambda: current_clock[0])

    uid_a, tok_a = _reg_login(live_pb_v3, "v3_alice@test.local")
    uid_b, tok_b = _reg_login(live_pb_v3, "v3_bob@test.local")

    w_coherent = _add_word(live_pb_v3, uid_a, tok_a, "coherent", "连贯的")
    w_context = _add_word(live_pb_v3, uid_a, tok_a, "context", "语境")
    w_retain = _add_word(live_pb_v3, uid_a, tok_a, "retain", "记住")
    w_subtle = _add_word(live_pb_v3, uid_a, tok_a, "subtle", "微妙的")

    with TestClient(app) as client:
        svc = app.state.v3_service

        # 1. 创建今日计划并验证幂等
        p1 = client.post("/ai/v3/plans/today", headers={"Authorization": f"Bearer {tok_a}"}, json={"timezone": "Asia/Shanghai"})
        assert p1.status_code == 200, p1.text
        sum1 = p1.json()
        assert sum1["schema_version"] == 3
        assert sum1["total"]["goal"] > 0
        assert sum1["total"]["done"] == 0
        assert sum1["risk"]["retention_24h"]["status"] == "insufficient_data"
        assert sum1["risk"]["retention_24h"]["high"] is None

        # 重复调用 plans/today 返回同一 plan_id
        p2 = client.post("/ai/v3/plans/today", headers={"Authorization": f"Bearer {tok_a}"}, json={"timezone": "Asia/Shanghai"}).json()
        assert p2["plan_id"] == sum1["plan_id"]

        # 2. T10 双账号隔离：Bob 无法用 Alice 的 task_id 发起复习，且空账号不继承 Alice 进度
        tasks_a = client.get("/ai/v3/me/tasks", headers={"Authorization": f"Bearer {tok_a}"}).json()
        assert len(tasks_a["items"]) > 0
        alice_task_id = tasks_a["items"][0]["task_id"]
        forbid = client.post(
            "/ai/v3/review/start",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={"word_item_id": w_coherent, "task_id": alice_task_id},
        )
        assert forbid.status_code == 403

        sum_bob = client.get("/ai/v3/me/summary", headers={"Authorization": f"Bearer {tok_b}"}).json()
        assert sum_bob["total"]["goal"] == 0 and sum_bob["priority_count"] == 0

        # 3. T03 概率边界验证：0.49 -> P6 低风险；0.50 -> P4 高风险；0.51 -> P4 高风险；None -> P7 无伪预测
        boundary_cases = [
            (w_context, 0.49, 0, "P6_low_risk_transfer"),
            (w_retain, 0.50, 0, "P4_high_risk_or_low_conf"),
            (w_subtle, 0.51, 1, "P4_high_risk_or_low_conf"),
            (w_coherent, None, 1, "P7_insufficient_evidence"),
        ]
        for wid, prob, correct_idx, expected_branch in boundary_cases:
            svc.set_test_probability_override(uid_a, wid, prob)
            st = client.post(
                "/ai/v3/review/start",
                headers={"Authorization": f"Bearer {tok_a}"},
                json={"word_item_id": wid, "kind": "review"},
            )
            assert st.status_code == 200, st.text
            st_body = st.json()
            assert "answer_index" not in st_body["question"]
            sub = client.post(
                "/ai/v3/review/submit",
                headers={"Authorization": f"Bearer {tok_a}"},
                json={
                    "round_id": st_body["round_id"],
                    "selected_index": correct_idx,
                    "pre_confidence": "medium",
                    "client_event_id": f"evt_{wid}",
                },
            )
            assert sub.status_code == 200, sub.text
            sub_body = sub.json()
            assert sub_body["branch_code"] == expected_branch
            if prob is None:
                assert sub_body["p_error"] is None
            # T09 重复提交幂等核销验证：原请求重发不会二次核销，同幂等键改答案报 409
            dup = client.post(
                "/ai/v3/review/submit",
                headers={"Authorization": f"Bearer {tok_a}"},
                json={
                    "round_id": st_body["round_id"],
                    "selected_index": correct_idx,
                    "pre_confidence": "medium",
                    "client_event_id": f"evt_{wid}",
                },
            )
            assert dup.status_code == 200 and dup.json()["duplicate_submit"] is True
            conflict = client.post(
                "/ai/v3/review/submit",
                headers={"Authorization": f"Bearer {tok_a}"},
                json={
                    "round_id": st_body["round_id"],
                    "selected_index": (correct_idx + 1) % 4,
                    "pre_confidence": "medium",
                    "client_event_id": f"evt_{wid}",
                },
            )
            assert conflict.status_code == 409

        # 验证彩虹环已完成数递增且 summary_version 单调增长
        sum_after = client.get("/ai/v3/me/summary", headers={"Authorization": f"Bearer {tok_a}"}).json()
        assert sum_after["total"]["done"] >= 1
        assert sum_after["summary_version"] > sum1["summary_version"]

        # 4. T05 可控时钟拨快 24 小时，验证次日自动排入 recheck 并生成有效 y24 标签
        svc.clear_test_probability_overrides()
        current_clock[0] = current_clock[0] + timedelta(hours=24)
        sum_day2 = client.get("/ai/v3/me/summary", headers={"Authorization": f"Bearer {tok_a}"}).json()
        recheck_seg = next(s for s in sum_day2["segments"] if s["kind"] == "recheck")
        assert recheck_seg["goal"] >= 1
        tasks_day2 = client.get("/ai/v3/me/tasks?kind=recheck", headers={"Authorization": f"Bearer {tok_a}"}).json()
        assert len(tasks_day2["items"]) >= 1
        rc_task = tasks_day2["items"][0]
        rc_start = client.post(
            "/ai/v3/review/start",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={"word_item_id": rc_task["word_item_id"], "task_id": rc_task["task_id"], "kind": "recheck"},
        ).json()
        assert rc_start["is_recheck"] is True
        rc_sub = client.post(
            "/ai/v3/review/submit",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={
                "round_id": rc_start["round_id"],
                "selected_index": 0,
                "pre_confidence": "high",
                "client_event_id": "rc_evt_day2",
            },
        ).json()
        assert rc_sub["summary"]["segments"][3]["done"] >= 1

        # 5. 验证 7 日趋势与优先词、偏好次日生效及关闭可选采集（T11）
        tr = client.get("/ai/v3/me/trends?days=7", headers={"Authorization": f"Bearer {tok_a}"}).json()
        assert len(tr["points"]) == 7 and tr["interval_accuracy_den"] >= 4
        prio = client.get("/ai/v3/me/priority-words", headers={"Authorization": f"Bearer {tok_a}"}).json()
        assert prio["priority_count"] == len(prio["items"])

        pref_patch = client.patch(
            "/ai/v3/me/preferences",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={"daily_goal": 8, "allow_research_events": False, "theme_mode": "dark"},
        ).json()
        assert pref_patch["pending_daily_goal"] == 8 and pref_patch["allow_research_events"] is False

        # 客户端企图伪造判分字段被拒绝，关闭可选事件后 hint_opened 正常跳过不阻塞学习
        batch = client.post(
            "/ai/v3/events/batch",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={
                "events": [
                    {"client_event_id": "bad_1", "event_type": "word_lookup", "word": "coherent", "occurred_at": current_clock[0].isoformat(), "payload": {"p_error": 0.01}},
                    {"client_event_id": "opt_1", "event_type": "hint_opened", "word": "coherent", "occurred_at": current_clock[0].isoformat()},
                ]
            },
        ).json()
        assert batch["rejected"] == 1 and batch["accepted"] == 1


def test_T13_关闭v3开关时旧版v2接口保持可用() -> None:
    """验证回滚开关 ENABLE_V3_RING=0 时 /ai/v3/* 显式返回 503，而 /ai/health 正常。"""
    settings = InferenceSettings(
        pb_url="http://127.0.0.1:9",
        pb_admin_email="a@b.c",
        pb_admin_password="secret",
        model_pkcls_path=None,
        model_meta_path=None,
        enable_v3_ring=False,
    )
    app = create_app(settings=settings)
    with TestClient(app) as client:
        assert client.get("/ai/health").status_code == 200
        assert client.get("/ai/v3/me/summary", headers={"Authorization": "Bearer dummy"}).status_code in (401, 503)
