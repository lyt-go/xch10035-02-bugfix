"""业务路由汇总：跨模块/首测回执路由必须优先注册，避免被动态/{module}路由抢先匹配。"""
from __future__ import annotations

from app.routers import cross_module, first_assess, resource

# first_assess 的 /api/first-assess/applications 是两段路径，
# 必须排在 resource 的 /api/{module}/{entry_id} 之前。
ROUTERS = [cross_module, first_assess, resource]
