"""根系保护领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RootProtectService(BaseModuleService):
    MODULE = "root_protect"
    ENTITY = "保护记录"
    OPERATION_TERM = "确认良好"
    ACTION_HOLD = None
    LIST_FIELDS = ["记录编号", "古树编号", "根系裸露", "土壤板结", "人为干扰", "保护措施", "记录人", "记录日期"]
    REQUIRED_FIELDS = ["记录编号", "古树编号", "根系裸露"]
    STATUS_ORDER = ["已检查", "根系良好", "根系受损", "已修复"]
    ACTION_RULES = {"确认良好": "根系良好", "标记受损": "根系受损", "修复完成": "已修复"}
    NEGATIVE_ACTIONS = []
