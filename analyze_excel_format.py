#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析用户提供的Excel文件格式
"""

import pandas as pd
import openpyxl

def analyze_excel_format():
    """分析Excel文件的格式"""
    excel_path = '/workspace/user_input_files/products_20250805095144476.xlsx'
    
    print("=== 使用pandas分析Excel文件 ===")
    try:
        # 读取Excel文件
        df = pd.read_excel(excel_path, engine='openpyxl')
        
        print(f"总行数: {len(df)}")
        print(f"列数: {len(df.columns)}")
        print(f"列名: {list(df.columns)}")
        
        # 显示前几行数据
        print("\n=== 前5行数据 ===")
        for i, row in df.head().iterrows():
            print(f"第 {i+1} 行:")
            for col in df.columns:
                value = row[col]
                if pd.notna(value):
                    print(f"  {col}: {value}")
            print()
            
    except Exception as e:
        print(f"pandas读取出错: {e}")
    
    print("\n=== 使用openpyxl分析Excel文件 ===")
    try:
        # 使用openpyxl读取
        wb = openpyxl.load_workbook(excel_path)
        ws = wb.active
        
        print(f"总行数: {ws.max_row}")
        print(f"列数: {ws.max_column}")
        
        # 显示前几行数据
        print("\n=== 前5行原始数据 ===")
        for row_num in range(1, min(6, ws.max_row + 1)):
            print(f"第 {row_num} 行:")
            for col_num in range(1, min(10, ws.max_column + 1)):  # 只显示前10列
                cell = ws.cell(row=row_num, column=col_num)
                if cell.value is not None:
                    print(f"  列 {col_num}: {cell.value}")
            print()
            
        # 特别关注图片列
        print("\n=== 查找图片相关列 ===")
        for row_num in range(1, min(6, ws.max_row + 1)):
            for col_num in range(1, ws.max_column + 1):
                cell = ws.cell(row=row_num, column=col_num)
                if cell.value and ('图片' in str(cell.value) or 'image' in str(cell.value).lower()):
                    print(f"找到图片相关列: 第{row_num}行, 第{col_num}列: {cell.value}")
                    
        # 查找包含逗号的单元格（可能是多图片格式）
        print("\n=== 查找包含逗号的单元格 ===")
        for row_num in range(1, min(10, ws.max_row + 1)):
            for col_num in range(1, ws.max_column + 1):
                cell = ws.cell(row=row_num, column=col_num)
                if cell.value and ',' in str(cell.value) and 'http' in str(cell.value):
                    print(f"多图片格式示例: 第{row_num}行, 第{col_num}列: {cell.value}")
                    
    except Exception as e:
        print(f"openpyxl读取出错: {e}")

if __name__ == "__main__":
    analyze_excel_format()
