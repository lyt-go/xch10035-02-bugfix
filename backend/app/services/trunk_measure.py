"""树干测量领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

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
