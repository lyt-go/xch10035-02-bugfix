"""首测评估回执闭环测试。

覆盖任务描述的完整故事线：
古树登记确认建档 -> 生成待排期 GROW-AUTO 首测记录 -> 巡护员发起评估（等待实测）
-> 浏览器中断后重试幂等 -> 同岗补测交回同树 17cm（迟到入库）-> 受理 -> 确认生效
-> 古树登记入口判定办结；以及占位值/邻树借用/并发后到篡改/交班延续等边界。
"""
from __future__ import annotations

import os
import sys
import tempfile

import pytest


@pytest.fixture(autouse=True)
def fresh_client():
    """每个测试使用独立临时数据库并重新导入 app，保证隔离。"""
    fd, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    old_db = os.environ.get("WORKBENCH_DB")
    os.environ["WORKBENCH_DB"] = path

    for mod in list(sys.modules):
        if mod.startswith("app"):
            del sys.modules[mod]

    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    yield client

    if old_db is not None:
        os.environ["WORKBENCH_DB"] = old_db
    else:
        os.environ.pop("WORKBENCH_DB", None)
    try:
        os.unlink(path)
    except OSError:
        pass


def _file_tree_0005(client):
    """TREE-0005 种子为待登记，确认建档后返回自动首测记录。"""
    resp = client.post("/api/tree_register/5/actions", json={"action": "确认建档"})
    assert resp.status_code == 200
    assert resp.json()["ok"] is True

    rows = client.get("/api/growth_monitor?size=200").json()["items"]
    auto = next(r for r in rows if r.get("监测编号") == "GROW-AUTO-5")
    return auto


def _initiate(client, auto_id, action="提交评估"):
    return client.post(f"/api/growth_monitor/{auto_id}/actions", json={"action": action})


class TestFirstAssessmentLifecycle:
    def test_filing_generates_pending_schedule_first_record(self, fresh_client):
        auto = _file_tree_0005(fresh_client)
        assert auto["古树编号"] == "TREE-0005"
        assert auto["监测日期"] == "待排期"
        assert auto["新梢长度"] == "待首次监测"
        assert auto["status"] == "已监测"
        assert auto["is_first_measure"] is True
        assert auto["first_assess"] is None

    def test_submit_assessment_does_not_fake_evaluated(self, fresh_client):
        """核心缺陷回归：待排期自动记录点提交评估，不能立刻变成已评估。"""
        auto = _file_tree_0005(fresh_client)
        resp = _initiate(fresh_client, auto["id"])
        assert resp.status_code == 200
        data = resp.json()
        assert data["ok"] is True
        entry = data["entry"]
        assert entry["status"] == "等待实测"
        assert entry["status"] != "已评估"
        receipt = entry["first_assess"]
        assert receipt is not None
        assert receipt["state"] == "等待实测"
        assert receipt["receipt_no"].startswith("FA")
        assert "回执" in data["message"]

        # 列表入口与详情入口读到同一份回执
        listed = fresh_client.get(f"/api/growth_monitor/{auto['id']}").json()
        assert listed["status"] == "等待实测"
        assert listed["first_assess"]["receipt_no"] == receipt["receipt_no"]

        apps = fresh_client.get("/api/first-assess/applications").json()
        assert apps["total"] == 1
        assert apps["items"][0]["state"] == "等待实测"
        assert apps["items"][0]["evidence"] is None

    def test_interrupted_retry_is_idempotent(self, fresh_client):
        """评估回应在浏览器中断后重试：同一回执、只有一份申请、不重复确认。"""
        auto = _file_tree_0005(fresh_client)
        r1 = _initiate(fresh_client, auto["id"]).json()
        r2 = _initiate(fresh_client, auto["id"]).json()
        r3 = fresh_client.post("/api/first-assess/initiate", json={"growth_id": auto["id"]}).json()

        no1 = r1["entry"]["first_assess"]["receipt_no"]
        assert r2["entry"]["first_assess"]["receipt_no"] == no1
        assert r3["application"]["receipt_no"] == no1

        apps = fresh_client.get("/api/first-assess/applications").json()
        assert apps["total"] == 1
        app = apps["items"][0]
        assert app["state"] == "等待实测"
        # 多次重试只留下流转痕迹，没有第二份申请
        assert sum(1 for m in app["messages"] if m["type"] == "init") == 1
        assert sum(1 for m in app["messages"] if m["type"] == "init_replay") >= 2

    def test_confirm_without_evidence_rejected(self, fresh_client):
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        resp = fresh_client.post(f"/api/first-assess/applications/{no}/confirm", json={})
        data = resp.json()
        assert data["ok"] is False
        assert "实测" in data["message"]
        assert data["application"]["state"] == "等待实测"

        # 再次点列表上的提交评估也不会把状态跳到已评估
        again = _initiate(fresh_client, auto["id"]).json()
        assert again["entry"]["status"] == "等待实测"

    def test_placeholder_value_cannot_be_evidence(self, fresh_client):
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"value": "待首次监测", "measurer": "补测员"},
        )
        data = resp.json()
        assert data["ok"] is False
        assert data["application"]["state"] == "等待实测"
        assert data["application"]["evidence"] is None

    def test_neighbor_tree_record_cannot_be_borrowed(self, fresh_client):
        """TREE-0005 的回执不得借用 TREE-0001 的 18.5cm 新梢或 186.5 胸径。"""
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        # 邻树生长监测 GROW-0001 id=1（TREE-0001，新梢 18.5cm）
        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"source_module": "growth_monitor", "entry_id": 1},
        )
        assert resp.json()["ok"] is False
        assert "邻树" in resp.json()["message"] or "不一致" in resp.json()["message"]

        # 邻树树干测量 TRUN-0001 id=1（TREE-0001，胸径 186.5）
        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"source_module": "trunk_measure", "entry_id": 1},
        )
        assert resp.json()["ok"] is False

        # 自动锚点自身的占位值也不能当证据
        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"source_module": "growth_monitor", "entry_id": auto["id"]},
        )
        assert resp.json()["ok"] is False

        assert fresh_client.get(f"/api/first-assess/applications/{no}").json()["evidence"] is None

    def test_same_tree_17cm_late_receipt_closes_loop(self, fresh_client):
        """主线场景：同树 17cm 在浏览器失联后才入库，回执闭环到办结。"""
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        # 浏览器失联之后，同岗补测人员交回 TREE-0005 当天 17cm 数据
        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={
                "source_module": "growth_monitor",
                "value": "17厘米",
                "measurer": "周补测",
                "measure_date": "2026-12-07",
                "remark": "浏览器中断后补送",
            },
        )
        data = resp.json()
        assert data["ok"] is True, data["message"]
        app = data["application"]
        assert app["state"] == "已受理"
        ev = app["evidence"]
        assert ev["tree_code"] == "TREE-0005"
        assert ev["field"] == "新梢长度"
        assert ev["numeric_value"] == 17.0
        assert ev["raw_value"] == "17厘米"
        assert ev["measurer"] == "周补测"
        new_obs_id = ev["entry_id"]
        assert new_obs_id != auto["id"]

        # 真实观测确实登记进了生长监测模块
        obs = fresh_client.get(f"/api/growth_monitor/{new_obs_id}").json()
        assert obs["古树编号"] == "TREE-0005"
        assert obs["新梢长度"] == "17厘米"
        assert obs["监测人"] == "周补测"

        # 列表镜像状态变为已受理，且详情读得到实测依据
        listed_auto = fresh_client.get(f"/api/growth_monitor/{auto['id']}").json()
        assert listed_auto["status"] == "已受理"
        detail = fresh_client.get(f"/api/first-assess/applications/{no}").json()
        assert detail["evidence"]["record_no"] == obs["监测编号"]

        # 原办理人重新打开后点提交评估（等价于确认结论）-> 已评估/已生效
        confirm = _initiate(fresh_client, auto["id"]).json()
        assert confirm["entry"]["status"] == "已评估"
        app = confirm["entry"]["first_assess"]
        assert app["state"] == "已生效"
        assert app["concluded"] is True

        full = fresh_client.get(f"/api/first-assess/applications/{no}").json()
        assert full["state"] == "已生效"
        assert full["conclusion"]["evidence"]["entry_id"] == new_obs_id
        assert "17" in full["conclusion"]["summary"]

        # 古树登记入口据此判定本次核查已办结
        tree_rows = fresh_client.get("/api/tree_register?size=200").json()["items"]
        tree5 = next(r for r in tree_rows if r["古树编号"] == "TREE-0005")
        assert tree5["first_check"]["verdict"] == "已办结"
        assert tree5["first_check"]["state"] == "已生效"

        view = fresh_client.get("/api/first-assess/tree/TREE-0005").json()
        assert view["verdict"] == "已办结"
        assert view["can_continue"] is False
        assert view["latest"]["conclusion"] is not None

    def test_late_second_measurement_cannot_tamper_locked_conclusion(self, fresh_client):
        """评估与补测并发：生效结论只关联一份观测，后到 23cm 不得替换 17cm。"""
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]
        e1 = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"value": "17cm", "measurer": "周补测", "measure_date": "2026-12-07"},
        ).json()["application"]["evidence"]["entry_id"]
        fresh_client.post(f"/api/first-assess/applications/{no}/confirm", json={"actor": "张巡护"})

        # 后到的一笔 23cm（迟到回执）
        late = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"value": "23cm", "measurer": "吴补测", "measure_date": "2026-12-08"},
        ).json()
        assert late["ok"] is True
        app = late["application"]
        assert app["state"] == "已生效"
        assert app["evidence"]["entry_id"] == e1
        assert app["evidence"]["raw_value"] == "17cm"
        assert app["conclusion"]["evidence"]["entry_id"] == e1
        assert any(r["entry_id"] != e1 for r in app["late_receipts"])
        assert any("不" in m["text"] and "替换" in m["text"] for m in app["messages"])

        # 再确认一次是幂等回放，结论时间与绑定不变
        before = fresh_client.get(f"/api/first-assess/applications/{no}").json()
        replay = fresh_client.post(f"/api/first-assess/applications/{no}/confirm", json={}).json()
        assert replay["ok"] is True
        after = fresh_client.get(f"/api/first-assess/applications/{no}").json()
        assert after["conclusion"]["confirmed_at"] == before["conclusion"]["confirmed_at"]
        assert after["conclusion"]["evidence"]["entry_id"] == e1
        assert after["evidence"]["entry_id"] == e1

        # 锚点记录仍是已评估且没有被改成 23cm
        anchor = fresh_client.get(f"/api/growth_monitor/{auto['id']}").json()
        assert anchor["status"] == "已评估"
        assert anchor["新梢长度"] == "待首次监测"  # 锚点占位不被覆盖，证据链在回执上

    def test_handover_continues_same_application(self, fresh_client):
        """交班人从古树登记接续：等待实测/已受理均可凭原回执直接延续。"""
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        # 等待实测阶段交班
        ho = fresh_client.post(
            f"/api/first-assess/applications/{no}/handover",
            json={"to_name": "李接班", "note": "我下班了，数据你跟"},
        ).json()
        assert ho["ok"] is True
        assert ho["application"]["handover"]["to"] == "李接班"
        assert ho["application"]["state"] == "等待实测"

        view = fresh_client.get("/api/first-assess/tree/TREE-0005").json()
        assert view["verdict"] == "待接班继续"
        assert view["can_continue"] is True
        tree5 = next(
            r for r in fresh_client.get("/api/tree_register?size=200").json()["items"]
            if r["古树编号"] == "TREE-0005"
        )
        assert tree5["first_check"]["verdict"] == "待接班继续"

        # 接班人交数并确认，沿用同一回执
        ev = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"value": "17", "measurer": "李接班", "measure_date": "2026-12-07"},
        ).json()
        assert ev["application"]["receipt_no"] == no
        conf = fresh_client.post(
            f"/api/first-assess/applications/{no}/confirm", json={"actor": "李接班"}
        ).json()
        assert conf["ok"] is True and conf["application"]["state"] == "已生效"
        # 全程只有一份申请
        assert fresh_client.get("/api/first-assess/applications").json()["total"] == 1

    def test_generic_measurement_create_auto_binds_open_receipt(self, fresh_client):
        """补录人走普通登记入口写入 17cm，也能自动挂上原回执，避免第二次评估。"""
        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]

        created = fresh_client.post("/api/growth_monitor", json={"values": {
            "监测编号": "GROW-MANUAL-17",
            "古树编号": "TREE-0005",
            "新梢长度": "17cm",
            "监测人": "补录员",
            "监测日期": "2026-12-07",
        }}).json()
        assert created["ok"] is True
        obs_id = created["entry"]["id"]

        app = fresh_client.get(f"/api/first-assess/applications/{no}").json()
        assert app["state"] == "已受理"
        assert app["evidence"]["entry_id"] == obs_id
        assert app["evidence"]["numeric_value"] == 17.0

        # 补录人在列表上能看到原评估还可由谁完成
        rows = fresh_client.get("/api/growth_monitor?size=200").json()["items"]
        anchor = next(r for r in rows if r["id"] == auto["id"])
        assert "接班巡护员" in anchor["first_assess"]["completable_by"] or "确认" in anchor["first_assess"]["completable_by"]

    def test_attach_existing_registered_trunk_measurement(self, fresh_client):
        """首测胸径证据：引用本树已登记的树干测量记录（数值合法）。"""
        # 为 TREE-0005 登记一条 17cm 胸径的树干测量（新树现场实测）
        tr = fresh_client.post("/api/trunk_measure", json={"values": {
            "测量编号": "TRUN-T0005-17",
            "古树编号": "TREE-0005",
            "胸径CM": "17.0",
            "测量人": "马测量",
        }}).json()
        assert tr["ok"] is True
        tr_id = tr["entry"]["id"]

        auto = _file_tree_0005(fresh_client)
        no = _initiate(fresh_client, auto["id"]).json()["entry"]["first_assess"]["receipt_no"]
        resp = fresh_client.post(
            f"/api/first-assess/applications/{no}/evidence",
            json={"source_module": "trunk_measure", "entry_id": tr_id},
        ).json()
        assert resp["ok"] is True, resp["message"]
        ev = resp["application"]["evidence"]
        assert ev["field"] == "胸径CM"
        assert ev["numeric_value"] == 17.0
        assert ev["source_module"] == "trunk_measure"

        conf = fresh_client.post(f"/api/first-assess/applications/{no}/confirm", json={}).json()
        assert conf["application"]["state"] == "已生效"
        assert conf["application"]["conclusion"]["evidence"]["field"] == "胸径CM"

    def test_initiate_before_filing_rejected(self, fresh_client):
        """没有自动首测记录（树还没确认建档）时不能发起评估。"""
        # TREE-0005 仍是待登记；直接对不存在的自动记录发起
        resp = fresh_client.post("/api/first-assess/initiate", json={"tree_code": "TREE-0005"})
        data = resp.json()
        assert data["ok"] is False
        assert "确认建档" in data["message"]

    def test_unknown_receipt_404(self, fresh_client):
        assert fresh_client.get("/api/first-assess/applications/FA-NOPE").status_code == 404
        assert fresh_client.post(
            "/api/first-assess/applications/FA-NOPE/confirm", json={}
        ).status_code == 404

    def test_normal_growth_action_keeps_legacy_behavior(self, fresh_client):
        """非首测的普通监测记录上，提交评估仍走原有直接流转。"""
        resp = _initiate(fresh_client, 1)  # GROW-0001 TREE-0001 真实记录
        data = resp.json()
        assert data["ok"] is True
        assert data["entry"]["status"] == "已评估"
        assert data["entry"].get("first_assess") is None
