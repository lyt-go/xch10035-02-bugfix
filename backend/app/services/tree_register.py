"""古树登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class TreeRegisterService(BaseModuleService):
    MODULE = "tree_register"
    ENTITY = "古树档案"
    OPERATION_TERM = "确认建档"
    ACTION_HOLD = None
    LIST_FIELDS = ["古树编号", "树种名称", "树龄估算", "胸径CM", "树高M", "冠幅M", "保护等级", "备注说明"]
    REQUIRED_FIELDS = ["古树编号", "树种名称", "树龄估算"]
    STATUS_ORDER = ["待登记", "已建档", "濒危关注", "已死亡"]
    ACTION_RULES = {"确认建档": "已建档", "标记濒危": "濒危关注", "登记死亡": "已死亡"}
    NEGATIVE_ACTIONS = []

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows, total = super().list_entries(
            filters=filters, keyword=keyword, status=status, page=page, size=size
        )
        # 古树登记入口凭首测评估回执判定本次核查「已办结」或「待接班继续」。
        from app.services.first_assessment import first_assess

        return first_assess.enrich_tree_rows(rows), total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        row = super().get_entry(entry_id)
        if row is None:
            return None
        from app.services.first_assessment import first_assess

        return first_assess.enrich_tree_rows([row])[0]
