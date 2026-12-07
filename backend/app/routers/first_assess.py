"""首测评估回执接口：发起、实测交回、结论确认、交班延续与古树接续视图。

路由前缀 /api/first-assess，必须在通用资源路由（/api/{module}/{entry_id}）
之前注册，否则 /api/first-assess/applications 会被动态模块路由吞掉。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.services.first_assessment import first_assess

router = APIRouter(prefix="/api/first-assess", tags=["首测评估回执"])


class InitiatePayload(BaseModel):
    tree_code: str | None = None
    growth_id: int | None = None
    requester: str | None = None
    requester_role: str = "巡护员"
    idempotency_key: str | None = None


class EvidencePayload(BaseModel):
    source_module: str = "growth_monitor"
    entry_id: int | None = None
    field: str | None = None
    value: Any = None
    raw_value: str | None = None
    measurer: str | None = None
    measure_date: str | None = None
    remark: str | None = None
    submitter: str | None = None


class ConfirmPayload(BaseModel):
    actor: str | None = None
    remark: str | None = None


class HandoverPayload(BaseModel):
    to_name: str = "接班巡护员"
    role: str = "接班巡护员"
    note: str | None = None
    from_name: str | None = None


class ReceiptResult(BaseModel):
    ok: bool
    message: str
    application: dict[str, Any] | None = None


@router.get("/applications")
def list_applications(
    tree_code: str | None = Query(default=None),
    state: str | None = Query(default=None),
) -> dict[str, Any]:
    items = first_assess.list_applications(tree_code=tree_code, state=state)
    return {"items": items, "total": len(items)}


@router.get("/applications/{receipt_no}")
def get_application(receipt_no: str) -> dict[str, Any]:
    app = first_assess.get_application(receipt_no)
    if app is None:
        raise HTTPException(status_code=404, detail=f"首测评估回执 {receipt_no} 不存在")
    return app


@router.get("/tree/{tree_code}")
def tree_handover_view(tree_code: str) -> dict[str, Any]:
    view = first_assess.tree_handover(tree_code)
    if view["tree"] is None and not view["applications"]:
        raise HTTPException(status_code=404, detail=f"未找到古树编号为 {tree_code} 的登记或首测申请")
    return view


@router.post("/initiate", response_model=ReceiptResult)
def initiate(payload: InitiatePayload) -> ReceiptResult:
    app, ok, message = first_assess.initiate(
        tree_code=payload.tree_code.strip() if payload.tree_code else None,
        growth_id=payload.growth_id,
        requester=payload.requester,
        requester_role=payload.requester_role,
        idempotency_key=payload.idempotency_key,
    )
    return ReceiptResult(ok=ok, message=message, application=app)


@router.post("/applications/{receipt_no}/evidence", response_model=ReceiptResult)
def submit_evidence(receipt_no: str, payload: EvidencePayload) -> ReceiptResult:
    app, ok, message = first_assess.submit_evidence(
        receipt_no, payload.model_dump(exclude_none=True)
    )
    if app is None:
        raise HTTPException(status_code=404, detail=message)
    return ReceiptResult(ok=ok, message=message, application=app)


@router.post("/applications/{receipt_no}/confirm", response_model=ReceiptResult)
def confirm_application(receipt_no: str, payload: ConfirmPayload) -> ReceiptResult:
    app, ok, message = first_assess.confirm(
        receipt_no, actor=payload.actor, remark=payload.remark
    )
    if app is None:
        raise HTTPException(status_code=404, detail=message)
    return ReceiptResult(ok=ok, message=message, application=app)


@router.post("/applications/{receipt_no}/handover", response_model=ReceiptResult)
def handover_application(receipt_no: str, payload: HandoverPayload) -> ReceiptResult:
    app, ok, message = first_assess.handover(
        receipt_no,
        to_name=payload.to_name,
        role=payload.role,
        note=payload.note,
        from_name=payload.from_name,
    )
    if app is None:
        raise HTTPException(status_code=404, detail=message)
    return ReceiptResult(ok=ok, message=message, application=app)
