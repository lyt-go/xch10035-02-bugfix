"""铭牌管理领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HeritageSignService(BaseModuleService):
    MODULE = "heritage_sign"
    ENTITY = "铭牌档案"
    OPERATION_TERM = "确认挂牌"
    ACTION_HOLD = None
    LIST_FIELDS = ["铭牌编号", "古树编号", "铭牌材质", "挂牌日期", "铭牌状态", "更换日期", "负责人", "备注说明"]
    REQUIRED_FIELDS = ["铭牌编号", "古树编号", "铭牌材质"]
    STATUS_ORDER = ["待挂牌", "完好", "破损", "已更换"]
    ACTION_RULES = {"确认挂牌": "完好", "标记破损": "破损", "更换铭牌": "已更换"}
    NEGATIVE_ACTIONS = []
