"""生长监测领域服务：字段、状态和动作来自业务配置，首测评估走专门的回执闭环。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService
from app.store import store


class GrowthMonitorService(BaseModuleService):
    MODULE = "growth_monitor"
    ENTITY = "监测记录"
    OPERATION_TERM = "确认正常"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测编号", "古树编号", "新梢长度", "叶色评级", "花果数量", "病虫害等级", "监测人", "监测日期"]
    REQUIRED_FIELDS = ["监测编号", "古树编号", "新梢长度"]
    # 「等待实测/已受理」是首测评估回执状态在列表记录上的镜像，
    # 「已评估」只在真实实测绑定且结论生效后出现。
    STATUS_ORDER = ["已监测", "生长正常", "生长衰退", "等待实测", "已受理", "已评估"]
    ACTION_RULES = {"确认正常": "生长正常", "标记衰退": "生长衰退", "提交评估": "已评估"}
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
        from app.services.first_assessment import first_assess

        return first_assess.enrich_growth_rows(rows), total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        row = super().get_entry(entry_id)
        if row is None:
            return None
        from app.services.first_assessment import first_assess

        return first_assess.enrich_growth_row(row)

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        # 首测回执的补测交回会显式绑定一次，跳过这里的自动挂钩，避免重复受理。
        skip_hook = bool(values.pop("_skip_first_assess_hook", False))
        entry, missing = super().create_entry(values)
        if entry is not None and not missing and not skip_hook:
            from app.services.first_assessment import first_assess

            first_assess.on_measurement_registered(self.MODULE, entry)
        return entry, missing

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        # 首测自动记录上的「提交评估」是状态化回执入口：
        # 无回执->发起(等待实测)；已受理->确认生效；已生效->幂等回放。
        if action == "提交评估":
            row = store.find(self.MODULE, entry_id)
            if row is not None:
                from app.services.first_assessment import first_assess, is_first_measure_record

                if is_first_measure_record(row):
                    return first_assess.handle_submit_action(entry_id)
        return super().run_action(entry_id, action)
