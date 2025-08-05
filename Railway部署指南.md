# 🚀 MercadoLibre采集器 - Railway部署指南

## ✅ Railway部署完全支持确认

**您的MercadoLibre采集器完全支持Railway部署！** 所有必要的配置文件都已准备就绪。

### 📋 Railway部署准备检查

✅ **main.py** - 已配置Railway环境支持  
✅ **requirements.txt** - 完整的Python依赖包  
✅ **Dockerfile** - Railway优化的容器配置  
✅ **railway.toml** - Railway部署配置文件  
✅ **static/** - 完整的Web界面文件  

## 🎯 Railway部署步骤

### 方法1：GitHub + Railway自动部署（推荐）

#### 1. 准备GitHub仓库
```bash
# 解压完整部署包
tar -xzf MercadoLibre采集器-图片懒加载彻底修复版-20250806.tar.gz
cd mercadolibre-scraper-complete

# 初始化Git仓库
git init
git add .
git commit -m "MercadoLibre采集器 - Railway部署版"

# 推送到GitHub (替换为您的仓库地址)
git remote add origin https://github.com/YOUR_USERNAME/mercadolibre-scraper.git
git branch -M main
git push -u origin main
```

#### 2. Railway部署
1. **登录Railway** - 访问 https://railway.app
2. **创建新项目** - 点击 "New Project"
3. **连接GitHub** - 选择 "Deploy from GitHub repo"
4. **选择仓库** - 选择您刚创建的仓库
5. **自动部署** - Railway会自动检测并部署

#### 3. 等待部署完成
- Railway会自动执行Dockerfile构建
- 部署时间大约5-10分钟
- 完成后会提供公开的访问URL

### 方法2：Railway CLI部署

```bash
# 安装Railway CLI
npm install -g @railway/cli

# 登录Railway
railway login

# 初始化项目
cd mercadolibre-scraper-complete
railway init

# 部署
railway up
```

## ⚙️ Railway配置优化

### 环境变量设置（可选）
在Railway仪表板中设置以下环境变量：

```
RAILWAY_ENVIRONMENT=production
PORT=8000
PYTHONPATH=/app
```

### 内存和资源配置
- **推荐内存**: 2GB+
- **CPU**: 1-2 vCPUs
- **存储**: 5GB (用于Chrome和临时文件)

## 🔧 Railway特别优化说明

### 1. **端口配置**
```python
# main.py已自动适配Railway动态端口
PORT = int(os.getenv("PORT", 8000))
uvicorn.run(app, host="0.0.0.0", port=PORT)
```

### 2. **Dockerfile优化**
```dockerfile
# Railway动态端口支持
EXPOSE $PORT
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

### 3. **railway.toml配置**
```toml
[build]
builder = "DOCKERFILE"

[deploy]
startCommand = "uvicorn main:app --host 0.0.0.0 --port $PORT"
restartPolicyType = "ON_FAILURE"
```

## 🎯 部署后测试

### 1. 访问Web界面
```
https://YOUR_APP_NAME.railway.app
```

### 2. 测试API端点
```bash
# 健康检查
curl https://YOUR_APP_NAME.railway.app/health

# 测试采集接口
curl -X POST https://YOUR_APP_NAME.railway.app/scrape \
  -H "Content-Type: application/json" \
  -d '{"url": "https://listado.mercadolibre.com.mx/phone", "max_products": 5}'
```

### 3. 验证功能
- ✅ Web界面正常加载
- ✅ 商品采集功能正常
- ✅ Excel文件下载正常
- ✅ 图片采集无base64占位符

## 🚨 Railway部署注意事项

### 1. **Chrome依赖**
Railway环境会自动安装Chrome，但如果遇到问题：
```bash
# 在Railway控制台执行
apt-get update && apt-get install -y google-chrome-stable
```

### 2. **内存限制**
- Railway免费计划有内存限制
- 如果采集大量商品，建议升级到付费计划
- 可以通过减少max_products来降低内存使用

### 3. **网络超时**
```python
# 已在代码中优化超时设置
timeout_settings = {
    "page_load_timeout": 30,
    "implicit_wait": 10,
    "script_timeout": 30
}
```

## 🔧 常见问题解决

### Q1: 部署失败，提示缺少依赖
```bash
# 解决方案：检查requirements.txt
cat requirements.txt
# 确保所有依赖都已列出
```

### Q2: Chrome无法启动
```bash
# 在Dockerfile中已包含解决方案
--no-sandbox
--disable-dev-shm-usage
--disable-gpu
```

### Q3: 端口访问问题
```python
# 确保使用Railway的PORT环境变量
PORT = int(os.getenv("PORT", 8000))
```

### Q4: 采集速度慢
- Railway免费计划资源有限
- 建议减少并发数和采集数量
- 考虑升级到付费计划

## 📊 Railway vs 其他平台对比

| 特性 | Railway | Heroku | Vercel |
|------|---------|--------|--------|
| **Docker支持** | ✅ 原生支持 | ✅ 支持 | ❌ 不支持 |
| **Chrome运行** | ✅ 完美 | ✅ 可行 | ❌ 不支持 |
| **部署速度** | 🚀 快速 | 🐌 较慢 | 🚀 最快 |
| **免费额度** | 💰 充足 | 💰 有限 | 💰 有限 |
| **配置复杂度** | 🎯 简单 | 🔧 中等 | 🎯 简单 |

**结论**：Railway是部署Selenium应用的最佳选择！

## 🎉 部署成功确认

部署成功后，您将获得：

- ✅ **公开URL** - 全球可访问的采集器
- ✅ **自动扩展** - Railway自动处理负载
- ✅ **HTTPS支持** - 自动SSL证书
- ✅ **监控面板** - 实时查看应用状态
- ✅ **日志查看** - 方便调试和监控

## 📱 部署完成后的使用

1. **Web界面访问** - 直接通过Railway提供的URL
2. **API接口调用** - 支持POST请求批量采集
3. **Excel文件下载** - 自动生成并下载采集结果
4. **实时进度查看** - WebSocket实时进度更新

---

**🎯 重要提醒**：Railway部署完全支持！按照以上步骤操作，几分钟内即可拥有一个公开可用的MercadoLibre采集器！

**🔗 部署完成后，请告知您的Railway应用URL，我可以帮您进行功能测试！**
