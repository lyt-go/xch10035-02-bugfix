"""病虫害防治领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PestControlService(BaseModuleService):
    MODULE = "pest_control"
    ENTITY = "防治记录"
    OPERATION_TERM = "开始防治"
    ACTION_HOLD = None
    LIST_FIELDS = ["防治编号", "古树编号", "害虫种类", "危害程度", "防治方法", "用药记录", "防治人", "防治日期"]
    REQUIRED_FIELDS = ["防治编号", "古树编号", "害虫种类"]
    STATUS_ORDER = ["已发现", "防治中", "已控制", "反复发生"]
    ACTION_RULES = {"开始防治": "防治中", "确认控制": "已控制", "标记反复": "反复发生"}
    NEGATIVE_ACTIONS = []
