"""空洞探测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CavityDetectService(BaseModuleService):
    MODULE = "cavity_detect"
    ENTITY = "探测记录"
    OPERATION_TERM = "确认完好"
    ACTION_HOLD = None
    LIST_FIELDS = ["探测编号", "古树编号", "探测方法", "空洞位置", "空洞体积", "结构评级", "探测人", "探测日期"]
    REQUIRED_FIELDS = ["探测编号", "古树编号", "探测方法"]
    STATUS_ORDER = ["已探测", "结构完好", "存在空洞", "已处理"]
    ACTION_RULES = {"确认完好": "结构完好", "标记空洞": "存在空洞", "处理完成": "已处理"}
    NEGATIVE_ACTIONS = []
