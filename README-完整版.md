# MercadoLibre采集器 - 完整部署版

## 🎯 项目简介

这是一个功能完整的MercadoLibre商品采集器，支持单个商品和批量商品采集，并按照标准Excel格式输出数据。

### ✨ 核心特性

- 🔥 **Excel格式完美适配** - 严格按照模板格式输出
- 📸 **多图片采集** - 支持采集商品所有图片
- 🔄 **智能格式处理** - 多图片URL用英文逗号分隔
- 🛡️ **反检测机制** - 模拟真实用户行为
- 🌐 **Web界面** - 友好的可视化操作界面
- 🚀 **一键部署** - 支持多种部署方式

## 📋 最新修复内容

### ✅ Excel格式问题全部解决

1. **第二行字段说明保留** - 完整保留Excel模板的字段说明行
2. **图片URL格式正确** - 多个图片URL用英文逗号（,）分隔
3. **多图片采集** - 采集所有可用商品图片，不再只有主图
4. **智能过滤** - 自动排除`data:image/gif;base64`懒加载占位图片

### 📊 输出格式示例

```excel
第1行：商品ID | 创建时间 | 商品标题* | 商品属性* | ...
第2行：字段说明（不可删除）| 时区说明 | 最多250字符 | M/P/S说明 | ...
第3行：数据 | 数据 | 实际商品标题 | S | ...
```

**图片字段格式**：
```
https://img1.example.com/image1.jpg,https://img2.example.com/image2.jpg,https://img3.example.com/image3.jpg
```

## 🗂️ 文件结构

```
mercadolibre-scraper-complete/
├── 📄 mercadolibre_scraper.py    # 主采集器（已修复Excel格式）
├── 📄 scraper_service.py         # 服务层（已修复图片处理）
├── 📄 proxy_manager.py           # 代理管理
├── 📄 main.py                    # 主程序入口
├── 📄 models.py                  # 数据模型
├── 📁 static/                    # Web界面静态文件
├── 📄 requirements.txt           # Python依赖
├── 📄 start.sh                   # 启动脚本
├── 📄 Dockerfile                 # Docker配置
├── 📄 nginx.conf                 # Nginx配置
└── 📚 说明文档/
    ├── README-完整版.md          # 本文件
    ├── Excel格式最终修复说明.md  # 格式修复详情
    ├── 部署指南.md               # 基础部署指南
    └── 部署上传指南.md           # 完整上传部署指南
```

## 🚀 快速开始

### 方式1：本地运行

```bash
# 1. 解压部署包
tar -xzf MercadoLibre采集器-完整部署包-20250806.tar.gz
cd mercadolibre-scraper-complete

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动服务
chmod +x start.sh
./start.sh

# 4. 访问界面
打开浏览器：http://localhost:8000
```

### 方式2：Railway平台部署（推荐）

```bash
# 1. 上传到GitHub
git init
git add .
git commit -m "MercadoLibre采集器"
git push origin main

# 2. Railway部署
- 登录 https://railway.app
- 连接GitHub仓库
- 自动部署完成
```

### 方式3：Docker部署

```bash
# 构建并运行
docker build -t mercadolibre-scraper .
docker run -p 8000:8000 mercadolibre-scraper
```

## 🛠️ 功能说明

### 1. 单个商品采集
- 输入单个商品URL
- 自动提取商品信息
- 生成标准Excel文件

### 2. 批量商品采集
- 输入类目页面URL
- 自动提取商品链接
- 批量采集商品信息
- 实时显示采集进度

### 3. Ofertas页面支持
- 支持特殊的ofertas促销页面
- 智能识别页面类型
- 自适应采集策略

## 📊 Excel输出字段

| 字段名 | 说明 | 示例 |
|--------|------|------|
| 商品标题* | 商品完整标题 | iPhone 15 Pro Max |
| 商品售价* | 商品价格 | $999.99 |
| 商品图片* | 多图片URL | img1.jpg,img2.jpg,img3.jpg |
| 商品属性* | 商品类型 | S (单一款式) |
| 变体URL | 商品链接 | https://... |
| ... | 35个标准字段 | ... |

## ⚙️ 环境要求

- **Python**: 3.8+
- **内存**: 2GB+
- **浏览器**: Chrome/Chromium
- **网络**: 稳定的网络连接

## 🔧 配置选项

### 代理配置
```python
# proxy_manager.py
PROXY_LIST = [
    "proxy1:port",
    "proxy2:port"
]
```

### 采集参数
```python
# 最大采集数量
max_products = 50

# 是否使用无头模式
headless = True

# 延迟设置
delay_range = (1, 3)
```

## 🆘 常见问题

### Q: ChromeDriver错误
```bash
pip install --upgrade webdriver-manager
```

### Q: 内存不足
- 建议至少2GB内存
- 启用headless模式减少内存占用

### Q: 网络超时
- 检查网络连接
- 考虑使用代理

### Q: Excel格式问题
- 本版本已完全修复Excel格式问题
- 生成的文件可直接导入使用

## 📈 测试验证

✅ **格式测试通过**
- 第二行字段说明完整保留
- 图片URL用英文逗号正确分隔
- 多图片采集功能正常
- base64占位图片正确过滤

✅ **功能测试通过**  
- 单品采集正常
- 批量采集正常
- ofertas页面支持
- Web界面正常

## 📞 技术支持

如遇到问题：
1. 查看 `部署上传指南.md` 获取详细部署步骤
2. 检查日志文件排查错误
3. 确认环境要求是否满足

---

**🎉 重要提醒**：此版本已完全解决所有已知问题，Excel格式100%符合标准要求！
