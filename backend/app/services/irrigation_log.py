"""灌溉记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class IrrigationLogService(BaseModuleService):
    MODULE = "irrigation_log"
    ENTITY = "灌溉记录"
    OPERATION_TERM = "确认适宜"
    ACTION_HOLD = None
    LIST_FIELDS = ["灌溉编号", "古树编号", "灌溉方式", "灌溉量", "水源类型", "灌溉时长", "操作人", "操作日期"]
    REQUIRED_FIELDS = ["灌溉编号", "古树编号", "灌溉方式"]
    STATUS_ORDER = ["已灌溉", "墒情适宜", "土壤干旱", "已复灌"]
    ACTION_RULES = {"确认适宜": "墒情适宜", "标记干旱": "土壤干旱", "复灌完成": "已复灌"}
    NEGATIVE_ACTIONS = []
