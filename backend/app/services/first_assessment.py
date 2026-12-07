"""首测评估回执领域服务。

古树登记「确认建档」后，跨模块编排会为该树生成一条 ``GROW-AUTO-{档案id}``
自动首测记录（新梢长度/叶色/病虫害为「待首次监测」，监测日期为「待排期」）。
巡护员凭这条自动记录发起首测评估后，系统生成一份**首测评估回执**，把两个入口
（生长监测列表、古树登记接续视图）连到同一份申请上：

    发起评估 ──> 等待实测 ──(同岗补测交回同树真实观测)──> 已受理
                      │                                      │
                      └──────── 缺实测时禁止确认 ──> 确认结论 ──> 已生效（办结）

不可破坏的业务约束：

1. 首测所用胸径/新梢数值必须来自**同树、已登记**的现场测量
   （``growth_monitor.新梢长度`` 或 ``trunk_measure.胸径CM``）；
   「待首次监测」「待排期」等占位文本不是数字；邻树记录一律不得借用。
2. 一份首测申请只有一份生效结论，结论只绑定**一份**真实观测；结论生效后
   迟到的测量只留档为「后到回执」，不得替换结论所用测量。
3. 发起与确认均幂等：浏览器中断后原办理人重试，拿回的是同一份回执、
   同一个状态，不会产生第二次申请或第二次确认。
4. 交班人从古树登记进入时，凭回执判定「已办结」或「接班人凭原回执直接延续」，
   不需要也不允许另起第二次评估。
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import Any

from app.store import store

logger = logging.getLogger(__name__)

# ---- 回执状态（同时镜像到生长监测自动记录的 status，保证列表入口口径一致）----
WAITING = "等待实测"
ACCEPTED = "已受理"
EFFECTIVE = "已生效"
OPEN_STATES = (WAITING, ACCEPTED)

VERDICT_CLOSED = "已办结"
VERDICT_CONTINUE = "待接班继续"
VERDICT_NONE = "无首测申请"

# 证据来源模块 -> (取值字段, 默认单位)
EVIDENCE_FIELDS: dict[str, tuple[str, str]] = {
    "growth_monitor": ("新梢长度", "cm"),
    "trunk_measure": ("胸径CM", "cm"),
}

_PLACEHOLDER_PHRASES = (
    "待首次监测",
    "待排期",
    "待确认",
    "待测量",
    "待填报",
    "待定",
    "暂无数据",
    "暂无",
    "未填报",
)
_EMPTY_VALUES = {"", "—", "--", "-", "/", "无"}
_NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d+)?")
_RECEIPT_SEQ_RE = re.compile(r"FA\d{8}-(\d+)$")

MODULE_LABELS = {
    "growth_monitor": "生长监测",
    "trunk_measure": "树干测量",
}


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today_iso() -> str:
    return datetime.now().date().isoformat()


def parse_measurement_number(raw: Any) -> float | None:
    """从「17cm」「186.5」「17 厘米」等写法中解析出正数；占位文本返回 None。"""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        value = float(raw)
        return value if value > 0 else None
    text = str(raw).strip()
    if not text or text in _EMPTY_VALUES:
        return None
    if any(phrase in text for phrase in _PLACEHOLDER_PHRASES):
        return None
    match = _NUMBER_RE.search(text.replace(",", ""))
    if not match:
        return None
    try:
        value = float(match.group(0))
    except ValueError:
        return None
    return value if value > 0 else None


def is_first_measure_record(row: dict[str, Any] | None) -> bool:
    """判断一条生长监测记录是否为建档自动生成的首测任务（而非真实观测）。"""
    if not isinstance(row, dict):
        return False
    code = str(row.get("监测编号") or "")
    if code.startswith("GROW-AUTO-"):
        return True
    return (
        row.get("监测人") == "系统自动"
        and (
            "待首次监测" in str(row.get("新梢长度") or "")
            or str(row.get("监测日期") or "") == "待排期"
        )
    )


def unit_from_raw(raw: str, default: str) -> str:
    text = str(raw or "")
    if "厘米" in text or "cm" in text.lower():
        return "cm"
    if "米" in text or "m" in text.lower():
        return "m"
    return default


class FirstAssessmentService:
    """首测评估回执的查询与命令。"""

    # ============================ 查询 ============================

    def list_applications(
        self,
        *,
        tree_code: str | None = None,
        state: str | None = None,
    ) -> list[dict[str, Any]]:
        docs = store.list_first_assess()
        if tree_code:
            docs = [d for d in docs if d.get("tree_code") == tree_code]
        if state:
            docs = [d for d in docs if d.get("state") == state]
        return sorted(docs, key=lambda d: (d.get("created_at", ""), d.get("receipt_no", "")))

    def get_application(self, receipt_no: str) -> dict[str, Any] | None:
        return store.get_first_assess(receipt_no)

    def application_for_anchor(self, anchor_id: int) -> dict[str, Any] | None:
        return next(
            (d for d in store.list_first_assess() if d.get("anchor_id") == anchor_id),
            None,
        )

    def find_anchor(
        self,
        *,
        tree_code: str | None = None,
        growth_id: int | None = None,
    ) -> dict[str, Any] | None:
        rows = store.rows("growth_monitor")
        if growth_id is not None:
            row = store.find("growth_monitor", growth_id)
            return row if is_first_measure_record(row) else None
        if tree_code:
            candidates = [
                r for r in rows
                if r.get("古树编号") == tree_code and is_first_measure_record(r)
            ]
            return max(candidates, key=lambda r: int(r.get("id", 0)), default=None)
        return None

    def verdict_for(self, app: dict[str, Any] | None) -> str:
        if app is None:
            return VERDICT_NONE
        return VERDICT_CLOSED if app.get("state") == EFFECTIVE else VERDICT_CONTINUE

    def completable_by(self, app: dict[str, Any]) -> str:
        state = app.get("state")
        if state == WAITING:
            return "同岗补测人员可代交本树当天实测；实测受理后由原发起巡护员或接班巡护员确认结论"
        if state == ACCEPTED:
            return "实测已受理，原发起巡护员或接班巡护员可直接确认首测结论"
        return "首测结论已生效并锁定唯一实测依据，无需任何人再次确认"

    def projection(self, app: dict[str, Any] | None) -> dict[str, Any] | None:
        if app is None:
            return None
        evidence = app.get("evidence") or None
        return {
            "receipt_no": app.get("receipt_no"),
            "state": app.get("state"),
            "verdict": self.verdict_for(app),
            "tree_code": app.get("tree_code"),
            "anchor_id": app.get("anchor_id"),
            "anchor_no": app.get("anchor_no"),
            "requester": app.get("requester"),
            "evidence": self.evidence_summary(evidence) if evidence else None,
            "concluded": app.get("state") == EFFECTIVE,
            "completable_by": self.completable_by(app),
            "updated_at": app.get("updated_at"),
        }

    @staticmethod
    def evidence_summary(ev: dict[str, Any]) -> dict[str, Any]:
        return {
            "source_module": ev.get("source_module"),
            "source_label": MODULE_LABELS.get(ev.get("source_module", ""), ev.get("source_module")),
            "entry_id": ev.get("entry_id"),
            "record_no": ev.get("record_no"),
            "field": ev.get("field"),
            "numeric_value": ev.get("numeric_value"),
            "unit": ev.get("unit"),
            "raw_value": ev.get("raw_value"),
            "measurer": ev.get("measurer"),
            "measure_date": ev.get("measure_date"),
            "received_at": ev.get("received_at"),
        }

    def enrich_growth_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        apps_by_anchor = {
            d.get("anchor_id"): d for d in store.list_first_assess()
        }
        enriched = []
        for row in rows:
            out = dict(row)
            app = apps_by_anchor.get(row.get("id"))
            out["first_assess"] = self.projection(app)
            out["is_first_measure"] = is_first_measure_record(row)
            enriched.append(out)
        return enriched

    def enrich_growth_row(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if row is None:
            return None
        out = dict(row)
        out["first_assess"] = self.projection(self.application_for_anchor(row.get("id")))
        out["is_first_measure"] = is_first_measure_record(row)
        return out

    def enrich_tree_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        latest_by_tree: dict[str, dict[str, Any]] = {}
        for app in self.list_applications():
            code = app.get("tree_code")
            current = latest_by_tree.get(code)
            if current is None or app.get("created_at", "") >= current.get("created_at", ""):
                latest_by_tree[code] = app
        enriched = []
        for row in rows:
            out = dict(row)
            app = latest_by_tree.get(row.get("古树编号"))
            out["first_check"] = {
                "verdict": self.verdict_for(app),
                "receipt_no": app.get("receipt_no") if app else None,
                "state": app.get("state") if app else None,
                "latest_receipt_no": app.get("receipt_no") if app else None,
                "evidence": self.evidence_summary(app["evidence"]) if app and app.get("evidence") else None,
                "updated_at": app.get("updated_at") if app else None,
                "completable_by": self.completable_by(app) if app else None,
            }
            enriched.append(out)
        return enriched

    def tree_handover(self, tree_code: str) -> dict[str, Any]:
        tree = next(
            (r for r in store.rows("tree_register") if r.get("古树编号") == tree_code),
            None,
        )
        apps = self.list_applications(tree_code=tree_code)
        latest = apps[-1] if apps else None
        return {
            "tree_code": tree_code,
            "tree": tree,
            "applications": apps,
            "latest": latest,
            "verdict": self.verdict_for(latest),
            "can_continue": latest is not None and latest.get("state") in OPEN_STATES,
        }

    # ============================ 命令：发起 ============================

    def initiate(
        self,
        *,
        tree_code: str | None = None,
        growth_id: int | None = None,
        requester: str | None = None,
        requester_role: str = "巡护员",
        idempotency_key: str | None = None,
    ) -> tuple[dict[str, Any] | None, bool, str]:
        anchor = self.find_anchor(tree_code=tree_code, growth_id=growth_id)
        if anchor is None:
            return None, False, (
                "未找到该树的首测自动记录：古树登记「确认建档」后才会生成 "
                "GROW-AUTO 首测记录，请先完成建档确认"
            )

        with store.first_assess_tx() as docs:
            app = next((d for d in docs if d.get("anchor_id") == anchor["id"]), None)
            if app is not None:
                # 幂等重试：浏览器中断后再次提交，原回执不变，只补一条流转痕迹。
                self._add_message(
                    app,
                    "init_replay",
                    f"评估提交重试：原回执 {app['receipt_no']} 仍为「{app['state']}」，"
                    "未重复创建申请、未重复确认",
                )
                app["updated_at"] = now_iso()
                message = self._replay_message(app)
                return app, True, message

            receipt_no = self._new_receipt_no(docs)
            app = {
                "receipt_no": receipt_no,
                "kind": "first_measurement_assessment",
                "tree_code": anchor["古树编号"],
                "anchor_module": "growth_monitor",
                "anchor_id": int(anchor["id"]),
                "anchor_no": anchor.get("监测编号"),
                "state": WAITING,
                "requester": requester or str(anchor.get("监测人") or "巡护员"),
                "requester_role": requester_role,
                "idempotency_key": idempotency_key,
                "created_at": now_iso(),
                "updated_at": now_iso(),
                "evidence": None,
                "evidence_history": [],
                "additional_evidence": [],
                "late_receipts": [],
                "conclusion": None,
                "handover": None,
                "messages": [],
            }
            self._add_message(
                app,
                "init",
                f"巡护员凭待排期自动首测记录 {app['anchor_no']} 发起首测评估，"
                f"回执 {receipt_no} 生成：状态「{WAITING}」，等待同岗补测人员交回同树当天实测",
            )
            docs.append(app)

        self._mirror_anchor_status(int(anchor["id"]), WAITING)
        return app, True, (
            f"首测评估申请已生成回执 {receipt_no}：当前为「{WAITING}」，"
            "尚无同树实测依据，不能出具已评估结论；请同岗补测人员交回该树当天数据"
        )

    def handle_submit_action(self, growth_id: int) -> tuple[dict[str, Any] | None, str]:
        """生长监测「提交评估」动作在首测自动记录上的状态化入口。

        第一次点击=发起申请（等待实测）；实测已受理后再点=确认结论生效；
        已生效后再点=幂等回放。任何情况下都不会在缺少实测时把记录改成「已评估」。
        """
        anchor = store.find("growth_monitor", growth_id)
        if anchor is None:
            return None, f"监测记录 {growth_id} 不存在或已归档"
        if not is_first_measure_record(anchor):
            return None, "__NOT_FIRST_RECORD__"

        app, ok, message = self.initiate(growth_id=growth_id)
        if app is None or not ok:
            return self.enrich_growth_row(anchor), message

        if app["state"] == ACCEPTED:
            app, ok, message = self.confirm(app["receipt_no"], actor=app.get("requester"))
        elif app["state"] == EFFECTIVE:
            ev = app.get("evidence") or {}
            message = (
                f"首测评估回执 {app['receipt_no']} 已生效，结论唯一关联实测 "
                f"{ev.get('record_no')}（{ev.get('raw_value')}）；重试不会再次确认"
            )

        fresh = store.find("growth_monitor", growth_id)
        return self.enrich_growth_row(fresh), message

    # ============================ 命令：实测回执 ============================

    def submit_evidence(
        self,
        receipt_no: str,
        payload: dict[str, Any],
    ) -> tuple[dict[str, Any] | None, bool, str]:
        app = store.get_first_assess(receipt_no)
        if app is None:
            return None, False, f"首测评估回执 {receipt_no} 不存在"

        source_module = payload.get("source_module") or "growth_monitor"
        if source_module not in EVIDENCE_FIELDS:
            return app, False, "实测来源只能是生长监测（新梢长度）或树干测量（胸径CM）"
        field = payload.get("field")
        if field is not None and field not in EVIDENCE_FIELDS[source_module]:
            return app, False, f"测量字段 {field} 不适用于来源 {source_module}"
        field = field or EVIDENCE_FIELDS[source_module][0]

        entry: dict[str, Any]
        if payload.get("entry_id") is not None:
            entry = store.find(source_module, int(payload["entry_id"]))
            if entry is None:
                return app, False, f"已登记测量记录 {source_module}#{payload['entry_id']} 不存在"
        else:
            # 补测交回：先把真实观测登记进对应模块（独立事务，避免与回执事务嵌套锁）。
            raw_value = payload.get("raw_value")
            if raw_value is None:
                raw_value = payload.get("value")
            numeric = parse_measurement_number(raw_value)
            if numeric is None:
                return app, False, (
                    f"实测{field}必须是同树现场测量的正数数值，"
                    "「待首次监测/待排期」等占位内容不能当作数字"
                )
            measurer = str(payload.get("measurer") or payload.get("submitter") or "同岗补测员")
            measure_date = str(payload.get("measure_date") or today_iso())
            raw_text = str(raw_value).strip()
            if parse_measurement_number(raw_text) is not None and not re.search(r"[A-Za-z一-鿿]", raw_text):
                raw_text = f"{numeric:g}{EVIDENCE_FIELDS[source_module][1]}"
            entry = self._create_measurement(
                source_module=source_module,
                tree_code=app["tree_code"],
                field=field,
                raw_value=raw_text,
                measurer=measurer,
                measure_date=measure_date,
                remark=payload.get("remark"),
                seq_hint=int(app["anchor_id"]),
            )
            if entry is None:
                return app, False, "实测记录登记失败：缺少必填字段"

        return self.attach_registered_evidence(
            receipt_no,
            source_module=source_module,
            entry=entry,
            field=field,
            measurer_override=payload.get("measurer") or payload.get("submitter"),
            measure_date_override=payload.get("measure_date"),
            channel="同岗补测交回",
        )

    def attach_registered_evidence(
        self,
        receipt_no: str,
        *,
        source_module: str,
        entry: dict[str, Any],
        field: str | None = None,
        measurer_override: str | None = None,
        measure_date_override: str | None = None,
        channel: str = "已登记现场测量",
    ) -> tuple[dict[str, Any] | None, bool, str]:
        app = store.get_first_assess(receipt_no)
        if app is None:
            return None, False, f"首测评估回执 {receipt_no} 不存在"
        if source_module not in EVIDENCE_FIELDS:
            return app, False, "实测来源模块不受支持"
        default_field, default_unit = EVIDENCE_FIELDS[source_module]
        field = field or default_field

        # ---- 证据合法性：同树、非占位、数值可解析、不得借用自动锚点 ----
        tree_code = entry.get("古树编号") or entry.get("母树编号")
        if tree_code != app.get("tree_code"):
            return app, False, (
                f"记录 {entry.get('id')} 属于古树 {tree_code}，与回执 {receipt_no} "
                f"的 {app.get('tree_code')} 不一致：邻树记录不能借用"
            )
        if source_module == "growth_monitor" and int(entry.get("id", -1)) == int(app.get("anchor_id", -2)):
            return app, False, "首测自动记录本身只有「待首次监测」占位值，不能作为实测依据"
        raw_value = entry.get(field)
        numeric = parse_measurement_number(raw_value)
        if numeric is None:
            return app, False, (
                f"记录 {entry.get('id')} 的{field}={raw_value!r} 不是有效现场测量数值；"
                "待首次监测等占位文本不能当作数字"
            )

        code_field = "监测编号" if source_module == "growth_monitor" else "测量编号"
        ev = {
            "source_module": source_module,
            "entry_id": int(entry["id"]),
            "record_no": entry.get(code_field) or f"{source_module}#{entry['id']}",
            "field": field,
            "numeric_value": numeric,
            "unit": unit_from_raw(raw_value, default_unit),
            "raw_value": str(raw_value),
            "tree_code": app["tree_code"],
            "measurer": measurer_override or entry.get("监测人") or entry.get("测量人") or "",
            "measure_date": measure_date_override or entry.get("监测日期") or entry.get("测量日期") or "",
            "received_at": now_iso(),
            "channel": channel,
        }

        with store.first_assess_tx() as docs:
            current = next((d for d in docs if d["receipt_no"] == receipt_no), None)
            if current is None:
                return None, False, f"首测评估回执 {receipt_no} 不存在"

            # 同一条观测重复提交（例如浏览器重试）：幂等，不重复登记绑定。
            history_ids = [e.get("entry_id") for e in current.get("evidence_history", [])]
            if current.get("evidence") and current["evidence"].get("entry_id") == ev["entry_id"] \
                    and current["evidence"].get("source_module") == ev["source_module"]:
                self._add_message(current, "evidence_replay",
                                  f"实测回执 {ev['record_no']} 重复送达，原绑定不变")
                current["updated_at"] = now_iso()
                return current, True, f"该实测已在回执 {receipt_no} 中受理，无需重复交回"
            if ev["entry_id"] in history_ids and any(
                e.get("source_module") == ev["source_module"]
                for e in current.get("evidence_history", [])
            ):
                current["updated_at"] = now_iso()
                return current, True, f"实测记录 {ev['record_no']} 已在本回执留档，绑定关系不变"

            if current["state"] == EFFECTIVE:
                # 结论已生效：唯一证据锁定，后到一笔只留档，绝不替换。
                current.setdefault("late_receipts", []).append(ev)
                current.setdefault("evidence_history", []).append({**ev, "linked": False})
                self._add_message(
                    current,
                    "late_evidence",
                    f"后到实测 {ev['record_no']}（{field} {ev['raw_value']}）已入库留档；"
                    f"生效结论仍唯一关联 {current['evidence']['record_no']}"
                    f"（{current['evidence']['raw_value']}），后到数据不会替换结论所用测量",
                )
                current["updated_at"] = now_iso()
                message = (
                    f"实测 {ev['raw_value']}（{ev['record_no']}）已登记为后到回执并留档；"
                    f"但首测结论已生效，仍只关联原实测 "
                    f"{current['evidence']['record_no']}（{current['evidence']['raw_value']}），"
                    "后到数据不会替换结论依据"
                )
                return current, True, message

            current.setdefault("evidence_history", []).append({**ev, "linked": True})
            if current.get("evidence") is None:
                current["evidence"] = ev
                current["state"] = ACCEPTED
                self._add_message(
                    current,
                    "evidence_accepted",
                    f"实测回执已受理：{MODULE_LABELS.get(source_module, source_module)} "
                    f"{ev['record_no']} 的{field}={ev['raw_value']}（{ev['measurer']}，"
                    f"{ev['measure_date']}），同树数值校验通过，成为首测结论唯一候选依据",
                )
                message = (
                    f"实测已受理：{field} {ev['raw_value']}（{ev['record_no']}）属于本树现场测量，"
                    f"回执 {receipt_no} 状态更新为「{ACCEPTED}」，可确认首测结论"
                )
                mirror_status = ACCEPTED
            else:
                current.setdefault("additional_evidence", []).append(ev)
                self._add_message(
                    current,
                    "evidence_additional",
                    f"又收到同树实测 {ev['record_no']}（{ev['raw_value']}）；"
                    f"首份实测 {current['evidence']['record_no']} 仍为结论依据，本笔留存备查",
                )
                message = (
                    f"实测 {ev['raw_value']} 已留档；首份实测 "
                    f"{current['evidence']['record_no']} 已作为结论依据，绑定不被替换"
                )
                mirror_status = None
            current["updated_at"] = now_iso()

        if mirror_status:
            self._mirror_anchor_status(int(current["anchor_id"]), mirror_status)
        return current, True, message

    def on_measurement_registered(self, source_module: str, entry: dict[str, Any]) -> None:
        """通用登记入口写入真实测量后，自动挂到本树唯一未办结回执上。

        这样补录人即使走普通「登记监测记录」入口把 17cm 入库（例如浏览器失联后
        由另一端补录），回执两个入口也能立刻对上，且不会另起第二次评估。
        """
        try:
            tree_code = entry.get("古树编号") or entry.get("母树编号")
            if not tree_code or source_module not in EVIDENCE_FIELDS:
                return
            open_apps = [
                d for d in store.list_first_assess()
                if d.get("tree_code") == tree_code and d.get("state") in OPEN_STATES
            ]
            if not open_apps:
                return
            app = max(open_apps, key=lambda d: d.get("created_at", ""))
            field, _ = EVIDENCE_FIELDS[source_module]
            if parse_measurement_number(entry.get(field)) is None:
                return
            self.attach_registered_evidence(
                app["receipt_no"],
                source_module=source_module,
                entry=entry,
                channel="补录入库自动关联",
            )
        except Exception:  # 关联失败不应让测量登记本身失败
            logger.exception("首测回执自动关联测量记录失败")

    # ============================ 命令：确认生效 / 交班 ============================

    def confirm(
        self,
        receipt_no: str,
        *,
        actor: str | None = None,
        remark: str | None = None,
    ) -> tuple[dict[str, Any] | None, bool, str]:
        with store.first_assess_tx() as docs:
            app = next((d for d in docs if d["receipt_no"] == receipt_no), None)
            if app is None:
                return None, False, f"首测评估回执 {receipt_no} 不存在"

            if app["state"] == EFFECTIVE and app.get("conclusion"):
                ev = app["conclusion"]["evidence"]
                return app, True, (
                    f"回执 {receipt_no} 的首测结论已于 {app['conclusion']['confirmed_at']} 生效，"
                    f"唯一依据 {ev.get('record_no')}（{ev.get('raw_value')}）；"
                    "重复确认不会再次生效或更换测量"
                )

            if app["state"] == WAITING or not app.get("evidence"):
                return app, False, (
                    "仍缺少同树实测依据（胸径CM 或新梢长度的真实测量），"
                    "不能确认首测结论；请等待同岗补测人员交回实测"
                )

            ev = app["evidence"]
            confirmed_by = actor or app.get("requester") or "巡护员"
            app["state"] = EFFECTIVE
            app["conclusion"] = {
                "result": "首测评估生效，本次核查办结",
                "summary": (
                    f"依据 {app['tree_code']} 同树已登记现场测量 "
                    f"{ev['field']}={ev['raw_value']}（{MODULE_LABELS.get(ev['source_module'])}"
                    f"记录 {ev['record_no']}，测量人 {ev['measurer'] or '—'}，"
                    f"日期 {ev['measure_date'] or '—'}）作出首测结论；"
                    f"结论唯一关联观测 #{ev['entry_id']}，后续到数不替换"
                ),
                "evidence": ev,
                "confirmed_by": confirmed_by,
                "confirmed_at": now_iso(),
                "remark": remark or "",
                "idempotent": False,
            }
            self._add_message(
                app,
                "confirmed",
                f"{confirmed_by} 确认首测评估结论生效：绑定 {ev['record_no']} "
                f"（{ev['field']} {ev['raw_value']}），古树登记侧本次核查判定「{VERDICT_CLOSED}」",
            )
            app["updated_at"] = now_iso()

        self._mirror_anchor_status(int(app["anchor_id"]), "已评估")
        return app, True, (
            f"首测评估已生效：回执 {receipt_no} 已绑定唯一实测 "
            f"{ev['record_no']}（{ev['field']} {ev['raw_value']}），"
            "古树登记可据此判定本次核查已办结"
        )

    def handover(
        self,
        receipt_no: str,
        *,
        to_name: str = "接班巡护员",
        role: str = "接班巡护员",
        note: str | None = None,
        from_name: str | None = None,
    ) -> tuple[dict[str, Any] | None, bool, str]:
        with store.first_assess_tx() as docs:
            app = next((d for d in docs if d["receipt_no"] == receipt_no), None)
            if app is None:
                return None, False, f"首测评估回执 {receipt_no} 不存在"
            if app["state"] == EFFECTIVE:
                return app, True, (
                    f"回执 {receipt_no} 已生效办结，接班人只需查看结论与实测依据，无需延续操作"
                )
            app["handover"] = {
                "from": from_name or app.get("requester") or "原办理巡护员",
                "to": to_name or "接班巡护员",
                "role": role or "接班巡护员",
                "note": note or "",
                "at": now_iso(),
            }
            self._add_message(
                app,
                "handover",
                f"交班：{app['handover']['from']} 将原回执 {receipt_no} 交由 "
                f"{app['handover']['to']}（{app['handover']['role']}）直接延续，"
                "沿用同一申请，不发起第二次评估",
            )
            app["updated_at"] = now_iso()
            return app, True, (
                f"已记录交班：{to_name} 可凭原回执 {receipt_no} 直接延续"
                f"（当前状态「{app['state']}」），无需重新发起评估"
            )

    # ============================ 内部工具 ============================

    def _create_measurement(
        self,
        *,
        source_module: str,
        tree_code: str,
        field: str,
        raw_value: str,
        measurer: str,
        measure_date: str,
        remark: str | None,
        seq_hint: int,
    ) -> dict[str, Any] | None:
        """通过对应模块服务登记一条真实现场测量（复用必填校验与 id 分配）。"""
        # 用下一自增 id 生成业务编号，保证同一秒内连续补测也不会重号。
        next_id = max((int(r.get("id", 0)) for r in store.rows(source_module)), default=0) + 1
        if source_module == "growth_monitor":
            from app.services.growth_monitor import GrowthMonitorService

            values = {
                "_skip_first_assess_hook": True,
                "监测编号": f"GROW-SUP-{next_id:04d}",
                "古树编号": tree_code,
                "新梢长度": raw_value,
                "叶色评级": "现场补测",
                "花果数量": 0,
                "病虫害等级": "未填报",
                "监测人": measurer,
                "监测日期": measure_date,
                "备注说明": remark or "同岗补测人员代交首测当天数据",
            }
            entry, missing = GrowthMonitorService().create_entry(values)
            return entry if not missing else None
        if source_module == "trunk_measure":
            from app.services.trunk_measure import TrunkMeasureService

            values = {
                "_skip_first_assess_hook": True,
                "测量编号": f"TRUN-SUP-{next_id:04d}",
                "古树编号": tree_code,
                "胸径CM": raw_value,
                "地径CM": "",
                "树高M": "",
                "冠幅东西": "",
                "冠幅南北": "",
                "测量人": measurer,
                "备注说明": remark or "同岗补测人员代交首测胸径数据",
            }
            entry, missing = TrunkMeasureService().create_entry(values)
            return entry if not missing else None
        return None

    def _mirror_anchor_status(self, anchor_id: int, status: str) -> None:
        """把回执状态镜像到自动首测记录的 status，保证列表页与回执口径一致。"""
        with store.edit("growth_monitor"):
            rows = store.rows("growth_monitor")
            row = next((r for r in rows if int(r.get("id", 0)) == anchor_id), None)
            if row is not None:
                row["status"] = status
                row["pending"] = status != "已评估"
                row["abnormal"] = False

    @staticmethod
    def _new_receipt_no(docs: list[dict[str, Any]]) -> str:
        seq = 0
        for doc in docs:
            match = _RECEIPT_SEQ_RE.search(str(doc.get("receipt_no", "")))
            if match:
                seq = max(seq, int(match.group(1)))
        return f"FA{datetime.now():%Y%m%d}-{seq + 1:04d}"

    @staticmethod
    def _add_message(app: dict[str, Any], kind: str, text: str) -> None:
        app.setdefault("messages", []).append({
            "at": now_iso(),
            "type": kind,
            "text": text,
        })

    @staticmethod
    def _replay_message(app: dict[str, Any]) -> str:
        if app["state"] == WAITING:
            return (
                f"原首测评估回执 {app['receipt_no']} 仍为「{WAITING}」，"
                "等待同树实测；重试未重复发起申请，请补测人员交回当天数据"
            )
        if app["state"] == ACCEPTED:
            ev = app.get("evidence") or {}
            return (
                f"原回执 {app['receipt_no']} 已受理实测 {ev.get('record_no')}"
                f"（{ev.get('raw_value')}），尚待确认结论；重试不会重复受理"
            )
        ev = app.get("evidence") or {}
        return (
            f"原回执 {app['receipt_no']} 已生效，结论唯一关联 {ev.get('record_no')}"
            f"（{ev.get('raw_value')}）；重试不会再次确认"
        )


first_assess = FirstAssessmentService()
