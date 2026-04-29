#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证生成的PDF文件 - 检查水印是否真正添加
"""

import os
import io
from PyPDF2 import PdfReader, PdfWriter
from pathlib import Path
from typing import Optional


def get_pdf_info(pdf_path: str) -> dict:
    """
    获取PDF文件的详细信息
    
    Args:
        pdf_path: PDF文件路径
        
    Returns:
        包含文件信息的字典
    """
    try:
        file_size = os.path.getsize(pdf_path)
        
        reader = PdfReader(pdf_path)
        num_pages = len(reader.pages)
        
        first_page = reader.pages[0]
        page_width = float(first_page.mediabox.width)
        page_height = float(first_page.mediabox.height)
        
        page_sample_info = []
        sample_pages = min(3, num_pages)
        for i in range(sample_pages):
            page = reader.pages[i]
            
            content_length = 0
            if '/Contents' in page:
                contents = page['/Contents']
                if isinstance(contents, list):
                    for c in contents:
                        content_length += len(c.get_object().get_data())
                else:
                    content_length = len(contents.get_object().get_data())
            
            resources = page.get('/Resources', {})
            has_xobject = '/XObject' in resources
            has_extgstate = '/ExtGState' in resources
            
            page_sample_info.append({
                'page_num': i + 1,
                'content_length': content_length,
                'has_xobject': has_xobject,
                'has_extgstate': has_extgstate
            })
        
        return {
            'path': pdf_path,
            'exists': True,
            'file_size': file_size,
            'num_pages': num_pages,
            'page_width': page_width,
            'page_height': page_height,
            'page_samples': page_sample_info,
            'error': None
        }
    except Exception as e:
        return {
            'path': pdf_path,
            'exists': False,
            'file_size': 0,
            'num_pages': 0,
            'page_width': 0,
            'page_height': 0,
            'page_samples': [],
            'error': str(e)
        }


def compare_pdfs(original_path: str, watermarked_path: str) -> dict:
    """
    比较原始PDF和带水印PDF，检测水印是否添加
    
    Args:
        original_path: 原始PDF路径
        watermarked_path: 带水印PDF路径
        
    Returns:
        比较结果
    """
    original_info = get_pdf_info(original_path)
    watermarked_info = get_pdf_info(watermarked_path)
    
    if original_info['error'] or watermarked_info['error']:
        return {
            'success': False,
            'error': f"读取错误: 原始={original_info['error']}, 带水印={watermarked_info['error']}"
        }
    
    size_diff = watermarked_info['file_size'] - original_info['file_size']
    size_ratio = watermarked_info['file_size'] / original_info['file_size'] if original_info['file_size'] > 0 else 0
    
    watermark_indicators = []
    
    if size_diff > 1000:
        watermark_indicators.append(('文件大小增加', f"+{size_diff} 字节", '✅'))
    else:
        watermark_indicators.append(('文件大小变化', f"{size_diff} 字节", '⚠️'))
    
    if size_ratio > 1.05:
        watermark_indicators.append(('文件大小比例', f"{size_ratio:.2f}x", '✅'))
    else:
        watermark_indicators.append(('文件大小比例', f"{size_ratio:.2f}x", '⚠️'))
    
    for orig_sample, wm_sample in zip(original_info['page_samples'], watermarked_info['page_samples']):
        page_num = orig_sample['page_num']
        
        content_diff = wm_sample['content_length'] - orig_sample['content_length']
        if content_diff > 500:
            watermark_indicators.append((f"第{page_num}页内容长度", f"+{content_diff} 字节", '✅'))
        
        if wm_sample['has_extgstate'] and not orig_sample['has_extgstate']:
            watermark_indicators.append((f"第{page_num}页透明度状态", "检测到ExtGState(透明度)", '✅'))
        
        if wm_sample['has_xobject'] and not orig_sample['has_xobject']:
            watermark_indicators.append((f"第{page_num}页图形对象", "检测到XObject", '✅'))
    
    positive_indicators = [i for i in watermark_indicators if i[2] == '✅']
    warning_indicators = [i for i in watermark_indicators if i[2] == '⚠️']
    
    confidence = len(positive_indicators) / max(len(watermark_indicators), 1)
    
    return {
        'success': True,
        'original': original_info,
        'watermarked': watermarked_info,
        'size_diff': size_diff,
        'size_ratio': size_ratio,
        'indicators': watermark_indicators,
        'positive_count': len(positive_indicators),
        'warning_count': len(warning_indicators),
        'confidence': confidence,
        'likely_has_watermark': confidence > 0.5 or size_ratio > 1.05
    }


def find_watermarked_pdf(original_name: str, output_dir: Path) -> Optional[Path]:
    """
    在输出目录中查找对应的带水印PDF文件
    
    Args:
        original_name: 原始文件名
        output_dir: 输出目录
        
    Returns:
        找到的文件路径或None
    """
    pdf_files = list(output_dir.glob('*.pdf')) + list(output_dir.glob('*.PDF'))
    
    for pdf_file in pdf_files:
        if original_name in pdf_file.name:
            return pdf_file
    
    for pdf_file in pdf_files:
        base_original = Path(original_name).stem
        base_candidate = pdf_file.stem.replace('watermarked_', '').replace('水印版_', '').replace('平铺_', '').replace('页眉_', '').replace('图片平铺_', '')
        if base_original == base_candidate:
            return pdf_file
    
    return None


def main():
    base_path = Path('/Volumes/Data/PROJECT/GSB/26_4_29/8017')
    original_dir = base_path / 'test_pdfs'
    
    output_configs = [
        ('output_v2_text_center', '文本水印 - 居中 (自定义前缀)'),
        ('output_v2_text_tile', '文本水印 - 平铺 (自定义缩放/间距)'),
        ('output_v2_image_header', '图片水印 - 页眉 (带旋转)'),
        ('output_v2_image_tile', '图片水印 - 平铺 (自定义缩放/间距)'),
    ]
    
    print("=" * 80)
    print("PDF水印验证报告")
    print("=" * 80)
    
    original_pdfs = list(original_dir.glob('*.pdf')) + list(original_dir.glob('*.PDF'))
    if not original_pdfs:
        print(f"\n❌ 未找到原始PDF文件在: {original_dir}")
        return
    
    all_passed = True
    
    for output_dir, description in output_configs:
        output_path = base_path / output_dir
        
        print(f"\n{'━' * 80}")
        print(f"📁 验证: {description}")
        print(f"   目录: {output_dir}")
        print(f"{'━' * 80}")
        
        if not output_path.exists():
            print(f"   ❌ 目录不存在")
            all_passed = False
            continue
        
        for original_pdf in original_pdfs:
            watermarked_pdf = find_watermarked_pdf(original_pdf.name, output_path)
            
            if watermarked_pdf is None or not watermarked_pdf.exists():
                print(f"\n   ❌ {original_pdf.name}: 未找到对应的输出文件")
                all_passed = False
                continue
            
            result = compare_pdfs(str(original_pdf), str(watermarked_pdf))
            
            if not result['success']:
                print(f"\n   ❌ {original_pdf.name}: {result['error']}")
                all_passed = False
                continue
            
            print(f"\n   📄 {original_pdf.name}")
            print(f"      原始大小: {result['original']['file_size']:,} 字节")
            print(f"      水印大小: {result['watermarked']['file_size']:,} 字节")
            print(f"      大小变化: {'+' if result['size_diff'] > 0 else ''}{result['size_diff']:,} 字节 ({result['size_ratio']:.2f}x)")
            print(f"      总页数: {result['watermarked']['num_pages']} 页")
            
            print(f"\n      水印检测指标:")
            for indicator in result['indicators'][:5]:
                name, value, status = indicator
                print(f"      {status} {name}: {value}")
            
            if result['likely_has_watermark']:
                print(f"\n      ✅ 高度可能已添加水印 (置信度: {result['confidence']:.0%})")
            else:
                print(f"\n      ⚠️  水印检测不确定 (置信度: {result['confidence']:.0%})")
                all_passed = False
            
            if result['watermarked']['num_pages'] != result['original']['num_pages']:
                print(f"      ❌ 页数不匹配! 原始: {result['original']['num_pages']}, 水印: {result['watermarked']['num_pages']}")
                all_passed = False
    
    print(f"\n{'=' * 80}")
    if all_passed:
        print("✅ 所有验证通过！水印已成功添加到所有PDF文件。")
    else:
        print("⚠️  部分验证存在问题，请检查上述警告。")
    print("=" * 80)
    
    print(f"\n💡 提示: 为了100%确认水印效果，请直接打开PDF文件查看:")
    for output_dir, description in output_configs:
        print(f"   - {description}: {base_path / output_dir}/")


if __name__ == '__main__':
    main()
