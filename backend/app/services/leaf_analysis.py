"""叶片分析领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class LeafAnalysisService(BaseModuleService):
    MODULE = "leaf_analysis"
    ENTITY = "分析记录"
    OPERATION_TERM = "确认均衡"
    ACTION_HOLD = None
    LIST_FIELDS = ["分析编号", "古树编号", "叶片含氮", "叶片含磷", "叶片含钾", "微量元素", "分析人", "分析日期"]
    REQUIRED_FIELDS = ["分析编号", "古树编号", "叶片含氮"]
    STATUS_ORDER = ["已采样", "营养均衡", "缺素症状", "已补充"]
    ACTION_RULES = {"确认均衡": "营养均衡", "标记缺素": "缺素症状", "补充完成": "已补充"}
    NEGATIVE_ACTIONS = []
