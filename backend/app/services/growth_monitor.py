"""生长监测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GrowthMonitorService(BaseModuleService):
    MODULE = "growth_monitor"
    ENTITY = "监测记录"
    OPERATION_TERM = "确认正常"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测编号", "古树编号", "新梢长度", "叶色评级", "花果数量", "病虫害等级", "监测人", "监测日期"]
    REQUIRED_FIELDS = ["监测编号", "古树编号", "新梢长度"]
    STATUS_ORDER = ["已监测", "生长正常", "生长衰退", "已评估"]
    ACTION_RULES = {"确认正常": "生长正常", "标记衰退": "生长衰退", "提交评估": "已评估"}
    NEGATIVE_ACTIONS = []
