"""
回测接口层 (Controller)
支持 SSE 实时推送回测状态更新
"""

import asyncio
import json
from typing import List, Set

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from core.database import get_db
from models.schemas import (
    BacktestResponseSchema, 
    BacktestDetailSchema,
    ResponseModel
)
from services.backtest_service import BacktestService

router = APIRouter(prefix="/backtest", tags=["回测"])

# SSE 事件队列池 - 所有连接的客户端
_sse_clients: Set[asyncio.Queue] = set()


@router.get("/results", response_model=ResponseModel)
async def get_backtest_results(
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """获取回测结果列表"""
    service = BacktestService(db)
    results = service.get_results_list(limit)
    return ResponseModel(data=results)


@router.get("/detail/{result_id}", response_model=ResponseModel)
async def get_backtest_detail(
    result_id: int,
    db: Session = Depends(get_db)
):
    """获取回测详情"""
    service = BacktestService(db)
    detail = service.get_result_detail(result_id)
    if not detail:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    return ResponseModel(data=detail)


@router.delete("/delete/{result_id}", response_model=ResponseModel)
async def delete_backtest_result(
    result_id: int,
    db: Session = Depends(get_db)
):
    """删除回测结果"""
    service = BacktestService(db)
    success = service.delete_backtest(result_id)
    if not success:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    # 通知所有 SSE 客户端
    await _broadcast_event("backtest_deleted", {"id": result_id})
    return ResponseModel(message="删除成功")


@router.post("/notify", response_model=ResponseModel)
async def notify_backtest_update(request: Request):
    """
    回测脚本写入数据库后调用此接口通知 dashboard 刷新
    Body: {"event": "backtest_completed", "data": {...}}
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    event = body.get("event", "backtest_updated")
    data = body.get("data", {})
    await _broadcast_event(event, data)
    return ResponseModel(message="通知已发送", data={"clients": len(_sse_clients)})


@router.get("/events")
async def backtest_events(request: Request):
    """
    SSE 端点 - 前端通过 EventSource 连接，实时接收回测状态更新
    """
    queue: asyncio.Queue = asyncio.Queue()
    _sse_clients.add(queue)

    async def event_generator():
        try:
            # 连接确认
            yield f"event: connected\ndata: {json.dumps({'message': 'SSE connected'})}\n\n"
            while True:
                # 检查客户端是否断开
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"event: {event['type']}\ndata: {json.dumps(event['data'])}\n\n"
                except asyncio.TimeoutError:
                    # 心跳保活
                    yield f"event: heartbeat\ndata: {json.dumps({'ts': asyncio.get_event_loop().time()})}\n\n"
        finally:
            _sse_clients.discard(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


async def _broadcast_event(event_type: str, data: dict):
    """向所有 SSE 客户端广播事件"""
    event = {"type": event_type, "data": data}
    dead_queues = []
    for queue in _sse_clients:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            dead_queues.append(queue)
    for q in dead_queues:
        _sse_clients.discard(q)
