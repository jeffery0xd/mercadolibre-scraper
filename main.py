#!/usr/bin/env python3
"""
MercadoLibre增强版采集器 - Railway特价页面支持版
新增功能：
1. 支持特价页面(ofertas)链接格式
2. 单次任务限制100个商品
3. 智能URL识别和解析
"""

import os
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
import random
import re

import uvicorn
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
from bs4 import BeautifulSoup
import pandas as pd

PORT = int(os.getenv("PORT", 8000))
RAILWAY_ENVIRONMENT = os.getenv("RAILWAY_ENVIRONMENT", "production")

# 默认代理列表（您提供的HTTP代理）
DEFAULT_PROXY_LIST = """http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10000:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10001:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10002:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10003:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10004:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10005:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10006:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10007:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10008:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10009:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10010:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10011:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10012:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10013:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10014:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10015:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10016:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10017:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10018:L2w5NXmz
http://gate-sg.ipfoxy.io:58688:customer-UGvRwPuS-cc-HK-sessid-1754398169_10019:L2w5NXmz"""

app = FastAPI(title="MercadoLibre特价页面采集器", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# 全局变量
current_task: Optional[Dict[str, Any]] = None
task_results: List[Dict[str, Any]] = []
proxy_pool: List[str] = []
os.makedirs("data", exist_ok=True)

def parse_proxy_format(proxy_url: str) -> str:
    """
    将您的代理格式转换为标准格式
    输入: http://host:port:username:password
    输出: http://username:password@host:port
    """
    try:
        # 匹配格式: http://host:port:username:password
        pattern = r'^(https?://)([^:]+):(\d+):([^:]+):(.+)$'
        match = re.match(pattern, proxy_url.strip())
        
        if match:
            protocol, host, port, username, password = match.groups()
            # 转换为标准格式
            standard_format = f"{protocol}{username}:{password}@{host}:{port}"
            print(f"代理转换: {proxy_url} -> {standard_format}")
            return standard_format
        else:
            print(f"代理格式不匹配: {proxy_url}")
            return proxy_url  # 返回原格式
    except Exception as e:
        print(f"代理解析错误: {e}")
        return proxy_url

def detect_url_type(url: str) -> str:
    """
    检测URL类型并返回页面类型
    """
    url_lower = url.lower()
    if '/ofertas' in url_lower:
        return "ofertas"
    elif '/listado' in url_lower or 'listado.mercadolibre' in url_lower:
        return "listado"
    elif '/tiendas' in url_lower:
        return "tiendas"
    else:
        return "unknown"

def get_product_id(url: str) -> str:
    """从URL提取商品ID"""
    if not url:
        return ""
    
    # 匹配MLM商品ID
    match = re.search(r'MLM\d+', url)
    if match:
        return match.group(0)
    
    # 从URL路径生成简单ID
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path_parts = [p for p in parsed.path.split('/') if p]
        if path_parts:
            return path_parts[-1][:10]  # 取最后一段的前10个字符
    except:
        pass
    
    return f"PROD_{random.randint(10000, 99999)}"

class ScrapeRequest(BaseModel):
    url: str
    max_pages: int = 5
    use_proxy: bool = True

class ProxyManager(BaseModel):
    action: str
    proxies: Optional[str] = None
    index: Optional[int] = None

@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "timestamp": datetime.now().isoformat(), 
        "environment": RAILWAY_ENVIRONMENT,
        "proxy_count": len(proxy_pool)
    }

@app.get("/", response_class=HTMLResponse)
async def read_root():
    return HTMLResponse(content=f"""
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>MercadoLibre 特价页面采集器</title>
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{ font-family: 'SF Pro Display', -apple-system, sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; }}
            .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
            .header {{ background: rgba(255,255,255,0.95); border-radius: 15px; padding: 40px; margin-bottom: 30px; text-align: center; backdrop-filter: blur(10px); box-shadow: 0 8px 32px rgba(0,0,0,0.1); }}
            .title {{ font-size: 3em; background: linear-gradient(45deg, #667eea, #764ba2); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 15px; }}
            .badge {{ background: #28a745; color: white; padding: 8px 16px; border-radius: 20px; font-size: 0.9em; margin: 5px; display: inline-block; }}
            .badge.new {{ background: #e74c3c; animation: pulse 2s infinite; }}
            .card {{ background: rgba(255,255,255,0.95); border-radius: 15px; padding: 30px; margin-bottom: 20px; backdrop-filter: blur(10px); box-shadow: 0 8px 32px rgba(0,0,0,0.1); }}
            .tabs {{ display: flex; border-bottom: 2px solid #e1e5e9; margin-bottom: 30px; }}
            .tab {{ padding: 15px 25px; cursor: pointer; border-bottom: 3px solid transparent; font-weight: 600; color: #666; }}
            .tab.active {{ color: #667eea; border-bottom-color: #667eea; }}
            .tab-content {{ display: none; }}
            .tab-content.active {{ display: block; }}
            .form-group {{ margin-bottom: 25px; }}
            .label {{ display: block; margin-bottom: 10px; font-weight: 600; color: #333; }}
            .input, .textarea {{ width: 100%; padding: 15px; border: 2px solid #e1e5e9; border-radius: 10px; font-size: 16px; }}
            .input:focus, .textarea:focus {{ outline: none; border-color: #667eea; }}
            .textarea {{ height: 120px; font-family: monospace; }}
            .button {{ background: linear-gradient(45deg, #667eea, #764ba2); color: white; padding: 15px 30px; border: none; border-radius: 10px; font-size: 16px; cursor: pointer; margin: 5px; }}
            .button:hover {{ transform: translateY(-2px); }}
            .button:disabled {{ background: #ccc; cursor: not-allowed; }}
            .button.danger {{ background: linear-gradient(45deg, #e74c3c, #c0392b); }}
            .button.success {{ background: linear-gradient(45deg, #27ae60, #229954); }}
            .button.warning {{ background: linear-gradient(45deg, #f39c12, #e67e22); }}
            .status {{ padding: 20px; border-radius: 10px; margin: 20px 0; }}
            .status.running {{ background: #ffeaa7; color: #856404; }}
            .status.success {{ background: #00cec9; color: white; }}
            .status.error {{ background: #d63031; color: white; }}
            
            /* 增强的进度条样式 */
            .progress-container {{ margin: 20px 0; }}
            .progress-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }}
            .progress-label {{ font-weight: 600; color: #333; }}
            .progress-percentage {{ font-weight: bold; color: #667eea; font-size: 1.2em; }}
            .progress-bar-container {{ 
                background: linear-gradient(90deg, #f8f9fa, #e9ecef); 
                border-radius: 25px; 
                height: 20px; 
                margin: 10px 0; 
                overflow: hidden; 
                box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);
                position: relative;
            }}
            .progress-bar {{ 
                height: 100%; 
                background: linear-gradient(90deg, #667eea, #764ba2, #667eea); 
                border-radius: 25px; 
                transition: width 0.8s ease-in-out; 
                position: relative;
                background-size: 200% 100%;
                animation: progressShimmer 2s linear infinite;
            }}
            .progress-bar::after {{
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                bottom: 0;
                right: 0;
                background: linear-gradient(45deg, transparent 30%, rgba(255,255,255,0.3) 50%, transparent 70%);
                animation: progressGlow 1.5s ease-in-out infinite;
            }}
            @keyframes progressShimmer {{
                0% {{ background-position: -200% 0; }}
                100% {{ background-position: 200% 0; }}
            }}
            @keyframes progressGlow {{
                0%, 100% {{ opacity: 0; }}
                50% {{ opacity: 1; }}
            }}
            @keyframes pulse {{
                0%, 100% {{ transform: scale(1); }}
                50% {{ transform: scale(1.05); }}
            }}
            
            /* 阶段指示器 */
            .stage-indicator {{ display: flex; justify-content: space-between; margin: 20px 0; }}
            .stage {{ 
                display: flex; 
                flex-direction: column; 
                align-items: center; 
                flex: 1; 
                position: relative;
            }}
            .stage:not(:last-child)::after {{
                content: '';
                position: absolute;
                top: 15px;
                right: -50%;
                width: 100%;
                height: 2px;
                background: #e1e5e9;
                z-index: 1;
            }}
            .stage.completed:not(:last-child)::after {{
                background: #28a745;
            }}
            .stage.active:not(:last-child)::after {{
                background: linear-gradient(90deg, #28a745, #e1e5e9);
            }}
            .stage-icon {{ 
                width: 30px; 
                height: 30px; 
                border-radius: 50%; 
                background: #e1e5e9; 
                display: flex; 
                align-items: center; 
                justify-content: center; 
                color: #666; 
                font-weight: bold; 
                position: relative;
                z-index: 2;
                transition: all 0.3s ease;
            }}
            .stage.completed .stage-icon {{ 
                background: #28a745; 
                color: white; 
            }}
            .stage.active .stage-icon {{ 
                background: #667eea; 
                color: white; 
                animation: pulse 1.5s ease-in-out infinite;
            }}
            .stage-label {{ 
                margin-top: 8px; 
                font-size: 0.85em; 
                color: #666; 
                text-align: center; 
                font-weight: 500;
            }}
            .stage.completed .stage-label {{ color: #28a745; }}
            .stage.active .stage-label {{ color: #667eea; font-weight: 600; }}
            
            /* 实时统计 */
            .live-stats {{ 
                display: grid; 
                grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); 
                gap: 15px; 
                margin: 20px 0; 
                padding: 20px; 
                background: rgba(255,255,255,0.5); 
                border-radius: 10px; 
            }}
            .live-stat {{ text-align: center; }}
            .live-stat-number {{ 
                font-size: 1.8em; 
                font-weight: bold; 
                color: #667eea; 
                display: block;
            }}
            .live-stat-label {{ 
                font-size: 0.9em; 
                color: #666; 
                margin-top: 5px; 
            }}
            
            .proxy-list {{ max-height: 300px; overflow-y: auto; border: 2px solid #e1e5e9; border-radius: 10px; padding: 15px; background: #f8f9fa; }}
            .proxy-item {{ display: flex; justify-content: space-between; align-items: center; padding: 10px; margin: 5px 0; background: white; border-radius: 8px; border-left: 4px solid #28a745; }}
            .proxy-item.inactive {{ border-left-color: #dc3545; }}
            .proxy-text {{ font-family: monospace; font-size: 12px; flex: 1; word-break: break-all; }}
            .proxy-status {{ margin: 0 10px; }}
            .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0; }}
            .stat-card {{ background: rgba(255,255,255,0.7); padding: 20px; border-radius: 10px; text-align: center; }}
            .stat-number {{ font-size: 2.5em; font-weight: bold; color: #667eea; }}
            .stat-label {{ color: #666; margin-top: 5px; }}
            .checkbox-wrapper {{ display: flex; align-items: center; gap: 10px; }}
            
            /* 新增：URL类型识别 */
            .url-type-indicator {{
                display: inline-block;
                padding: 4px 8px;
                border-radius: 12px;
                font-size: 0.8em;
                font-weight: bold;
                margin-left: 10px;
            }}
            .url-type-ofertas {{ background: #e74c3c; color: white; }}
            .url-type-listado {{ background: #3498db; color: white; }}
            .url-type-unknown {{ background: #95a5a6; color: white; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1 class="title">🎯 MercadoLibre 特价页面采集器</h1>
                <div class="badge">Railway部署</div>
                <div class="badge new">🆕 支持特价页面</div>
                <div class="badge">📊 标准产品文档</div>
                <div class="badge new">🔢 限制100产品</div>
                <div class="badge">🔄 智能URL识别</div>
                
                <div class="stats">
                    <div class="stat-card">
                        <div class="stat-number" id="proxyCount">0</div>
                        <div class="stat-label">活跃代理</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-number" id="taskCount">0</div>
                        <div class="stat-label">完成任务</div>
                    </div>
                </div>
            </div>

            <div class="card">
                <div class="tabs">
                    <div class="tab active" onclick="showTab('scraper', this)">🎯 采集设置</div>
                    <div class="tab" onclick="showTab('proxy', this)">🌐 代理管理</div>
                    <div class="tab" onclick="showTab('results', this)">📊 采集结果</div>
                </div>

                <!-- 采集设置选项卡 -->
                <div id="scraper" class="tab-content active">
                    <form id="scrapeForm">
                        <div class="form-group">
                            <label class="label">MercadoLibre URL</label>
                            <input 
                                type="url" 
                                id="url" 
                                class="input" 
                                placeholder="支持格式: https://www.mercadolibre.com.mx/ofertas?... 或普通搜索页面"
                                required
                                onchange="detectUrlType()"
                            >
                            <div id="urlTypeIndicator"></div>
                        </div>
                        
                        <div class="form-group">
                            <label class="label">采集页数 (每页最多100个商品，总共最多100个商品)</label>
                            <input type="number" id="maxPages" class="input" value="3" min="1" max="10">
                        </div>
                        
                        <div class="checkbox-wrapper">
                            <input type="checkbox" id="useProxy" checked>
                            <label for="useProxy" class="label">使用代理采集</label>
                        </div>
                        
                        <button type="submit" class="button" id="startBtn">🚀 开始采集</button>
                        <button type="button" class="button warning" onclick="testUrl()" id="testBtn">🔍 测试URL</button>
                        <button type="button" class="button danger" onclick="testDirectConnection()" id="testDirectBtn">🌐 测试直连</button>
                    </form>
                </div>

                <!-- 代理管理选项卡 -->
                <div id="proxy" class="tab-content">
                    <div class="form-group">
                        <label class="label">批量添加代理 (每行一个)</label>
                        <textarea id="proxyList" class="textarea" placeholder="http://host:port:username:password"></textarea>
                    </div>
                    
                    <button class="button" onclick="addProxies()">➕ 添加代理</button>
                    <button class="button warning" onclick="testProxies()">🔍 测试代理</button>
                    <button class="button danger" onclick="clearProxies()">🗑️ 清空代理</button>
                    
                    <div id="currentProxies" class="proxy-list"></div>
                </div>

                <!-- 采集结果选项卡 -->
                <div id="results" class="tab-content">
                    <div id="taskStatus"></div>
                    <div id="downloadSection" style="display: none;">
                        <h3>📥 下载采集结果</h3>
                        <button class="button success" onclick="downloadFile()" id="downloadBtn">
                            📊 下载Excel文件
                        </button>
                    </div>
                </div>
            </div>
        </div>

        <script>
            let currentStatus = null;
            let statusCheckInterval = null;
            let isTaskRunning = false;

            // 标签页切换
            function showTab(tabName, clickedElement = null) {{
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
                
                // 如果传递了点击的元素，则激活它；否则查找对应的tab元素
                if (clickedElement) {{
                    clickedElement.classList.add('active');
                }} else {{
                    const tabElement = document.querySelector(`[onclick*="showTab('${{tabName}}')"]`);
                    if (tabElement) {{
                        tabElement.classList.add('active');
                    }}
                }}
                
                document.getElementById(tabName).classList.add('active');
                
                if (tabName === 'proxy') {{
                    loadProxyList();
                }}
            }}

            // URL类型检测
            function detectUrlType() {{
                const url = document.getElementById('url').value.toLowerCase();
                const indicator = document.getElementById('urlTypeIndicator');
                
                if (url.includes('/ofertas')) {{
                    indicator.innerHTML = '<span class="url-type-indicator url-type-ofertas">🎁 特价页面</span>';
                }} else if (url.includes('/listado') || url.includes('listado.mercadolibre')) {{
                    indicator.innerHTML = '<span class="url-type-indicator url-type-listado">📋 搜索页面</span>';
                }} else if (url) {{
                    indicator.innerHTML = '<span class="url-type-indicator url-type-unknown">❓ 未知类型</span>';
                }} else {{
                    indicator.innerHTML = '';
                }}
            }}

            // 开始采集
            document.getElementById('scrapeForm').addEventListener('submit', async (e) => {{
                e.preventDefault();
                
                if (isTaskRunning) {{
                    alert('任务正在运行中，请等待完成');
                    return;
                }}
                
                const formData = {{
                    url: document.getElementById('url').value,
                    max_pages: parseInt(document.getElementById('maxPages').value),
                    use_proxy: document.getElementById('useProxy').checked
                }};

                try {{
                    document.getElementById('startBtn').disabled = true;
                    document.getElementById('startBtn').textContent = '🔄 启动中...';
                    isTaskRunning = true;

                    const response = await fetch('/start-scraping', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify(formData)
                    }});

                    if (response.ok) {{
                        showTab('results');
                        startStatusCheck();
                    }} else {{
                        const error = await response.json();
                        alert('启动失败: ' + error.detail);
                        resetButtons();
                    }}
                }} catch (error) {{
                    console.error('Error:', error);
                    alert('启动失败: ' + error.message);
                    resetButtons();
                }}
            }});

            // 重置按钮状态
            function resetButtons() {{
                document.getElementById('startBtn').disabled = false;
                document.getElementById('startBtn').textContent = '🚀 开始采集';
                isTaskRunning = false;
            }}

            // 状态检查
            function startStatusCheck() {{
                if (statusCheckInterval) {{
                    clearInterval(statusCheckInterval);
                }}
                
                statusCheckInterval = setInterval(async () => {{
                    try {{
                        const response = await fetch('/status');
                        const data = await response.json();
                        updateTaskStatus(data);
                        
                        if (data.status === 'completed' || data.status === 'error') {{
                            clearInterval(statusCheckInterval);
                            resetButtons();
                            if (data.status === 'completed') {{
                                showDownloadSection(data.filename);
                            }}
                        }}
                    }} catch (error) {{
                        console.error('状态检查错误:', error);
                    }}
                }}, 1000);
            }}

            // 更新任务状态显示
            function updateTaskStatus(status) {{
                const statusDiv = document.getElementById('taskStatus');
                currentStatus = status;
                
                if (status.status === 'idle') {{
                    statusDiv.innerHTML = '<div class="status">🔄 等待任务启动...</div>';
                    return;
                }}
                
                let stageHtml = '<div class="stage-indicator">';
                const stages = [
                    {{name: '初始化', value: 15}},
                    {{name: '采集数据', value: 75}},
                    {{name: '数据处理', value: 90}},
                    {{name: '保存文件', value: 100}}
                ];
                
                stages.forEach((stage, index) => {{
                    let stageClass = '';
                    if (status.progress >= stage.value) {{
                        stageClass = 'completed';
                    }} else if (status.progress >= (stages[index-1]?.value || 0)) {{
                        stageClass = 'active';
                    }}
                    
                    stageHtml += `
                        <div class="stage ${{stageClass}}">
                            <div class="stage-icon">${{index + 1}}</div>
                            <div class="stage-label">${{stage.name}}</div>
                        </div>
                    `;
                }});
                stageHtml += '</div>';
                
                let statusClass = 'running';
                if (status.status === 'completed') statusClass = 'success';
                if (status.status === 'error') statusClass = 'error';
                
                let statsHtml = '';
                if (status.current_page > 0 || status.total_products > 0) {{
                    statsHtml = `
                        <div class="live-stats">
                            <div class="live-stat">
                                <span class="live-stat-number">${{status.current_page || 0}}</span>
                                <div class="live-stat-label">当前页数</div>
                            </div>
                            <div class="live-stat">
                                <span class="live-stat-number">${{status.total_products || 0}}</span>
                                <div class="live-stat-label">已采集商品</div>
                            </div>
                            <div class="live-stat">
                                <span class="live-stat-number">${{status.current_proxy === '直连' ? '直连' : '代理'}}</span>
                                <div class="live-stat-label">连接方式</div>
                            </div>
                        </div>
                    `;
                }}
                
                statusDiv.innerHTML = `
                    ${{stageHtml}}
                    <div class="status ${{statusClass}}">
                        <div class="progress-container">
                            <div class="progress-header">
                                <span class="progress-label">${{status.message}}</span>
                                <span class="progress-percentage">${{status.progress}}%</span>
                            </div>
                            <div class="progress-bar-container">
                                <div class="progress-bar" style="width: ${{status.progress}}%"></div>
                            </div>
                        </div>
                        ${{statsHtml}}
                    </div>
                `;
            }}

            // 显示下载区域
            function showDownloadSection(filename) {{
                const downloadSection = document.getElementById('downloadSection');
                downloadSection.style.display = 'block';
                downloadSection.querySelector('#downloadBtn').onclick = () => downloadFile(filename);
            }}

            // 下载文件
            function downloadFile(filename) {{
                if (currentStatus && currentStatus.filename) {{
                    window.open(`/download/${{currentStatus.filename}}`, '_blank');
                }} else if (filename) {{
                    window.open(`/download/${{filename}}`, '_blank');
                }} else {{
                    alert('没有可下载的文件');
                }}
            }}

            // 测试URL
            async function testUrl() {{
                const url = document.getElementById('url').value;
                const useProxy = document.getElementById('useProxy').checked;
                
                if (!url) {{
                    alert('请输入URL');
                    return;
                }}
                
                document.getElementById('testBtn').disabled = true;
                document.getElementById('testBtn').textContent = '🔍 测试中...';
                
                try {{
                    const response = await fetch('/test-url', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify({{url, use_proxy: useProxy}})
                    }});
                    
                    const result = await response.json();
                    
                    if (result.success) {{
                        alert(`✅ 测试成功！\\n找到 ${{result.products_found}} 个商品\\n页面标题: ${{result.page_title}}\\n连接方式: ${{result.proxy_used}}`);
                    }} else {{
                        alert(`❌ 测试失败:\\n${{result.message}}`);
                    }}
                }} catch (error) {{
                    alert('测试出错: ' + error.message);
                }} finally {{
                    document.getElementById('testBtn').disabled = false;
                    document.getElementById('testBtn').textContent = '🔍 测试URL';
                }}
            }}

            // 测试直连
            async function testDirectConnection() {{
                const url = document.getElementById('url').value;
                
                if (!url) {{
                    alert('请输入URL');
                    return;
                }}
                
                document.getElementById('testDirectBtn').disabled = true;
                document.getElementById('testDirectBtn').textContent = '🌐 测试中...';
                
                try {{
                    const response = await fetch('/test-url', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify({{url, use_proxy: false}})
                    }});
                    
                    const result = await response.json();
                    
                    if (result.success) {{
                        alert(`✅ 直连测试成功！\\n找到 ${{result.products_found}} 个商品\\n页面标题: ${{result.page_title}}`);
                    }} else {{
                        alert(`❌ 直连测试失败:\\n${{result.message}}`);
                    }}
                }} catch (error) {{
                    alert('测试出错: ' + error.message);
                }} finally {{
                    document.getElementById('testDirectBtn').disabled = false;
                    document.getElementById('testDirectBtn').textContent = '🌐 测试直连';
                }}
            }}

            // 代理管理函数
            async function addProxies() {{
                const proxies = document.getElementById('proxyList').value;
                if (!proxies.trim()) return;
                
                try {{
                    const response = await fetch('/proxy-manage', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify({{action: 'add_bulk', proxies}})
                    }});
                    
                    const result = await response.json();
                    alert(result.message);
                    document.getElementById('proxyList').value = '';
                    loadProxyList();
                    updateProxyCount();
                }} catch (error) {{
                    alert('添加代理失败: ' + error.message);
                }}
            }}

            async function clearProxies() {{
                if (!confirm('确定要清空所有代理吗？')) return;
                
                try {{
                    const response = await fetch('/proxy-manage', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify({{action: 'clear'}})
                    }});
                    
                    const result = await response.json();
                    alert(result.message);
                    loadProxyList();
                    updateProxyCount();
                }} catch (error) {{
                    alert('清空代理失败: ' + error.message);
                }}
            }}

            async function removeProxy(index) {{
                try {{
                    const response = await fetch('/proxy-manage', {{
                        method: 'POST',
                        headers: {{'Content-Type': 'application/json'}},
                        body: JSON.stringify({{action: 'remove', index}})
                    }});
                    
                    const result = await response.json();
                    loadProxyList();
                    updateProxyCount();
                }} catch (error) {{
                    alert('删除代理失败: ' + error.message);
                }}
            }}

            async function loadProxyList() {{
                try {{
                    const response = await fetch('/proxy-list');
                    const data = await response.json();
                    
                    const listDiv = document.getElementById('currentProxies');
                    if (data.proxies.length === 0) {{
                        listDiv.innerHTML = '<p>暂无代理</p>';
                        return;
                    }}
                    
                    listDiv.innerHTML = data.proxies.map((proxy, index) => `
                        <div class="proxy-item">
                            <div class="proxy-text">${{proxy}}</div>
                            <button class="button danger" onclick="removeProxy(${{index}})">删除</button>
                        </div>
                    `).join('');
                }} catch (error) {{
                    console.error('加载代理列表失败:', error);
                }}
            }}

            async function testProxies() {{
                try {{
                    const response = await fetch('/proxy-test');
                    const result = await response.json();
                    alert(`代理测试完成\\n工作代理: ${{result.working}}/${{result.tested}}\\n总代理数: ${{result.total}}`);
                }} catch (error) {{
                    alert('测试代理失败: ' + error.message);
                }}
            }}

            async function updateProxyCount() {{
                try {{
                    const response = await fetch('/proxy-list');
                    const data = await response.json();
                    document.getElementById('proxyCount').textContent = data.count;
                }} catch (error) {{
                    console.error('更新代理计数失败:', error);
                }}
            }}

            // 页面加载时初始化
            window.addEventListener('load', () => {{
                updateProxyCount();
                detectUrlType();
                
                // 设置默认URL示例
                const urlInput = document.getElementById('url');
                if (!urlInput.value) {{
                    urlInput.placeholder = '例如: https://www.mercadolibre.com.mx/ofertas?container_id=MLM779363-1 或 https://listado.mercadolibre.com.mx/laptop';
                }}
            }});
        </script>
    </body>
    </html>
    """)

@app.post("/start-scraping")
async def start_scraping(request: ScrapeRequest, background_tasks: BackgroundTasks):
    global current_task
    
    if current_task and current_task.get('status') == 'running':
        raise HTTPException(status_code=400, detail="已有任务在运行")
    
    # 检测URL类型
    url_type = detect_url_type(request.url)
    
    current_task = {
        'status': 'running',
        'message': f'正在初始化{"特价页面" if url_type == "ofertas" else "普通页面"}采集器...',
        'progress': 0,
        'start_time': datetime.now(),
        'url': request.url,
        'url_type': url_type,
        'max_pages': request.max_pages,
        'use_proxy': request.use_proxy,
        'proxy_count': len(proxy_pool),
        'current_page': 0,
        'total_products': 0,
        'current_proxy': None
    }
    
    background_tasks.add_task(run_scraping_task, request.url, request.max_pages, request.use_proxy)
    return JSONResponse({"message": f"任务已启动 - {url_type}页面采集"})

def clean_url(url: str) -> str:
    """清理URL，移除fragment部分和多余参数"""
    # 移除fragment部分（#后面的内容）
    if '#' in url:
        url = url.split('#')[0]
        print(f"清理URL fragment: {url}")
    return url

async def run_scraping_task(url: str, max_pages: int, use_proxy: bool):
    global current_task, task_results
    
    try:
        # 清理URL
        clean_url_str = clean_url(url)
        url_type = detect_url_type(clean_url_str)
        current_task['message'] = f'初始化完成，开始采集{"特价页面" if url_type == "ofertas" else "普通页面"}数据 ({"使用代理" if use_proxy else "直连"})'
        current_task['progress'] = 15
        await asyncio.sleep(1)  # 给用户时间看到初始化完成
        
        # User-Agent轮换池
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15',
            'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        
        headers = {
            'User-Agent': random.choice(user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8,en-US;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
            'sec-ch-ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1'
        }
        
        all_products = []
        
        for page in range(1, max_pages + 1):
            # 检查是否已达到100个商品限制
            if len(all_products) >= 100:
                current_task['message'] = f'已达到100个商品限制，停止采集'
                print(f"✅ 已达到100个商品限制，停止采集")
                break
                
            current_task['current_page'] = page
            current_task['message'] = f'正在采集第 {page}/{max_pages} 页{"特价商品" if url_type == "ofertas" else ""}... (已采集{len(all_products)}/100)'
            # 进度从15%到75%分布在采集阶段
            current_task['progress'] = 15 + (page * 60 // max_pages)
            
            success = False
            for attempt in range(3):  # 每页重试3次
                try:
                    # 构建页面URL，支持不同类型的MercadoLibre页面
                    if page > 1:
                        if '?' in clean_url_str:
                            # 如果URL已经包含参数，添加&page=N
                            if url_type == "ofertas":
                                # 特价页面使用&page=N参数（从0开始）
                                page_param = page - 1  # 第1页对应page=0，第2页对应page=1
                                if '&page=' in clean_url_str:
                                    # 替换现有的page参数
                                    import re
                                    page_url = re.sub(r'&page=\d+', f'&page={page_param}', clean_url_str)
                                else:
                                    page_url = f"{clean_url_str}&page={page_param}"
                            else:
                                page_url = f"{clean_url_str}&page={page}"
                        else:
                            # 添加查询参数
                            if url_type == "ofertas":
                                page_param = page - 1
                                page_url = f"{clean_url_str}?page={page_param}"
                            else:
                                page_url = f"{clean_url_str}?page={page}"
                    else:
                        page_url = clean_url_str
                    
                    proxies = None
                    current_proxy = None
                    
                    if use_proxy and proxy_pool:
                        # 随机选择一个代理
                        original_proxy = random.choice(proxy_pool)
                        # 转换为标准格式
                        current_proxy = parse_proxy_format(original_proxy)
                        current_task['current_proxy'] = current_proxy
                        proxies = {
                            'http': current_proxy,
                            'https': current_proxy
                        }
                        print(f"使用代理: {current_proxy}")
                    else:
                        current_task['current_proxy'] = "直连"
                    
                    print(f"正在请求第{page}页 ({url_type}): {page_url}")
                    if current_proxy:
                        print(f"使用代理: {current_proxy}")
                    
                    # 创建session以更好地处理cookies和连接
                    session = requests.Session()
                    if proxies:
                        session.proxies.update(proxies)
                    
                    # 禁用自动解压缩，手动处理
                    headers_copy = headers.copy()
                    headers_copy['Accept-Encoding'] = 'identity'  # 禁用压缩
                    
                    response = session.get(
                        page_url, 
                        headers=headers_copy,
                        timeout=30,
                        allow_redirects=True,
                        stream=False
                    )
                    
                    print(f"响应状态码: {response.status_code}")
                    print(f"响应头Content-Type: {response.headers.get('Content-Type', 'Unknown')}")
                    print(f"响应内容长度: {len(response.content)} bytes")
                    
                    if response.status_code == 200:
                        # 检查内容类型
                        content_type = response.headers.get('Content-Type', '').lower()
                        if 'text/html' not in content_type:
                            print(f"警告: 响应不是HTML内容，Content-Type: {content_type}")
                        
                        # 更好的编码处理
                        try:
                            # 首先尝试使用响应头中的编码
                            response.encoding = response.apparent_encoding or 'utf-8'
                            html_content = response.text
                            print(f"使用编码: {response.encoding}")
                            
                            # 验证HTML内容的有效性
                            if len(html_content) < 1000:
                                print(f"警告: HTML内容过短 ({len(html_content)} 字符)，可能有问题")
                            
                            # 检查是否包含MercadoLibre相关内容
                            if 'mercadolibre' not in html_content.lower() and 'mercadolibre' not in response.url.lower():
                                print("警告: 响应内容中未找到MercadoLibre相关标识")
                                print(f"实际响应URL: {response.url}")
                            
                            # 检查是否被重定向到其他页面
                            if response.url != page_url:
                                print(f"注意: URL被重定向 {page_url} -> {response.url}")
                            
                            soup = BeautifulSoup(html_content, 'html.parser')
                            
                        except UnicodeDecodeError as e:
                            print(f"编码错误: {e}")
                            # 尝试强制使用UTF-8
                            try:
                                html_content = response.content.decode('utf-8', errors='ignore')
                                soup = BeautifulSoup(html_content, 'html.parser')
                                print("使用UTF-8强制解码")
                            except Exception as e2:
                                print(f"强制解码也失败: {e2}")
                                continue
                        
                        # 调试信息：检查页面内容
                        page_title = soup.find('title')
                        if page_title:
                            print(f"页面标题: {page_title.get_text()[:100]}")
                        
                        # 检查是否被重定向到其他页面
                        if 'mercadolibre.com' not in response.url:
                            print(f"警告: 被重定向到: {response.url}")
                        
                        # 检查是否遇到验证码或反爬虫页面
                        if any(keyword in soup.get_text().lower() for keyword in ['captcha', 'robot', 'verificación', 'blocked']):
                            print("警告: 可能遇到验证码或反爬虫页面")
                        
                        # 根据页面类型选择不同的解析方法
                        if url_type == "ofertas":
                            products = extract_ofertas_products(soup)
                        else:
                            products = extract_products(soup)
                        
                        if products:
                            # 限制单页商品数量
                            remaining_slots = 100 - len(all_products)
                            products_to_add = products[:remaining_slots]
                            
                            all_products.extend(products_to_add)
                            current_task['total_products'] = len(all_products)
                            print(f"✅ 第 {page} 页采集到 {len(products_to_add)} 个商品，总计 {len(all_products)} 个")
                            print(f"📊 页面类型: {'特价页(ofertas)' if url_type == 'ofertas' else '搜索页(listado)' if 'listado' in page_url else '其他页面'}")
                            success = True
                            break
                        else:
                            print(f"⚠️ 第 {page} 页响应成功但未提取到商品数据")
                            # 保存页面HTML用于调试
                            debug_filename = f"debug_page_{page}_{datetime.now().strftime('%H%M%S')}.html"
                            try:
                                with open(debug_filename, 'w', encoding='utf-8') as f:
                                    f.write(html_content)
                                print(f"调试页面已保存到: {debug_filename}")
                                
                                # 简单检查HTML内容
                                if '<html' in html_content.lower():
                                    print("✓ HTML结构正常")
                                else:
                                    print("✗ HTML结构异常")
                                    
                                if 'mercadolibre' in html_content.lower():
                                    print("✓ 包含MercadoLibre内容")
                                else:
                                    print("✗ 不包含MercadoLibre内容，可能被重定向")
                                    
                            except Exception as e:
                                print(f"保存调试文件失败: {e}")
                    else:
                        print(f"❌ 页面 {page} 响应状态: {response.status_code}")
                        if response.status_code == 403:
                            print("403错误：可能被网站屏蔽，建议更换代理")
                        elif response.status_code == 429:
                            print("429错误：请求过于频繁，增加延迟时间")
                        elif response.status_code >= 500:
                            print("5xx错误：服务器内部错误")
                        
                except Exception as e:
                    print(f"第 {page} 页第 {attempt + 1} 次尝试失败: {e}")
                    if attempt < 2:  # 不是最后一次尝试
                        await asyncio.sleep(2)
                    continue
            
            if not success:
                print(f"第 {page} 页采集完全失败")
            
            # 如果已达到100个商品，提前结束
            if len(all_products) >= 100:
                break
                
            await asyncio.sleep(random.uniform(2, 4))  # 页面间延迟
        
        current_task['progress'] = 80
        current_task['message'] = f'数据采集完成，正在转换为标准产品文档格式...'
        await asyncio.sleep(1)
        
        current_task['progress'] = 90
        current_task['message'] = f'正在保存 {len(all_products)} 个商品到标准产品文档...'
        
        if all_products:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"data/MercadoLibre_产品文档_{timestamp}.xlsx"
            
            df = pd.DataFrame(all_products)
            df.to_excel(filename, index=False, engine='openpyxl')
            
            current_task['status'] = 'completed'
            current_task['message'] = f'✅ 成功采集 {len(all_products)} 个{"特价" if url_type == "ofertas" else ""}商品 (限制100个)'
            current_task['progress'] = 100
            current_task['filename'] = filename
            task_results = all_products
        else:
            current_task['status'] = 'error'
            current_task['message'] = '❌ 未获取到数据，请检查URL或代理设置'
            
    except Exception as e:
        current_task['status'] = 'error'
        current_task['message'] = f'错误: {str(e)}'
        print(f"采集错误: {e}")

def extract_ofertas_products(soup):
    """专门用于解析特价页面(ofertas)的商品信息"""
    products = []
    
    print("🎁 使用特价页面解析器")
    
    # 特价页面专用选择器（基于实际HTML结构）
    ofertas_selectors = [
        '.ui-search-result__item',  # 真实的商品容器类名
        'div.ui-search-result__item',  # 确保是div元素
        '.ui-search-results__item',  # 备用选择器
        '.ui-search-result',  # 搜索结果项
        '[class*="ui-search-result"]',  # 包含ui-search-result的任何元素
        'li.ui-search-layout__item',  # 布局项
        '.ui-search-item',  # 搜索商品项
        'article'  # 文章标签
    ]
    
    product_elements = []
    for selector in ofertas_selectors:
        product_elements = soup.select(selector)
        if product_elements:
            print(f"🎯 使用特价页面选择器: {selector}, 找到 {len(product_elements)} 个元素")
            # 过滤包含商品信息的元素
            filtered_elements = []
            for elem in product_elements:
                # 检查是否包含价格、标题或商品链接
                has_title = elem.select_one('h1, h2, h3, h4, h5, h6, a[title], .title, [class*="title"]')
                has_price = elem.select_one('[class*="price"], [class*="money"], del') or '$' in elem.get_text()
                has_link = elem.select_one('a[href*="MLM"], a[href*="/p/"]')
                
                if (has_title and has_price) or has_link:
                    filtered_elements.append(elem)
            
            if filtered_elements:
                product_elements = filtered_elements[:100]  # 限制100个
                print(f"✅ 特价页面过滤后找到 {len(product_elements)} 个有效商品")
                
                # 调试：显示前几个元素的类名
                for i, elem in enumerate(filtered_elements[:3]):
                    class_names = elem.get('class', [])
                    print(f"   商品元素 {i+1}: {' '.join(class_names) if class_names else '无class'}")
                break
    
    if not product_elements:
        print("⚠️ 特价页面未找到商品元素，尝试调试...")
        # 调试信息
        all_elements = soup.find_all(['div', 'li', 'article'])
        print(f"页面总共有 {len(all_elements)} 个div/li/article元素")
        
        # 查找包含价格符号的元素
        price_elements = soup.find_all(string=lambda text: text and '$' in text)
        print(f"找到 {len(price_elements)} 个包含$符号的文本")
        
        # 查找包含特定class的元素
        ui_search_elements = soup.find_all(class_=lambda x: x and 'ui-search' in x)
        print(f"找到 {len(ui_search_elements)} 个包含ui-search的元素")
        
        # 尝试使用通用解析器
        print("🔄 回退到通用解析器...")
        return extract_products(soup)
    
    # 解析特价页面商品
    for element in product_elements:
        try:
            product_data = {}
            
            # 特价页面标题选择器（基于真实HTML结构）
            title_selectors = [
                'h3.ui-search-item__title a',  # 根据真实结构：h3 > a
                '.ui-search-item__title a',   # 标题内的链接
                'h3.ui-search-item__title',   # h3标题元素
                '.ui-search-item__title',     # 标题类
                '.ui-search-result__content .ui-search-item__title a',
                'a[href*="articulo.mercadolibre.com.mx"]',  # MercadoLibre商品链接
                '.ui-search-item__title-label',
                'h2.ui-search-item__title',
                'a[title]'
            ]
            
            title_text = ""
            for selector in title_selectors:
                title_elem = element.select_one(selector)
                if title_elem:
                    title_text = title_elem.get_text(strip=True)
                    if not title_text and title_elem.get('title'):
                        title_text = title_elem.get('title')
                    if title_text and len(title_text) > 5:  # 确保标题有意义
                        break
            
            # 特价页面图片选择器（基于真实HTML结构）
            image_url = ""
            img_selectors = [
                'img.ui-search-result__image',  # 真实的图片类名
                '.ui-search-result__image-container img',  # 图片容器内的img
                '.ui-search-result__image',     # 图片容器本身可能是img
                'img[alt="Product Image"]',     # 根据alt属性
                'img[src*="mlstatic.com"]',     # MercadoLibre图片CDN
                'img[data-src*="mlstatic.com"]',
                'img[src*="http"]',             # 任何HTTP图片
                'img[data-src*="http"]',
                'img'                           # 最后尝试任何img
            ]
            for selector in img_selectors:
                img_elem = element.select_one(selector)
                if img_elem:
                    # 尝试多个图片属性
                    image_url = (img_elem.get('src', '') or 
                                img_elem.get('data-src', '') or 
                                img_elem.get('data-original', '') or 
                                img_elem.get('data-lazy', ''))
                    
                    if image_url and ('http' in image_url or 'mlstatic' in image_url):
                        # 确保图片URL是完整的
                        if image_url.startswith('//'):
                            image_url = 'https:' + image_url
                        elif image_url.startswith('/'):
                            image_url = 'https://http2.mlstatic.com' + image_url
                        
                        # 验证图片URL有效性
                        if len(image_url) > 10 and ('mlstatic' in image_url or 'http' in image_url):
                            break
                            
                    image_url = ""  # 重置无效的URL
                        
            # 特价页面价格选择器（更全面）
            current_price = ""
            original_price = ""
            
            # 当前价格选择器（基于真实HTML结构）
            price_selectors = [
                '.ui-search-item__current-price',  # 真实的当前价格类名
                'span.ui-search-item__current-price',
                '.ui-search-item__price .ui-search-item__current-price',
                'span.andes-money-amount__fraction',   # Andes框架价格
                '.andes-money-amount__fraction',
                '.andes-money-amount',
                '.ui-search-price .andes-money-amount__fraction',
                '.price-tag-fraction',
                '.price-tag-amount',
                '[class*="current-price"]',
                '[class*="price"]:not([class*="original"]):not([class*="old"])'
            ]
            
            for selector in price_selectors:
                price_elem = element.select_one(selector)
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    if price_text and ('$' in price_text or price_text.replace(',', '').replace('.', '').isdigit()):
                        current_price = price_text
                        break
            
            # 如果还没找到价格，搜索包含$的文本
            if not current_price:
                price_texts = element.find_all(string=lambda text: text and '$' in text)
                for pt in price_texts:
                    if pt.strip() and '$' in pt:
                        current_price = pt.strip()
                        break
            
            # 原价选择器（基于真实HTML结构）
            original_price_selectors = [
                '.ui-search-item__original-price',  # 真实的原价类名
                'span.ui-search-item__original-price',
                '.ui-search-item__price .ui-search-item__original-price',
                'del',                               # 删除线标签
                '.price-old', 
                '.price-original',
                '.ui-search-price__second-line del',
                '[class*="original-price"]', 
                '[class*="original"]', 
                '[class*="before"]',
                '.line-through',
                'span[style*="line-through"]'
            ]
            for selector in original_price_selectors:
                orig_elem = element.select_one(selector)
                if orig_elem:
                    orig_text = orig_elem.get_text(strip=True)
                    # 检查是否包含价格符号或数字
                    if orig_text and ('$' in orig_text or any(char.isdigit() for char in orig_text)):
                        original_price = orig_text
                        break
            
            # 商品链接（基于真实HTML结构）
            href = ""
            link_selectors = [
                'h3.ui-search-item__title a',           # 标题中的链接（真实结构）
                '.ui-search-item__title a',             # 标题链接
                'a[href*="articulo.mercadolibre.com.mx"]',  # MercadoLibre商品页面
                'a[href*="MLM-"]',                       # 包含MLM-商品ID的链接
                'a[href*="MLM"]',                        # 包含MLM的链接
                'a[href*="/p/"]',                        # 产品页面链接
                '.ui-search-result__content a',         # 内容区域的链接
                'a.ui-search-link',                      # 搜索链接
                'a[href*="mercadolibre.com.mx"]',        # MercadoLibre链接
                'a[href]'                                # 任何链接
            ]
            for selector in link_selectors:
                link_elem = element.select_one(selector)
                if link_elem:
                    href = link_elem.get('href', '')
                    if href:
                        # 处理相对URL
                        if href.startswith('/'):
                            href = 'https://articulo.mercadolibre.com.mx' + href
                        elif not href.startswith('http'):
                            href = 'https://articulo.mercadolibre.com.mx/' + href
                        
                        # 不清理跟踪参数，保持原有URL以确保正确跳转
                        # 只进行基本的URL验证
                        if (len(href) > 20 and 
                            ('MLM-' in href or 'articulo.mercadolibre.com.mx' in href)):
                            break
                            
                    href = ""  # 重置无效的href
            
            # 获取配送信息
            shipping_text = ""
            shipping_selectors = [
                '.ui-search-item__shipping',
                '.ui-search-item__shipping-text',
                '.shipping-info',
                '.delivery-info',
                '[class*="shipping"]',
                '[class*="delivery"]',
                '[class*="envio"]'
            ]
            for selector in shipping_selectors:
                shipping_elem = element.select_one(selector)
                if shipping_elem:
                    shipping_text = shipping_elem.get_text(strip=True)
                    if shipping_text:
                        break
            
            # 生成标准的产品文档格式
            current_time = datetime.now()
            
            product_data = {
                '商品ID': get_product_id(href),
                '创建时间': current_time.strftime("%Y-%m-%d %H:%M:%S"),
                '商品标题*': title_text if title_text else "未找到标题",
                '商品属性*': 'S',  # 单一款式商品
                '商品类型': '特价商品',  # 特价商品类型
                '商品副标题': '',
                '商品描述': title_text if title_text else "",
                '简短描述': shipping_text[:100] if shipping_text else "",
                '内部商品名': title_text if title_text else "",
                'SEO标题': title_text if title_text else "",
                'SEO描述': title_text[:160] if title_text else "",
                'SEO URL Handle': '',
                'SEO关键词': 'MercadoLibre,特价,优惠',
                '商品上架': 'true',
                '商品收税': 'false',
                '商品spu': '',
                '虚拟销量值': '0',
                '跟踪库存': 'false',
                '库存规则*': 'deny',
                '专辑名称': '',
                '标签': 'MercadoLibre,特价商品,导入商品',
                '供应商名称': 'MercadoLibre Mexico',
                '款式1': '',
                '款式2': '',
                '款式3': '',
                '商品售价*': current_price.replace('$', '').replace(',', '').replace('~~', '').strip() if current_price else "0",
                '商品原价': original_price.replace('$', '').replace(',', '').replace('~~', '').strip() if original_price else "",
                '商品SKU': '',
                '商品重量(kg)': '0.5',
                '商品条形码': '',
                '商品库存': '999',
                '商品图片*': image_url,
                '变体URL': href,
                '变体备注1': f'特价商品采集时间: {current_time.strftime("%Y-%m-%d %H:%M:%S")}',
                '变体备注2': f'来源: MercadoLibre Mexico 特价页面'
            }
            
            # 只添加有效的商品（必须有标题、价格和图片）
            clean_price = product_data['商品售价*']
            is_valid_product = (
                product_data['商品标题*'] != "未找到标题" and 
                len(product_data['商品标题*']) > 5 and           # 标题长度至少5个字符
                clean_price != "0" and                          # 价格不为0
                clean_price != "" and                           # 价格不为空
                clean_price.replace('.', '').isdigit() and      # 价格是数字
                product_data['商品图片*'] != "" and               # 有图片
                product_data['变体URL'] != "" and                # 有链接
                ('MLM' in product_data['变体URL'] or             # 确保是真正的商品链接
                 'articulo.mercadolibre' in product_data['变体URL'])
            )
            
            if is_valid_product:
                products.append(product_data)
                print(f"🎁 成功提取特价商品: {product_data['商品标题*'][:50]}... 价格: ${current_price}")
            else:
                # 详细的调试信息
                debug_info = []
                if not product_data['商品标题*'] or product_data['商品标题*'] == "未找到标题":
                    debug_info.append("无标题")
                elif len(product_data['商品标题*']) <= 5:
                    debug_info.append(f"标题过短({len(product_data['商品标题*'])})")
                if not current_price or current_price == "0":
                    debug_info.append("无价格")
                if not product_data['商品图片*']:
                    debug_info.append("无图片")
                if not product_data['变体URL'] or 'MLM' not in product_data['变体URL']:
                    debug_info.append("无效链接")
                
                print(f"⚠️ 跳过无效商品: {', '.join(debug_info)}")
                
        except Exception as e:
            print(f"提取特价商品失败: {e}")
            continue
    
    print(f"🎯 特价页面最终提取到 {len(products)} 个商品")
    return products

def extract_products(soup):
    """通用商品解析器（用于普通搜索页面）"""
    products = []
    
    print("📋 使用通用页面解析器")
    
    # 根据最新网站结构更新选择器
    selectors = [
        'li',  # 直接选择所有li元素
        '.ui-search-layout__item',
        '.ui-search-result',
        '.ui-search-results__item',
        '[data-testid="result-item"]'
    ]
    
    product_elements = []
    for selector in selectors:
        product_elements = soup.select(selector)
        if product_elements:
            print(f"📊 使用选择器: {selector}, 找到 {len(product_elements)} 个商品")
            # 过滤包含商品信息的元素
            filtered_elements = []
            for elem in product_elements:
                # 检查是否包含价格或标题信息
                if (elem.select_one('h2, h3') and 
                    (elem.select_one('[class*="price"]') or 
                     elem.select_one('[class*="money"]') or
                     elem.text.strip().count('$') > 0)):
                    filtered_elements.append(elem)
            
            if filtered_elements:
                product_elements = filtered_elements[:100]  # 限制100个
                print(f"✅ 过滤后找到 {len(product_elements)} 个有效商品")
                break
    
    if not product_elements:
        print("未找到商品元素，尝试调试...")
        # 调试信息
        all_elements = soup.find_all(['div', 'li', 'article'])
        print(f"页面总共有 {len(all_elements)} 个div/li/article元素")
        
        # 查找包含价格符号的元素
        price_elements = soup.find_all(string=lambda text: text and '$' in text)
        print(f"找到 {len(price_elements)} 个包含$符号的文本")
        
        if price_elements:
            for i, price_text in enumerate(price_elements[:5]):
                parent = price_text.parent
                print(f"价格文本 {i+1}: {price_text.strip()[:50]}, 父元素: {parent.name}, class: {parent.get('class')}")
    
    # 限制处理的商品数量为100个
    for element in product_elements[:100]:
        try:
            product_data = {}
            
            # 更新标题选择器
            title_selectors = [
                'h3',
                'h2', 
                'h3 a',
                'h2 a',
                '.ui-search-item__title',
                '.ui-search-item__title-label',
                '.ui-search-item__group__element a',
                'a[title]'
            ]
            title_elem = None
            for selector in title_selectors:
                title_elem = element.select_one(selector)
                if title_elem and title_elem.get_text(strip=True):
                    break
            
            title_text = ""
            if title_elem:
                title_text = title_elem.get_text(strip=True)
                # 如果标题是链接，也提取title属性
                if not title_text and title_elem.get('title'):
                    title_text = title_elem.get('title')
            
            # 获取商品图片
            image_url = ""
            img_elem = element.select_one('img')
            if img_elem:
                image_url = img_elem.get('src', '') or img_elem.get('data-src', '')
                
            # 更新价格选择器 - 获取当前价格和原价
            current_price = ""
            original_price = ""
            
            price_selectors = [
                '.andes-money-amount__fraction',
                '.andes-money-amount',
                '.price-tag-amount',
                '.ui-search-price__part',
                '[class*="money"]',
                '[class*="price"]'
            ]
            
            for selector in price_selectors:
                price_elem = element.select_one(selector)
                if price_elem:
                    current_price = price_elem.get_text(strip=True)
                    if current_price:
                        break
            
            # 如果还没找到价格，尝试查找包含$的文本
            if not current_price:
                price_texts = element.find_all(string=lambda text: text and '$' in text)
                if price_texts:
                    for pt in price_texts:
                        if pt.strip() and '$' in pt:
                            current_price = pt.strip()
                            break
            
            # 查找原价（通常有删除线或特定样式）
            original_price_selectors = ['del', '.price-old', '[class*="original"]', '[class*="before"]']
            for selector in original_price_selectors:
                orig_elem = element.select_one(selector)
                if orig_elem and '$' in orig_elem.get_text():
                    original_price = orig_elem.get_text(strip=True)
                    break
            
            # 获取商品链接
            link_elem = element.select_one('a[href]')
            href = ""
            if link_elem:
                href = link_elem.get('href', '')
                # 处理相对URL
                if href and not href.startswith('http'):
                    if href.startswith('/'):
                        href = 'https://mercadolibre.com.mx' + href
                    elif href.startswith('MLM'):
                        href = 'https://mercadolibre.com.mx/' + href
                # 清理跟踪参数
                if 'mclics' in href:
                    try:
                        import urllib.parse as urlparse
                        if '&target=' in href:
                            actual_url = href.split('&target=')[1]
                            href = urlparse.unquote(actual_url)
                    except:
                        pass
            
            # 获取配送信息
            shipping_text = ""
            shipping_selectors = [
                '.ui-search-item__shipping',
                '.ui-search-item__shipping-text',
                '[class*="shipping"]',
                '[class*="delivery"]'
            ]
            for selector in shipping_selectors:
                shipping_elem = element.select_one(selector)
                if shipping_elem:
                    shipping_text = shipping_elem.get_text(strip=True)
                    if shipping_text:
                        break
            
            # 生成标准的产品文档格式
            current_time = datetime.now()
            
            product_data = {
                '商品ID': get_product_id(href),
                '创建时间': current_time.strftime("%Y-%m-%d %H:%M:%S"),
                '商品标题*': title_text if title_text else "未找到标题",
                '商品属性*': 'S',  # 单一款式商品
                '商品类型': '电子产品',  # 默认类型
                '商品副标题': '',
                '商品描述': title_text if title_text else "",
                '简短描述': shipping_text,
                '内部商品名': title_text if title_text else "",
                'SEO标题': title_text if title_text else "",
                'SEO描述': title_text if title_text else "",
                'SEO URL Handle': '',
                'SEO关键词': '',
                '商品上架': 'true',
                '商品收税': 'false',
                '商品spu': '',
                '虚拟销量值': '0',
                '跟踪库存': 'false',
                '库存规则*': 'deny',
                '专辑名称': '',
                '标签': 'MercadoLibre,导入商品',
                '供应商名称': 'MercadoLibre',
                '款式1': '',
                '款式2': '',
                '款式3': '',
                '商品售价*': current_price.replace('$', '').replace(',', '') if current_price else "0",
                '商品原价': original_price.replace('$', '').replace(',', '') if original_price else "",
                '商品SKU': '',
                '商品重量(kg)': '0.5',
                '商品条形码': '',
                '商品库存': '999',
                '商品图片*': image_url,
                '变体URL': href,
                '变体备注1': f'采集时间: {current_time.strftime("%Y-%m-%d %H:%M:%S")}',
                '变体备注2': f'来源: MercadoLibre Mexico'
            }
            
            # 只添加有效的商品（必须有标题、价格和基本信息）
            clean_price = product_data['商品售价*']
            is_valid_product = (
                product_data['商品标题*'] != "未找到标题" and 
                len(product_data['商品标题*']) > 5 and           # 标题长度至少5个字符
                clean_price != "0" and                          # 价格不为0
                clean_price != ""                               # 价格不为空
            )
            
            if is_valid_product:
                products.append(product_data)
                print(f"📊 成功提取商品: {product_data['商品标题*'][:50]}...")
            else:
                print(f"⚠️ 跳过无效商品 (通用解析器): 标题长度={len(product_data['商品标题*']) if product_data['商品标题*'] != '未找到标题' else 0}, 价格={clean_price}")
                
        except Exception as e:
            print(f"提取单个产品失败: {e}")
            continue
    
    print(f"📋 通用解析器最终提取到 {len(products)} 个商品")
    return products

@app.get("/status")
async def get_status():
    global current_task
    if not current_task:
        return JSONResponse({"status": "idle", "message": "无任务"})
    
    # 创建一个可序列化的副本
    serializable_task = current_task.copy()
    if 'start_time' in serializable_task:
        serializable_task['start_time'] = serializable_task['start_time'].isoformat()
    
    return JSONResponse(serializable_task)

@app.get("/proxy-list")
async def get_proxy_list():
    global proxy_pool
    return JSONResponse({"proxies": proxy_pool, "count": len(proxy_pool)})

@app.post("/proxy-manage")
async def manage_proxy(request: ProxyManager):
    global proxy_pool
    action = request.action
    
    if action == 'add_bulk':
        proxies_text = request.proxies or ''
        new_proxies = [line.strip() for line in proxies_text.split('\n') if line.strip()]
        
        added_count = 0
        for proxy in new_proxies:
            if proxy not in proxy_pool:
                proxy_pool.append(proxy)
                added_count += 1
        
        return JSONResponse({"message": f"添加了 {added_count} 个代理", "total": len(proxy_pool)})
    
    elif action == 'remove':
        index = request.index
        if index is not None and 0 <= index < len(proxy_pool):
            removed = proxy_pool.pop(index)
            return JSONResponse({"message": f"删除代理: {removed}"})
        else:
            raise HTTPException(status_code=400, detail="索引无效")
    
    elif action == 'clear':
        proxy_pool.clear()
        return JSONResponse({"message": "已清空所有代理"})
    
    else:
        raise HTTPException(status_code=400, detail="未知操作")

@app.post("/test-url")
async def test_url(request: dict):
    """测试URL是否可以正常采集"""
    url = request.get('url', '')
    use_proxy = request.get('use_proxy', False)
    
    if not url:
        raise HTTPException(status_code=400, detail="URL不能为空")
    
    try:
        # 清理和检测URL类型
        clean_url_str = clean_url(url)
        url_type = detect_url_type(clean_url_str)
        
        # 使用相同的请求逻辑
        user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        
        headers = {
            'User-Agent': random.choice(user_agents),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8,en-US;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        
        proxies = None
        current_proxy = None
        
        if use_proxy and proxy_pool:
            original_proxy = random.choice(proxy_pool)
            current_proxy = parse_proxy_format(original_proxy)
            proxies = {
                'http': current_proxy,
                'https': current_proxy
            }
        
        # 创建session并禁用压缩
        session = requests.Session()
        if proxies:
            session.proxies.update(proxies)
        
        headers_copy = headers.copy()
        headers_copy['Accept-Encoding'] = 'identity'  # 禁用压缩
        
        response = session.get(clean_url_str, headers=headers_copy, timeout=15)
        
        if response.status_code == 200:
            # 处理编码
            try:
                response.encoding = response.apparent_encoding or 'utf-8'
                html_content = response.text
                soup = BeautifulSoup(html_content, 'html.parser')
            except UnicodeDecodeError:
                html_content = response.content.decode('utf-8', errors='ignore')
                soup = BeautifulSoup(html_content, 'html.parser')
            
            # 根据URL类型选择解析器
            if url_type == "ofertas":
                products = extract_ofertas_products(soup)
            else:
                products = extract_products(soup)
            
            return JSONResponse({
                "success": True,
                "status_code": response.status_code,
                "url_type": url_type,
                "products_found": len(products),
                "page_title": soup.find('title').get_text() if soup.find('title') else "无标题",
                "proxy_used": current_proxy if current_proxy else "直连",
                "message": f"✅ 测试成功！找到 {len(products)} 个{('特价' if url_type == 'ofertas' else '')}商品"
            })
        else:
            return JSONResponse({
                "success": False,
                "status_code": response.status_code,
                "message": f"HTTP错误: {response.status_code}"
            })
            
    except Exception as e:
        return JSONResponse({
            "success": False,
            "error": str(e),
            "message": f"测试失败: {str(e)}"
        })

@app.get("/proxy-test")
async def test_proxies():
    global proxy_pool
    
    if not proxy_pool:
        return JSONResponse({"working": 0, "total": 0, "message": "无代理可测试"})
    
    working_count = 0
    test_url = "http://httpbin.org/ip"
    
    # 测试前5个代理
    for i, original_proxy in enumerate(proxy_pool[:5]):
        try:
            # 转换代理格式
            standard_proxy = parse_proxy_format(original_proxy)
            proxies = {'http': standard_proxy, 'https': standard_proxy}
            
            print(f"测试代理 {i+1}: {standard_proxy}")
            response = requests.get(test_url, proxies=proxies, timeout=15)
            if response.status_code == 200:
                working_count += 1
                print(f"代理 {i+1} 测试成功")
            else:
                print(f"代理 {i+1} 响应状态: {response.status_code}")
        except Exception as e:
            print(f"代理 {i+1} 测试失败: {e}")
            continue
    
    return JSONResponse({
        "working": working_count,
        "total": len(proxy_pool),
        "tested": min(5, len(proxy_pool))
    })

@app.get("/download/{filename:path}")
async def download_file(filename: str):
    # 确保文件在data目录中
    if not filename.startswith('data/'):
        filename = f"data/{filename}"
    
    file_path = Path(filename)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    return FileResponse(
        path=file_path, 
        filename=file_path.name, 
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

# 初始化默认代理
@app.on_event("startup")
async def startup_event():
    global proxy_pool
    default_proxies = [line.strip() for line in DEFAULT_PROXY_LIST.split('\n') if line.strip()]
    proxy_pool.extend(default_proxies)
    print(f"🚀 初始化完成，加载了 {len(proxy_pool)} 个默认代理")

if __name__ == "__main__":
    print(f"🎯 启动MercadoLibre特价页面采集器")
    print(f"📍 环境: {RAILWAY_ENVIRONMENT}")
    print(f"🔗 端口: {PORT}")
    print(f"🆕 新功能: 支持特价页面(ofertas) + 限制100个商品")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
