"""养护方案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ConservePlanService(BaseModuleService):
    MODULE = "conserve_plan"
    ENTITY = "养护方案"
    OPERATION_TERM = "提交审批"
    ACTION_HOLD = None
    LIST_FIELDS = ["方案编号", "古树编号", "养护类型", "养护措施", "实施周期", "经费预算", "编制人", "编制日期"]
    REQUIRED_FIELDS = ["方案编号", "古树编号", "养护类型"]
    STATUS_ORDER = ["编制中", "待审批", "实施中", "已验收"]
    ACTION_RULES = {"提交审批": "待审批", "开始实施": "实施中", "验收完成": "已验收"}
    NEGATIVE_ACTIONS = []
