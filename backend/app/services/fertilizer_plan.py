"""施肥方案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FertilizerPlanService(BaseModuleService):
    MODULE = "fertilizer_plan"
    ENTITY = "施肥记录"
    OPERATION_TERM = "确认效果"
    ACTION_HOLD = None
    LIST_FIELDS = ["施肥编号", "古树编号", "肥料类型", "施肥量", "施肥方式", "施肥时间", "操作人", "备注说明"]
    REQUIRED_FIELDS = ["施肥编号", "古树编号", "肥料类型"]
    STATUS_ORDER = ["已施肥", "效果良好", "效果不佳", "已调整"]
    ACTION_RULES = {"确认效果": "效果良好", "标记不佳": "效果不佳", "调整方案": "已调整"}
    NEGATIVE_ACTIONS = []
