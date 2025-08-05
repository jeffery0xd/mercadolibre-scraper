#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试增强版MercadoLibre采集器
特别测试图片懒加载和ofertas页面采集
"""

import sys
import os
sys.path.append('/workspace')

from mercadolibre_scraper import MercadoLibreScraper
import logging

# 配置详细日志
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/workspace/test_scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def test_phone_category():
    """测试手机类目采集"""
    logger.info("=== 开始测试手机类目采集 ===")
    
    scraper = MercadoLibreScraper(headless=False)  # 使用有头模式便于调试
    
    try:
        # 测试URL - 用户反馈有问题的URL
        test_url = "https://listado.mercadolibre.com.mx/phone#D[A:phone]"
        
        logger.info(f"测试URL: {test_url}")
        
        # 采集3个商品进行测试
        products = scraper.scrape_category(test_url, max_products=3)
        
        if products:
            logger.info(f"✅ 成功采集到 {len(products)} 个商品")
            
            # 检查图片字段
            for i, product in enumerate(products, 1):
                logger.info(f"\n--- 商品 {i} ---")
                logger.info(f"标题: {product.get('商品标题*', 'N/A')}")
                logger.info(f"价格: {product.get('商品售价*', 'N/A')}")
                
                images = product.get('商品图片*', [])
                if isinstance(images, list):
                    logger.info(f"图片数量: {len(images)}")
                    for j, img_url in enumerate(images[:3], 1):
                        if img_url.startswith('data:image/'):
                            logger.warning(f"❌ 图片 {j} 仍是base64占位符: {img_url[:100]}...")
                        else:
                            logger.info(f"✅ 图片 {j}: {img_url[:100]}...")
                else:
                    logger.info(f"图片数据: {images}")
            
            # 导出Excel测试
            excel_file = scraper.export_to_excel("test_phone_products.xlsx")
            if excel_file:
                logger.info(f"✅ Excel文件已生成: {excel_file}")
                
                # 验证Excel格式
                verify_excel_format(excel_file)
            
        else:
            logger.error("❌ 未采集到任何商品")
            
    except Exception as e:
        logger.error(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        scraper.close()

def test_ofertas_page():
    """测试ofertas页面采集"""
    logger.info("\n=== 开始测试Ofertas页面采集 ===")
    
    scraper = MercadoLibreScraper(headless=False)
    
    try:
        # 测试ofertas URL
        ofertas_url = "https://www.mercadolibre.com.mx/ofertas?container_id=MLM779363-1#filter_applied=container_id&filter_position=1&is_recommended_domain=false&origin=scut"
        
        logger.info(f"测试Ofertas URL: {ofertas_url}")
        
        # 采集3个商品进行测试
        products = scraper.scrape_category(ofertas_url, max_products=3)
        
        if products:
            logger.info(f"✅ Ofertas页面成功采集到 {len(products)} 个商品")
            
            for i, product in enumerate(products, 1):
                logger.info(f"\n--- Ofertas商品 {i} ---")
                logger.info(f"标题: {product.get('商品标题*', 'N/A')}")
                logger.info(f"价格: {product.get('商品售价*', 'N/A')}")
                logger.info(f"URL: {product.get('变体URL', 'N/A')}")
                
        else:
            logger.error("❌ Ofertas页面未采集到任何商品")
            
    except Exception as e:
        logger.error(f"❌ Ofertas测试失败: {e}")
    finally:
        scraper.close()

def verify_excel_format(excel_file):
    """验证Excel格式是否正确"""
    try:
        import openpyxl
        
        logger.info(f"🔍 验证Excel格式: {excel_file}")
        
        wb = openpyxl.load_workbook(excel_file)
        ws = wb.active
        
        # 检查第二行是否存在（字段说明行）
        second_row_value = ws.cell(row=2, column=1).value
        if second_row_value and "此行导入时不可删除" in str(second_row_value):
            logger.info("✅ 第二行字段说明正确保留")
        else:
            logger.warning("⚠️ 第二行字段说明可能有问题")
        
        # 检查图片字段格式
        image_col = 32  # 商品图片*列
        for row in range(3, min(6, ws.max_row + 1)):
            cell_value = ws.cell(row=row, column=image_col).value
            if cell_value:
                if ',' in str(cell_value) and not cell_value.startswith('data:image/'):
                    logger.info(f"✅ 第{row}行图片格式正确: {str(cell_value)[:100]}...")
                elif cell_value.startswith('data:image/'):
                    logger.warning(f"❌ 第{row}行仍有base64占位图片")
                else:
                    logger.info(f"ℹ️ 第{row}行单图片格式: {str(cell_value)[:100]}...")
                    
    except Exception as e:
        logger.error(f"Excel格式验证失败: {e}")

def test_single_product():
    """测试单个商品采集"""
    logger.info("\n=== 开始测试单个商品采集 ===")
    
    scraper = MercadoLibreScraper(headless=False)
    
    try:
        # 测试单个商品URL
        product_url = "https://www.mercadolibre.com.mx/iphone-15-pro-max-256-gb-titanio-natural/p/MLM1834450763"
        
        logger.info(f"测试单品URL: {product_url}")
        
        product_data = scraper.scrape_single_product(product_url)
        
        if product_data:
            logger.info("✅ 单品采集成功")
            logger.info(f"标题: {product_data.get('商品标题*', 'N/A')}")
            logger.info(f"价格: {product_data.get('商品售价*', 'N/A')}")
            
            images = product_data.get('商品图片*', [])
            if isinstance(images, list):
                logger.info(f"图片数量: {len(images)}")
                for i, img_url in enumerate(images[:3], 1):
                    if img_url.startswith('data:image/'):
                        logger.warning(f"❌ 图片 {i} 仍是base64占位符")
                    else:
                        logger.info(f"✅ 图片 {i}: {img_url[:100]}...")
        else:
            logger.error("❌ 单品采集失败")
            
    except Exception as e:
        logger.error(f"❌ 单品测试失败: {e}")
    finally:
        scraper.close()

if __name__ == "__main__":
    print("🚀 开始测试增强版MercadoLibre采集器...")
    
    # 1. 测试手机类目（用户报告有问题的URL）
    test_phone_category()
    
    # 2. 测试ofertas页面
    test_ofertas_page()
    
    # 3. 测试单个商品采集
    test_single_product()
    
    print("\n🎯 所有测试完成！请查看日志了解详细结果。")
