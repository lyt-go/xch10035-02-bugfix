"""修剪记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PruningRecordService(BaseModuleService):
    MODULE = "pruning_record"
    ENTITY = "修剪记录"
    OPERATION_TERM = "确认愈合"
    ACTION_HOLD = None
    LIST_FIELDS = ["修剪编号", "古树编号", "修剪部位", "修剪方式", "修剪量", "伤口处理", "修剪人", "修剪日期"]
    REQUIRED_FIELDS = ["修剪编号", "古树编号", "修剪部位"]
    STATUS_ORDER = ["已修剪", "愈合良好", "愈合不良", "已复查"]
    ACTION_RULES = {"确认愈合": "愈合良好", "标记不良": "愈合不良", "复查完成": "已复查"}
    NEGATIVE_ACTIONS = []
