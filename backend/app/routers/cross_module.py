"""跨模块关联查询接口。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.services.cross_module import orchestrator

router = APIRouter(prefix="/api", tags=["跨模块关联"])


@router.get("/cross-links")
def list_cross_links() -> list[dict]:
    """列出所有跨模块业务链路及其当前状态。"""
    return orchestrator.get_all_cross_links_summary()


@router.get("/cross-module-links")
def module_cross_links_by_name(module: str = Query(..., description="模块名称")) -> list[dict]:
    """获取某模块相关的跨模块链路定义。"""
    links = orchestrator.get_cross_links_for_module(module)
    if not links:
        raise HTTPException(status_code=404, detail=f"模块 {module} 暂无关联链路")
    return links


@router.get("/cross-module-related")
def module_related_entries(module: str = Query(...), tree_code: str = Query(...)) -> list[dict]:
    """根据古树编号查找某模块在其它模块中的关联记录。"""
    return orchestrator.get_related_entries(module, tree_code)


@router.get("/tree-cross-view/{tree_code}")
def tree_cross_view(tree_code: str) -> dict:
    """获取某棵古树的跨模块全景视图。"""
    result = orchestrator.get_tree_cross_view(tree_code)
    if result["total_entries"] == 0:
        raise HTTPException(status_code=404, detail=f"未找到古树编号为 {tree_code} 的任何记录")
    return result