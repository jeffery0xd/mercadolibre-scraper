#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试修复后的Excel格式生成
"""

import sys
import os
sys.path.append('/workspace')

from mercadolibre_scraper import MercadoLibreScraper
import openpyxl

def test_excel_format():
    """测试Excel格式是否符合要求"""
    
    # 创建测试数据
    test_data = [
        {
            '商品标题*': '测试商品1',
            '商品属性*': 'S',
            '商品售价*': '299.99',
            '库存规则*': 'Title',
            '商品图片*': [  # 多张图片的列表
                'https://example.com/image1.jpg',
                'https://example.com/image2.jpg',
                'https://example.com/image3.jpg'
            ],
            '变体URL': 'https://example.com/product1'
        },
        {
            '商品标题*': '测试商品2',
            '商品属性*': 'S',
            '商品售价*': '199.99',
            '库存规则*': 'Title',
            '商品图片*': [  # 包含base64占位图片
                'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7',
                'https://example.com/real-image.jpg'
            ],
            '变体URL': 'https://example.com/product2'
        }
    ]
    
    # 创建采集器实例
    scraper = MercadoLibreScraper()
    scraper.product_data = test_data
    
    # 生成Excel文件
    test_filename = 'test_format_output.xlsx'
    output_path = scraper.export_to_excel(test_filename)
    
    print(f"✅ Excel文件已生成: {output_path}")
    
    # 验证Excel格式
    wb = openpyxl.load_workbook(output_path)
    ws = wb.active
    
    print("\n=== 验证Excel格式 ===")
    
    # 检查第一行（标题行）
    print("第1行（标题行）:")
    for col in range(1, min(6, ws.max_column + 1)):
        cell_value = ws.cell(row=1, column=col).value
        print(f"  列{col}: {cell_value}")
    
    # 检查第二行（字段说明行）
    print("\n第2行（字段说明行 - 不可删除）:")
    for col in range(1, min(6, ws.max_column + 1)):
        cell_value = ws.cell(row=2, column=col).value
        if cell_value:
            print(f"  列{col}: {cell_value[:50]}...")
    
    # 检查数据行中的图片字段
    print("\n第3行（第一个商品数据）:")
    for col in range(1, min(6, ws.max_column + 1)):
        cell_value = ws.cell(row=3, column=col).value
        if cell_value:
            print(f"  列{col}: {cell_value}")
    
    # 特别检查图片字段（第32列）
    print("\n=== 图片字段格式验证 ===")
    image_col = 32  # 商品图片*列
    for row in range(3, min(6, ws.max_row + 1)):
        cell_value = ws.cell(row=row, column=image_col).value
        if cell_value:
            print(f"第{row}行图片字段: {cell_value}")
            # 检查是否用逗号分隔
            if ',' in str(cell_value):
                print(f"  ✅ 多图片格式正确：用英文逗号分隔")
                image_urls = str(cell_value).split(',')
                print(f"  图片数量: {len(image_urls)}")
                for i, url in enumerate(image_urls, 1):
                    print(f"    {i}. {url.strip()}")
            else:
                print(f"  ℹ️ 单图片格式")
    
    print(f"\n✅ 格式验证完成！Excel文件保存在: {output_path}")
    return output_path

if __name__ == "__main__":
    test_excel_format()
