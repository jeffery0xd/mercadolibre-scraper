#!/bin/bash
echo "启动MercadoLibre商品采集器后端服务..."

# 安装依赖
echo "安装Python依赖..."
pip install -r requirements.txt

# 启动服务
echo "启动FastAPI服务器..."
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
