"""光照条件领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class LightConditionService(BaseModuleService):
    MODULE = "light_condition"
    ENTITY = "光照记录"
    OPERATION_TERM = "确认充足"
    ACTION_HOLD = None
    LIST_FIELDS = ["记录编号", "古树编号", "光照强度", "遮阴程度", "遮挡物类型", "影响评估", "记录人", "记录日期"]
    REQUIRED_FIELDS = ["记录编号", "古树编号", "光照强度"]
    STATUS_ORDER = ["已评估", "光照充足", "光照不足", "已改善"]
    ACTION_RULES = {"确认充足": "光照充足", "标记不足": "光照不足", "改善完成": "已改善"}
    NEGATIVE_ACTIONS = []
