"""周边环境领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SurroundEnvService(BaseModuleService):
    MODULE = "surround_env"
    ENTITY = "环境记录"
    OPERATION_TERM = "确认适宜"
    ACTION_HOLD = None
    LIST_FIELDS = ["记录编号", "古树编号", "硬化面积", "建筑距离", "地下管线", "排水状况", "记录人", "记录日期"]
    REQUIRED_FIELDS = ["记录编号", "古树编号", "硬化面积"]
    STATUS_ORDER = ["已记录", "环境适宜", "环境影响", "已改善"]
    ACTION_RULES = {"确认适宜": "环境适宜", "标记影响": "环境影响", "改善完成": "已改善"}
    NEGATIVE_ACTIONS = []
