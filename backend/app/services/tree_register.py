"""古树登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TreeRegisterService(BaseModuleService):
    MODULE = "tree_register"
    ENTITY = "古树档案"
    OPERATION_TERM = "确认建档"
    ACTION_HOLD = None
    LIST_FIELDS = ["古树编号", "树种名称", "树龄估算", "胸径CM", "树高M", "冠幅M", "保护等级", "备注说明"]
    REQUIRED_FIELDS = ["古树编号", "树种名称", "树龄估算"]
    STATUS_ORDER = ["待登记", "已建档", "濒危关注", "已死亡"]
    ACTION_RULES = {"确认建档": "已建档", "标记濒危": "濒危关注", "登记死亡": "已死亡"}
    NEGATIVE_ACTIONS = []
