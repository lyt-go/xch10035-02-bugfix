"""保护档案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ArchiveReportService(BaseModuleService):
    MODULE = "archive_report"
    ENTITY = "档案记录"
    OPERATION_TERM = "提交审核"
    ACTION_HOLD = None
    LIST_FIELDS = ["档案编号", "古树编号", "档案类型", "档案摘要", "编制人", "编制日期", "审核人", "备注说明"]
    REQUIRED_FIELDS = ["档案编号", "古树编号", "档案类型"]
    STATUS_ORDER = ["编制中", "已提交", "已审核", "已归档"]
    ACTION_RULES = {"提交审核": "已提交", "审核通过": "已审核", "归档档案": "已归档"}
    NEGATIVE_ACTIONS = []
