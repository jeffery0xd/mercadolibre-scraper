# MercadoLibre.com.mx 商品采集器

## 功能介绍

这是一个专门为 MercadoLibre.com.mx 设计的商品数据采集工具，支持：

✅ **单个商品采集** - 输入商品链接，采集该商品的详细信息  
✅ **类目批量采集** - 输入类目或搜索页链接，批量采集指定数量的商品  
✅ **智能反爬虫** - 内置多种反爬虫策略，提高采集成功率  
✅ **标准格式输出** - 按照指定的35字段Excel模板格式输出数据  
✅ **自动数据清洗** - 智能提取和格式化商品信息  

## 采集字段

采集器会提取以下35个字段的商品信息：

### 必填字段（标*）
- **商品标题*** - 商品的完整标题
- **商品属性*** - 商品的规格参数
- **库存规则*** - 库存管理规则
- **商品售价*** - 商品当前售价
- **商品图片*** - 商品主图片URL

### 其他重要字段
- 商品ID - 提取的MLM商品编号
- 创建时间 - 采集时间戳
- 商品描述 - 商品详细描述
- 商品原价 - 原价信息
- 商品SKU - 商品库存单位
- 商品重量 - 商品重量（kg）
- 商品条形码 - 商品条码
- 商品库存 - 当前库存数量
- SEO相关字段 - 标题、描述、关键词等
- 变体信息 - 款式、备注等

## 安装要求

### 系统要求
- Python 3.7+
- Chrome浏览器（用于Selenium）

### 依赖包
```bash
pip install selenium webdriver-manager beautifulsoup4 pandas openpyxl
```

## 使用方法

### 方法1：交互式运行（推荐）

```bash
python run_scraper.py
```

程序会引导您选择采集模式：
1. 输入采集模式（单个商品 或 批量类目）
2. 输入目标URL
3. 设置采集数量（批量模式）
4. 等待采集完成

### 方法2：命令行运行

```bash
# 采集单个商品
python run_scraper.py --url "https://www.mercadolibre.com.mx/laptop-hp-255-g10/p/MLM51633672" --headless

# 采集类目商品（指定数量）
python run_scraper.py --url "https://listado.mercadolibre.com.mx/laptop" --count 20 --headless

# 自定义输出文件名
python run_scraper.py --url "类目URL" --count 10 --output "my_products.xlsx"
```

### 方法3：Python脚本调用

```python
from mercadolibre_scraper import MercadoLibreScraper

# 初始化采集器
scraper = MercadoLibreScraper(headless=True)

# 采集单个商品
product_url = "https://www.mercadolibre.com.mx/laptop-hp-255-g10/p/MLM51633672"
scraper.scrape_single_product(product_url)

# 或采集类目商品
category_url = "https://listado.mercadolibre.com.mx/laptop"
scraper.scrape_category(category_url, max_products=10)

# 导出到Excel
excel_file = scraper.export_to_excel()
print(f"文件保存到: {excel_file}")

# 关闭浏览器
scraper.close()
```

## URL格式说明

### 商品详情页URL
适用于单个商品采集，URL格式：
```
https://www.mercadolibre.com.mx/[商品标题]/p/MLM[商品ID]
```

示例：
```
https://www.mercadolibre.com.mx/laptop-hp-255-g10-amd-ryzen-3-7320u/p/MLM51633672
```

### 类目/搜索页URL
适用于批量采集，URL格式：
```
https://listado.mercadolibre.com.mx/[类目或关键词]
```

示例：
```
https://listado.mercadolibre.com.mx/laptop
https://listado.mercadolibre.com.mx/celular
https://listado.mercadolibre.com.mx/televisores
```

## 输出文件

采集完成后会生成Excel文件，文件名格式：
```
mercadolibre_products_YYYYMMDD_HHMMSS.xlsx
```

文件包含35列数据，按照标准商品模板格式排列。

## 注意事项

### ⚠️ 重要提醒

1. **遵守网站条款** - 请确保采集行为符合MercadoLibre的使用条款
2. **合理使用频率** - 避免过于频繁的采集，建议采集间隔2-5秒
3. **网络稳定性** - 确保网络连接稳定，采集过程可能需要较长时间
4. **数据准确性** - 商品信息可能随时变化，采集到的数据仅代表采集时的状态

### 🔧 故障排除

**问题1：无法找到Chrome浏览器**
```
解决方案：安装Chrome浏览器，或设置Chrome可执行文件路径
```

**问题2：采集失败或数据不完整**
```
解决方案：
1. 检查网络连接
2. 尝试减少采集数量
3. 使用代理IP（如果需要）
4. 增加延迟时间
```

**问题3：被网站封禁**
```
解决方案：
1. 更换IP地址
2. 增加采集间隔时间
3. 使用高质量代理IP
```

### 🚀 性能优化

- **无头模式**：使用 `--headless` 参数可提高采集速度
- **批量采集**：一次采集多个商品比多次单个采集更高效
- **合理数量**：建议单次采集不超过100个商品

## 技术架构

### 核心技术栈
- **Selenium** - 浏览器自动化，应对JavaScript渲染
- **BeautifulSoup** - HTML解析和数据提取
- **Pandas** - 数据处理和Excel导出
- **ChromeDriver** - Chrome浏览器驱动

### 反爬虫策略
1. 真实浏览器模拟（Selenium）
2. 随机User-Agent轮换
3. 人类行为模拟（随机延迟、滚动）
4. 代理IP支持（可扩展）

## 更新日志

### v1.0.0 (2025-01-01)
- ✅ 初始版本发布
- ✅ 支持单个商品和批量类目采集
- ✅ 35字段Excel模板输出
- ✅ 基础反爬虫功能
- ✅ 交互式和命令行界面

## 许可证

本项目仅供学习和研究使用，请遵守相关法律法规和网站使用条款。

## 联系方式

如有问题或建议，请联系开发者。

---

**MiniMax Agent** - 专业的AI数据采集解决方案
