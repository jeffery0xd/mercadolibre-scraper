#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MercadoLibre 商品采集器 - 数据模型
"""

from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, HttpUrl


class ScrapeRequest(BaseModel):
    """采集请求模型"""
    url: HttpUrl
    limit: Optional[int] = 10
    filename: Optional[str] = None
    
    class Config:
        json_encoders = {
            HttpUrl: str
        }


class TaskResponse(BaseModel):
    """任务响应模型"""
    task_id: str
    status: str
    message: str


class ProductPreview(BaseModel):
    """商品预览模型"""
    title: str
    price: str
    image_url: Optional[str] = None
    url: str


class TaskResult(BaseModel):
    """任务结果模型"""
    count: int
    preview: List[ProductPreview]
    file: Dict[str, Any]


class TaskStatus(BaseModel):
    """任务状态模型"""
    task_id: str
    status: str  # idle, running, completed, failed
    message: str
    progress: Optional[Dict[str, int]] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }


class WebSocketMessage(BaseModel):
    """WebSocket消息模型"""
    type: str  # started, progress, completed, error
    message: str
    current: Optional[int] = None
    total: Optional[int] = None
    progress_percent: Optional[int] = None
    status: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
