"""树干测量领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class TrunkMeasureService(BaseModuleService):
    MODULE = "trunk_measure"
    ENTITY = "测量记录"
    OPERATION_TERM = "确认增长"
    ACTION_HOLD = None
    LIST_FIELDS = ["测量编号", "古树编号", "胸径CM", "地径CM", "树高M", "冠幅东西", "冠幅南北", "测量人"]
    REQUIRED_FIELDS = ["测量编号", "古树编号", "胸径CM"]
    STATUS_ORDER = ["已测量", "增长正常", "增长停滞", "已复核"]
    ACTION_RULES = {"确认增长": "增长正常", "标记停滞": "增长停滞", "复核数据": "已复核"}
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        skip_hook = bool(values.pop("_skip_first_assess_hook", False))
        entry, missing = super().create_entry(values)
        if entry is not None and not missing and not skip_hook:
            from app.services.first_assessment import first_assess

            first_assess.on_measurement_registered(self.MODULE, entry)
        return entry, missing
