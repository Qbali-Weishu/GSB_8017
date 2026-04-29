#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证生成的PDF文件
"""

from PyPDF2 import PdfReader
from pathlib import Path


def verify_pdf(pdf_path: str) -> dict:
    """
    验证PDF文件信息
    
    Args:
        pdf_path: PDF文件路径
        
    Returns:
        包含文件信息的字典
    """
    try:
        reader = PdfReader(pdf_path)
        num_pages = len(reader.pages)
        
        first_page = reader.pages[0]
        page_width = float(first_page.mediabox.width)
        page_height = float(first_page.mediabox.height)
        
        return {
            'path': pdf_path,
            'exists': True,
            'num_pages': num_pages,
            'page_width': page_width,
            'page_height': page_height,
            'error': None
        }
    except Exception as e:
        return {
            'path': pdf_path,
            'exists': False,
            'num_pages': 0,
            'page_width': 0,
            'page_height': 0,
            'error': str(e)
        }


def main():
    output_dirs = [
        'output_text_center',
        'output_text_tile',
        'output_image_center',
        'output_image_tile',
        'test_pdfs'
    ]
    
    base_path = Path('/Volumes/Data/PROJECT/GSB/26_4_29/8017')
    
    print("=" * 80)
    print("PDF文件验证报告")
    print("=" * 80)
    
    all_valid = True
    
    for output_dir in output_dirs:
        dir_path = base_path / output_dir
        
        if not dir_path.exists():
            print(f"\n❌ 目录不存在: {output_dir}")
            all_valid = False
            continue
        
        pdf_files = list(dir_path.glob('*.pdf')) + list(dir_path.glob('*.PDF'))
        
        print(f"\n📁 目录: {output_dir}")
        print(f"   发现 {len(pdf_files)} 个PDF文件")
        
        if len(pdf_files) != 3 and 'test' in output_dir:
            print(f"   ⚠️  期望3个PDF文件，实际找到 {len(pdf_files)} 个")
            all_valid = False
        
        for pdf_file in pdf_files:
            info = verify_pdf(str(pdf_file))
            
            if info['error']:
                print(f"   ❌ {pdf_file.name}: 错误 - {info['error']}")
                all_valid = False
            else:
                if info['num_pages'] == 3:
                    print(f"   ✅ {pdf_file.name}: {info['num_pages']} 页, 尺寸: {info['page_width']:.0f}x{info['page_height']:.0f}")
                else:
                    print(f"   ⚠️  {pdf_file.name}: 期望3页，实际 {info['num_pages']} 页")
                    all_valid = False
    
    print("\n" + "=" * 80)
    if all_valid:
        print("✅ 所有PDF文件验证通过！")
    else:
        print("❌ 部分PDF文件存在问题")
    print("=" * 80)


if __name__ == '__main__':
    main()
