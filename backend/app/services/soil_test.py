"""土壤检测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SoilTestService(BaseModuleService):
    MODULE = "soil_test"
    ENTITY = "检测记录"
    OPERATION_TERM = "确认达标"
    ACTION_HOLD = None
    LIST_FIELDS = ["检测编号", "古树编号", "有机质含量", "pH值", "速效氮", "速效磷", "检测人", "检测日期"]
    REQUIRED_FIELDS = ["检测编号", "古树编号", "有机质含量"]
    STATUS_ORDER = ["已检测", "养分达标", "养分不足", "已改良"]
    ACTION_RULES = {"确认达标": "养分达标", "标记不足": "养分不足", "改良完成": "已改良"}
    NEGATIVE_ACTIONS = []
