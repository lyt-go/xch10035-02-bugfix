"""繁殖培育领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PropagationService(BaseModuleService):
    MODULE = "propagation"
    ENTITY = "繁殖记录"
    OPERATION_TERM = "开始培育"
    ACTION_HOLD = None
    LIST_FIELDS = ["繁殖编号", "母树编号", "繁殖方式", "繁殖数量", "成活数量", "培育地点", "操作人", "操作日期"]
    REQUIRED_FIELDS = ["繁殖编号", "母树编号", "繁殖方式"]
    STATUS_ORDER = ["已繁殖", "培育中", "已成活", "已移栽"]
    ACTION_RULES = {"开始培育": "培育中", "确认成活": "已成活", "登记移栽": "已移栽"}
    NEGATIVE_ACTIONS = []
