#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MercadoLibre 商品采集器 - 核心服务类
"""

import asyncio
import os
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Callable, Any, List
from dataclasses import dataclass, field

# 导入原有的采集器
from mercadolibre_scraper import MercadoLibreScraper

logger = logging.getLogger(__name__)


@dataclass
class ScrapingTask:
    """采集任务数据类"""
    task_id: str
    url: str
    scrape_type: str  # "single_product" or "category"
    max_products: int
    filename: Optional[str] = None
    status: str = "pending"  # pending, running, completed, failed
    progress: Dict[str, int] = field(default_factory=lambda: {"current": 0, "total": 0})
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    def get_status_message(self) -> str:
        """获取状态描述消息"""
        if self.status == "pending":
            return "等待开始"
        elif self.status == "running":
            current = self.progress.get("current", 0)
            total = self.progress.get("total", 0)
            if total > 0:
                return f"正在采集第 {current} / {total} 个商品..."
            else:
                return "正在初始化..."
        elif self.status == "completed":
            count = self.result.get("count", 0) if self.result else 0
            return f"采集完成！成功采集 {count} 个商品"
        elif self.status == "failed":
            return f"采集失败: {self.error or '未知错误'}"
        else:
            return "未知状态"


class ScraperService:
    """采集器服务类"""
    
    def __init__(self):
        self.tasks: Dict[str, ScrapingTask] = {}
        self.output_dir = Path("/workspace/downloads")
        self.output_dir.mkdir(exist_ok=True)
    
    def add_task(self, task: ScrapingTask) -> None:
        """添加新任务"""
        self.tasks[task.task_id] = task
        logger.info(f"新任务已添加: {task.task_id}")
    
    def get_task(self, task_id: str) -> Optional[ScrapingTask]:
        """获取任务"""
        return self.tasks.get(task_id)
    
    def get_all_tasks(self) -> List[ScrapingTask]:
        """获取所有任务"""
        return list(self.tasks.values())
    
    async def execute_scraping(
        self,
        task_id: str,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Dict[str, Any]:
        """执行采集任务"""
        task = self.get_task(task_id)
        if not task:
            return {"success": False, "error": "任务不存在"}
        
        try:
            logger.info(f"开始执行采集任务: {task_id}")
            
            # 初始化采集器（使用有头模式以提高成功率）
            scraper = MercadoLibreScraper(headless=False)
            
            # 清空之前的数据
            scraper.product_data = []
            
            if task.scrape_type == "single_product":
                # 单个商品采集
                if progress_callback:
                    await progress_callback(0, 1, "正在采集商品信息...")
                
                # 在后台线程中运行采集
                product_data = await asyncio.get_event_loop().run_in_executor(
                    None,
                    scraper.scrape_single_product,
                    task.url
                )
                
                if progress_callback:
                    await progress_callback(1, 1, "采集完成")
                
                products = [product_data] if product_data else []
                
            else:
                # 类目采集
                if progress_callback:
                    await progress_callback(0, task.max_products, "正在提取商品链接...")
                
                # 创建带进度回调的采集函数
                def scrape_with_progress():
                    # 重写采集器的方法以支持进度回调
                    original_extract_data = scraper._extract_product_data
                    
                    def extract_with_callback(url):
                        # 更新进度
                        current_count = len(scraper.product_data) + 1
                        if progress_callback:
                            asyncio.create_task(
                                progress_callback(
                                    current_count,
                                    task.max_products,
                                    f"正在采集第 {current_count} 个商品..."
                                )
                            )
                        return original_extract_data(url)
                    
                    scraper._extract_product_data = extract_with_callback
                    return scraper.scrape_category(task.url, task.max_products)
                
                # 在后台线程中运行采集
                products = await asyncio.get_event_loop().run_in_executor(
                    None,
                    scrape_with_progress
                )
            
            # 关闭浏览器
            scraper.close()
            
            if not products:
                return {"success": False, "error": "未能采集到任何商品数据"}
            
            # 生成Excel文件
            filename = task.filename or f"mercadolibre_products_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            if not filename.endswith('.xlsx'):
                filename += '.xlsx'
            
            file_path = self.output_dir / filename
            
            # 将数据保存到采集器实例中以使用原有的导出方法
            scraper.product_data = products
            output_path = scraper.export_to_excel(str(file_path))
            
            # 获取文件大小
            file_size = os.path.getsize(output_path)
            file_size_mb = round(file_size / 1024 / 1024, 2)
            
            # 创建商品预览（前5个）
            preview = []
            for product in products[:5]:
                # 处理图片URL - 如果是列表，取第一张；如果是字符串，直接使用
                image_data = product.get("商品图片*")
                if isinstance(image_data, list) and image_data:
                    image_url = image_data[0]
                elif isinstance(image_data, str):
                    image_url = image_data
                else:
                    image_url = ""
                
                preview.append({
                    "title": product.get("商品标题*", "未知商品"),
                    "price": product.get("商品售价*", "价格未知"),
                    "image_url": image_url,
                    "url": product.get("变体URL", "")
                })
            
            # 更新任务进度
            task.progress = {"current": len(products), "total": len(products)}
            
            result = {
                "success": True,
                "count": len(products),
                "preview": preview,
                "filename": filename,
                "file_path": output_path,
                "file_size": f"{file_size_mb} MB"
            }
            
            logger.info(f"采集任务完成: {task_id}, 采集到 {len(products)} 个商品")
            return result
            
        except Exception as e:
            logger.error(f"采集任务执行失败 {task_id}: {e}")
            try:
                scraper.close()
            except:
                pass
            return {"success": False, "error": str(e)}
