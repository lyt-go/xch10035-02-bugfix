"""支撑加固领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SupportInstallService(BaseModuleService):
    MODULE = "support_install"
    ENTITY = "加固记录"
    OPERATION_TERM = "确认安装"
    ACTION_HOLD = None
    LIST_FIELDS = ["加固编号", "古树编号", "支撑类型", "支撑位置", "材料规格", "安装日期", "施工人", "备注说明"]
    REQUIRED_FIELDS = ["加固编号", "古树编号", "支撑类型"]
    STATUS_ORDER = ["待安装", "已安装", "需维护", "已更换"]
    ACTION_RULES = {"确认安装": "已安装", "安排维护": "需维护", "更换装置": "已更换"}
    NEGATIVE_ACTIONS = []
