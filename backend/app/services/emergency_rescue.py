"""应急救护领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EmergencyRescueService(BaseModuleService):
    MODULE = "emergency_rescue"
    ENTITY = "救护记录"
    OPERATION_TERM = "开始救护"
    ACTION_HOLD = None
    LIST_FIELDS = ["救护编号", "古树编号", "受灾类型", "受损程度", "救护措施", "救护效果", "救护人", "救护日期"]
    REQUIRED_FIELDS = ["救护编号", "古树编号", "受灾类型"]
    STATUS_ORDER = ["已发现", "救护中", "已救护", "持续观察"]
    ACTION_RULES = {"开始救护": "救护中", "救护完成": "已救护", "持续观察": "持续观察"}
    NEGATIVE_ACTIONS = []
