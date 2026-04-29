#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF批量水印工具
支持文本水印和图片水印，可配置位置、透明度、旋转角度等参数
"""

import os
import sys
import argparse
import math
import tempfile
import hashlib
from pathlib import Path
from typing import Tuple, Optional, Dict, List
from dataclasses import dataclass

from PyPDF2 import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.colors import Color
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image


DEFAULT_CN_FONT_PATHS = [
    '/System/Library/Fonts/PingFang.ttc',
    '/System/Library/Fonts/STHeiti Light.ttc',
    '/Library/Fonts/Microsoft YaHei.ttf',
    '/Library/Fonts/SimHei.ttf',
    'C:/Windows/Fonts/msyh.ttc',
    'C:/Windows/Fonts/simhei.ttf',
    '/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
]

CUSTOM_FONT_NAME = 'CustomCNFont'
REGISTERED_FONTS = set()


def find_default_cn_font() -> Optional[str]:
    """
    查找系统中可用的中文字体
    
    Returns:
        字体文件路径或None
    """
    for font_path in DEFAULT_CN_FONT_PATHS:
        if os.path.exists(font_path):
            return font_path
    
    search_paths = []
    if sys.platform == 'darwin':
        search_paths = [
            '/System/Library/Fonts',
            '/Library/Fonts',
            os.path.expanduser('~/Library/Fonts'),
        ]
    elif sys.platform == 'win32':
        search_paths = ['C:/Windows/Fonts']
    else:
        search_paths = [
            '/usr/share/fonts',
            '/usr/local/share/fonts',
            os.path.expanduser('~/.fonts'),
        ]
    
    for search_path in search_paths:
        if not os.path.exists(search_path):
            continue
        for root, dirs, files in os.walk(search_path):
            for file in files:
                file_lower = file.lower()
                if any(cn in file_lower for cn in ['pingfang', 'yahei', 'simhei', 'stkaiti', 'simsun', 'notosanscjk', 'droidsansfallback']):
                    return os.path.join(root, file)
    
    return None


def register_font(font_path: str) -> str:
    """
    注册字体到reportlab
    
    Args:
        font_path: 字体文件路径
        
    Returns:
        注册后的字体名称
    """
    global REGISTERED_FONTS
    
    if font_path in REGISTERED_FONTS:
        return CUSTOM_FONT_NAME
    
    if not os.path.exists(font_path):
        raise FileNotFoundError(f"字体文件不存在: {font_path}")
    
    try:
        font = TTFont(CUSTOM_FONT_NAME, font_path)
        pdfmetrics.registerFont(font)
        REGISTERED_FONTS.add(font_path)
        return CUSTOM_FONT_NAME
    except Exception as e:
        raise RuntimeError(f"注册字体失败: {font_path}, 错误: {e}")


def get_font_info(font_path: str) -> dict:
    """
    获取字体信息
    
    Args:
        font_path: 字体文件路径
        
    Returns:
        字体信息字典
    """
    try:
        with Image.open(font_path) if False else None:
            pass
    except:
        pass
    
    return {
        'path': font_path,
        'exists': os.path.exists(font_path),
        'size': os.path.getsize(font_path) if os.path.exists(font_path) else 0,
    }


@dataclass
class PageSize:
    """页面尺寸"""
    width: float
    height: float
    
    def __hash__(self):
        return hash((round(self.width, 2), round(self.height, 2)))
    
    def __eq__(self, other):
        if not isinstance(other, PageSize):
            return False
        return abs(self.width - other.width) < 1 and abs(self.height - other.height) < 1


class PDFWatermarker:
    """PDF水印处理器"""
    
    POSITIONS = ['center', 'tile', 'header', 'footer']
    
    def __init__(self, 
                 position: str = 'center',
                 opacity: float = 0.3,
                 rotation: float = 45,
                 font_size: int = 40,
                 font_name: str = 'Helvetica',
                 font_path: Optional[str] = None,
                 tile_scale: float = 1.0,
                 tile_spacing: float = 1.0):
        """
        初始化水印处理器
        
        Args:
            position: 水印位置 (center, tile, header, footer)
            opacity: 透明度 (0.0 - 1.0)
            rotation: 旋转角度 (度)
            font_size: 字体大小
            font_name: 字体名称（reportlab内置字体名）
            font_path: 自定义字体文件路径（优先使用，支持中文）
            tile_scale: 平铺时的缩放比例 (1.0 = 默认大小)
            tile_spacing: 平铺时间距比例 (1.0 = 默认间距)
        """
        if position not in self.POSITIONS:
            raise ValueError(f"位置必须是: {self.POSITIONS}")
        
        self.position = position
        self.opacity = max(0.0, min(1.0, opacity))
        self.rotation = rotation
        self.font_size = font_size
        self.font_name = font_name
        self.font_path = font_path
        self.tile_scale = max(0.1, tile_scale)
        self.tile_spacing = max(0.5, tile_spacing)
        
        self._watermark_cache: Dict[Tuple[PageSize, str], str] = {}
        self._temp_files: list = []
        self._font_registered = False
        self._actual_font_name = font_name
        
        self._init_font()
    
    def _init_font(self) -> None:
        """初始化字体：优先使用用户指定的，然后自动检测中文字体，最后回退到默认"""
        font_to_use = None
        
        if self.font_path:
            font_to_use = self.font_path
            print(f"使用用户指定字体: {self.font_path}")
        else:
            default_cn_font = find_default_cn_font()
            if default_cn_font:
                font_to_use = default_cn_font
                print(f"自动检测到中文字体: {default_cn_font}")
        
        if font_to_use:
            try:
                registered_name = register_font(font_to_use)
                self._actual_font_name = registered_name
                self._font_registered = True
                print(f"字体注册成功: {font_to_use}")
            except Exception as e:
                print(f"警告: 字体注册失败 ({font_to_use}): {e}")
                print(f"将使用默认字体: {self.font_name}")
        else:
            print(f"未检测到中文字体，使用默认字体: {self.font_name}")
    
    def _get_watermark_cache_key(self, page_size: PageSize, watermark_id: str) -> Tuple[PageSize, str]:
        """
        获取水印缓存的键
        
        Args:
            page_size: 页面尺寸
            watermark_id: 水印标识（文本或图片路径）
            
        Returns:
            缓存键
        """
        return (page_size, watermark_id)
    
    def _create_temp_watermark_path(self) -> str:
        """
        创建临时水印文件路径
        
        Returns:
            临时文件路径
        """
        fd, path = tempfile.mkstemp(suffix='.pdf', prefix='watermark_')
        os.close(fd)
        self._temp_files.append(path)
        return path
    
    def _calculate_tile_coverage(self, 
                                   page_width: float, 
                                   page_height: float,
                                   item_width: float,
                                   item_height: float,
                                   rotation: float) -> Tuple[int, int, float, float]:
        """
        计算平铺覆盖所需的数量和起始位置，确保无留白
        
        Args:
            page_width: 页面宽度
            page_height: 页面高度
            item_width: 水印项宽度
            item_height: 水印项高度
            rotation: 旋转角度（度）
            
        Returns:
            (列数, 行数, 起始X, 起始Y)
        """
        rad = math.radians(rotation)
        
        rotated_item_width = abs(item_width * math.cos(rad)) + abs(item_height * math.sin(rad))
        rotated_item_height = abs(item_width * math.sin(rad)) + abs(item_height * math.cos(rad))
        
        spacing_x = rotated_item_width * self.tile_spacing
        spacing_y = rotated_item_height * self.tile_spacing
        
        diag_length = math.sqrt(page_width ** 2 + page_height ** 2) * 1.5
        
        num_cols = int(diag_length / spacing_x) + 4
        num_rows = int(diag_length / spacing_y) + 4
        
        start_x = -diag_length / 2
        start_y = -diag_length / 2
        
        return num_cols, num_rows, start_x, start_y
    
    def create_text_watermark(self, 
                               text: str, 
                               page_size: PageSize,
                               output_path: str) -> str:
        """
        创建文本水印PDF
        
        Args:
            text: 水印文本
            page_size: 页面尺寸
            output_path: 输出水印PDF路径
            
        Returns:
            水印PDF路径
        """
        page_width, page_height = page_size.width, page_size.height
        
        c = canvas.Canvas(output_path, pagesize=(page_width, page_height))
        
        gray_color = Color(0.5, 0.5, 0.5, alpha=self.opacity)
        c.setFillColor(gray_color)
        c.setFont(self._actual_font_name, self.font_size)
        
        text_width = c.stringWidth(text, self._actual_font_name, self.font_size)
        text_height = self.font_size
        
        c.saveState()
        
        if self.position == 'center':
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            c.drawCentredString(0, -text_height / 2, text)
            
        elif self.position == 'tile':
            scaled_text_width = text_width * self.tile_scale
            scaled_text_height = text_height * self.tile_scale
            
            num_cols, num_rows, start_x, start_y = self._calculate_tile_coverage(
                page_width, page_height,
                scaled_text_width, scaled_text_height,
                self.rotation
            )
            
            spacing_x = scaled_text_width * self.tile_spacing + 50
            spacing_y = scaled_text_height * self.tile_spacing + 40
            
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            
            scaled_font_size = int(self.font_size * self.tile_scale)
            c.setFont(self._actual_font_name, scaled_font_size)
            
            for row in range(-num_rows, num_rows + 1):
                for col in range(-num_cols, num_cols + 1):
                    x = col * spacing_x
                    y = row * spacing_y
                    c.drawCentredString(x, y, text)
                    
        elif self.position == 'header':
            c.setFont(self._actual_font_name, int(self.font_size * 0.6))
            header_text = text
            text_w = c.stringWidth(header_text, self._actual_font_name, int(self.font_size * 0.6))
            
            center_x = page_width / 2
            header_y = page_height - 50
            
            c.translate(center_x, header_y + int(self.font_size * 0.3))
            c.rotate(self.rotation)
            c.drawCentredString(0, 0, header_text)
            
        elif self.position == 'footer':
            c.setFont(self._actual_font_name, int(self.font_size * 0.6))
            footer_text = text
            text_w = c.stringWidth(footer_text, self._actual_font_name, int(self.font_size * 0.6))
            
            center_x = page_width / 2
            footer_y = 30
            
            c.translate(center_x, footer_y + int(self.font_size * 0.3))
            c.rotate(self.rotation)
            c.drawCentredString(0, 0, footer_text)
        
        c.restoreState()
        c.save()
        
        return output_path
    
    def create_image_watermark(self, 
                                image_path: str, 
                                page_size: PageSize,
                                output_path: str) -> str:
        """
        创建图片水印PDF
        
        Args:
            image_path: 图片路径
            page_size: 页面尺寸
            output_path: 输出水印PDF路径
            
        Returns:
            水印PDF路径
        """
        page_width, page_height = page_size.width, page_size.height
        
        with Image.open(image_path) as img:
            img_width, img_height = img.size
            
            if self.position == 'tile':
                base_size = 100 * self.tile_scale
                scale_factor = min(base_size / img_width, base_size / img_height)
            elif self.position in ['header', 'footer']:
                base_width = 80 * self.tile_scale
                base_height = 40 * self.tile_scale
                scale_factor = min(base_width / img_width, base_height / img_height)
            else:
                max_dim = min(page_width * 0.6, page_height * 0.6)
                scale_factor = min(max_dim / img_width, max_dim / img_height)
            
            wm_width = img_width * scale_factor
            wm_height = img_height * scale_factor
        
        c = canvas.Canvas(output_path, pagesize=(page_width, page_height))
        
        c.saveState()
        
        if self.position == 'center':
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            c.setFillAlpha(self.opacity)
            c.drawImage(image_path, 
                       -wm_width / 2, 
                       -wm_height / 2,
                       width=wm_width, 
                       height=wm_height,
                       preserveAspectRatio=True,
                       mask='auto')
            
        elif self.position == 'tile':
            num_cols, num_rows, start_x, start_y = self._calculate_tile_coverage(
                page_width, page_height,
                wm_width, wm_height,
                self.rotation
            )
            
            spacing_x = wm_width * self.tile_spacing + 25
            spacing_y = wm_height * self.tile_spacing + 25
            
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            c.setFillAlpha(self.opacity)
            
            for row in range(-num_rows, num_rows + 1):
                for col in range(-num_cols, num_cols + 1):
                    x = col * spacing_x
                    y = row * spacing_y
                    c.drawImage(image_path, 
                               x - wm_width / 2, 
                               y - wm_height / 2,
                               width=wm_width, 
                               height=wm_height,
                               preserveAspectRatio=True,
                               mask='auto')
                    
        elif self.position == 'header':
            center_x = page_width / 2
            header_y = page_height - 60
            
            c.translate(center_x, header_y + wm_height / 2)
            c.rotate(self.rotation)
            c.setFillAlpha(self.opacity)
            c.drawImage(image_path,
                       -wm_width / 2,
                       -wm_height / 2,
                       width=wm_width,
                       height=wm_height,
                       preserveAspectRatio=True,
                       mask='auto')
            
        elif self.position == 'footer':
            center_x = page_width / 2
            footer_y = 20
            
            c.translate(center_x, footer_y + wm_height / 2)
            c.rotate(self.rotation)
            c.setFillAlpha(self.opacity)
            c.drawImage(image_path,
                       -wm_width / 2,
                       -wm_height / 2,
                       width=wm_width,
                       height=wm_height,
                       preserveAspectRatio=True,
                       mask='auto')
        
        c.restoreState()
        c.save()
        
        return output_path
    
    def _get_or_create_watermark(self, 
                                  page_size: PageSize,
                                  watermark_text: Optional[str] = None,
                                  watermark_image: Optional[str] = None) -> str:
        """
        获取或创建水印PDF（带缓存）
        
        Args:
            page_size: 页面尺寸
            watermark_text: 水印文本
            watermark_image: 水印图片路径
            
        Returns:
            水印PDF路径
        """
        watermark_id = watermark_text if watermark_text else watermark_image
        cache_key = self._get_watermark_cache_key(page_size, watermark_id)
        
        if cache_key in self._watermark_cache:
            return self._watermark_cache[cache_key]
        
        watermark_path = self._create_temp_watermark_path()
        
        if watermark_text:
            self.create_text_watermark(watermark_text, page_size, watermark_path)
        else:
            self.create_image_watermark(watermark_image, page_size, watermark_path)
        
        self._watermark_cache[cache_key] = watermark_path
        return watermark_path
    
    def add_watermark_to_pdf(self, 
                              input_path: str, 
                              output_path: str,
                              watermark_text: Optional[str] = None,
                              watermark_image: Optional[str] = None) -> dict:
        """
        为单个PDF添加水印
        
        Args:
            input_path: 输入PDF路径
            output_path: 输出PDF路径
            watermark_text: 水印文本（与图片二选一）
            watermark_image: 水印图片路径（与文本二选一）
            
        Returns:
            处理统计信息
        """
        if not watermark_text and not watermark_image:
            raise ValueError("必须提供水印文本或水印图片")
        
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        total_pages = len(reader.pages)
        unique_sizes = set()
        reused_count = 0
        created_count = 0
        
        for page_idx, page in enumerate(reader.pages):
            page_width = float(page.mediabox.width)
            page_height = float(page.mediabox.height)
            page_size = PageSize(page_width, page_height)
            
            watermark_id = watermark_text if watermark_text else watermark_image
            cache_key = self._get_watermark_cache_key(page_size, watermark_id)
            
            if cache_key in self._watermark_cache:
                reused_count += 1
            else:
                created_count += 1
            
            unique_sizes.add(page_size)
            
            watermark_path = self._get_or_create_watermark(
                page_size, watermark_text, watermark_image
            )
            
            watermark_reader = PdfReader(watermark_path)
            watermark_page = watermark_reader.pages[0]
            
            page.merge_page(watermark_page)
            writer.add_page(page)
        
        with open(output_path, 'wb') as output_file:
            writer.write(output_file)
        
        return {
            'total_pages': total_pages,
            'unique_sizes': len(unique_sizes),
            'watermarks_reused': reused_count,
            'watermarks_created': created_count
        }
    
    def batch_watermark(self, 
                         input_dir: str, 
                         output_dir: str,
                         watermark_text: Optional[str] = None,
                         watermark_image: Optional[str] = None,
                         output_prefix: str = "watermarked_") -> int:
        """
        批量为目录下的PDF添加水印
        
        Args:
            input_dir: 输入目录
            output_dir: 输出目录
            watermark_text: 水印文本
            watermark_image: 水印图片路径
            output_prefix: 输出文件名前缀
            
        Returns:
            处理的PDF数量
        """
        input_path = Path(input_dir)
        output_path = Path(output_dir)
        
        output_path.mkdir(parents=True, exist_ok=True)
        
        pdf_files = list(input_path.glob('*.pdf')) + list(input_path.glob('*.PDF'))
        
        if not pdf_files:
            print(f"警告: 在 {input_dir} 中未找到PDF文件")
            return 0
        
        count = 0
        total_stats = {
            'total_pages': 0,
            'unique_sizes_total': 0,
            'watermarks_reused': 0,
            'watermarks_created': 0
        }
        
        for pdf_file in pdf_files:
            if output_prefix:
                output_filename = f"{output_prefix}{pdf_file.name}"
            else:
                output_filename = pdf_file.name
                
            output_file = output_path / output_filename
            print(f"处理中: {pdf_file.name} -> {output_filename}")
            
            try:
                stats = self.add_watermark_to_pdf(
                    str(pdf_file), 
                    str(output_file),
                    watermark_text=watermark_text,
                    watermark_image=watermark_image
                )
                
                total_stats['total_pages'] += stats['total_pages']
                total_stats['unique_sizes_total'] += stats['unique_sizes']
                total_stats['watermarks_reused'] += stats['watermarks_reused']
                total_stats['watermarks_created'] += stats['watermarks_created']
                
                print(f"   统计: {stats['total_pages']} 页, "
                      f"复用 {stats['watermarks_reused']} 次, "
                      f"新建 {stats['watermarks_created']} 次")
                
                count += 1
            except Exception as e:
                print(f"错误: 处理 {pdf_file.name} 时出错: {e}")
        
        print(f"\n{'=' * 50}")
        print(f"处理完成!")
        print(f"共处理 {count} 个PDF文件, {total_stats['total_pages']} 页")
        print(f"水印缓存: 新建 {total_stats['watermarks_created']} 次, 复用 {total_stats['watermarks_reused']} 次")
        print(f"输出文件位于: {output_dir}")
        
        return count
    
    def cleanup(self):
        """清理临时文件"""
        for temp_file in self._temp_files:
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass
        self._temp_files.clear()
        self._watermark_cache.clear()


def create_test_pdfs(output_dir: str, num_pages: int = 3) -> None:
    """
    创建测试PDF文件
    
    Args:
        output_dir: 输出目录
        num_pages: 每个PDF的页数
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    test_pdfs = [
        ("测试文档1.pdf", "公司内部机密文档 - 财务报表", "这是第一页的财务数据内容。"),
        ("测试文档2.pdf", "项目计划书 - 产品研发", "这是项目计划的详细内容。"),
        ("测试文档3.pdf", "员工手册 - 人力资源", "这是员工手册的内容。")
    ]
    
    for filename, title, content in test_pdfs:
        pdf_path = output_path / filename
        c = canvas.Canvas(str(pdf_path), pagesize=A4)
        width, height = A4
        
        for page_num in range(1, num_pages + 1):
            c.setFont("Helvetica-Bold", 24)
            c.drawCentredString(width / 2, height - 80, title)
            
            c.setFont("Helvetica", 12)
            c.drawCentredString(width / 2, height - 120, f"第 {page_num} 页 / 共 {num_pages} 页")
            
            c.setFont("Helvetica", 14)
            y = height - 180
            for i in range(10):
                c.drawString(80, y, f"{content} 段落 {i + 1}")
                y -= 40
            
            if page_num < num_pages:
                c.showPage()
        
        c.save()
        print(f"创建测试PDF: {filename}")
    
    print(f"\n测试PDF已创建在: {output_dir}")


def main():
    parser = argparse.ArgumentParser(
        description='PDF批量水印工具 - 为PDF文件添加文本或图片水印',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 文本水印 - 居中（自动检测中文字体）
  python3 pdf_watermark.py --input ./pdfs --output ./output --text "内部资料" --position center
  
  # 使用自定义字体文件（支持中文）
  python3 pdf_watermark.py --input ./pdfs --output ./output --text "内部资料" \
    --font "/System/Library/Fonts/PingFang.ttc"
  
  # 文本水印 - 平铺（自定义大小和间距）
  python3 pdf_watermark.py --input ./pdfs --output ./output --text "机密文件" \
    --position tile --opacity 0.2 --rotation 30 --tile-scale 1.5 --tile-spacing 1.2
  
  # 图片水印 - 页眉（支持旋转）
  python3 pdf_watermark.py --input ./pdfs --output ./output --image ./logo.png \
    --position header --opacity 0.4 --rotation 15
  
  # 自定义输出文件名前缀
  python3 pdf_watermark.py --input ./pdfs --output ./output --text "内部资料" \
    --output-prefix "已加密_"
  
  # 无前缀（直接覆盖原文件名）
  python3 pdf_watermark.py --input ./pdfs --output ./output --text "内部资料" \
    --output-prefix ""
  
  # 创建测试PDF
  python3 pdf_watermark.py --create-test --input ./test_pdfs
        '''
    )
    
    parser.add_argument('--input', '-i', required=True, help='输入PDF目录')
    parser.add_argument('--output', '-o', help='输出目录（默认: input/watermarked）')
    parser.add_argument('--text', '-t', help='水印文本')
    parser.add_argument('--image', '-img', help='水印图片路径')
    parser.add_argument('--position', '-p', default='center', 
                       choices=['center', 'tile', 'header', 'footer'],
                       help='水印位置 (default: center)')
    parser.add_argument('--opacity', '-a', type=float, default=0.3,
                       help='透明度 0.0-1.0 (default: 0.3)')
    parser.add_argument('--rotation', '-r', type=float, default=45,
                       help='旋转角度 (default: 45)')
    parser.add_argument('--font-size', '-s', type=int, default=40,
                       help='字体大小 (default: 40)')
    parser.add_argument('--font', '-f', help='自定义字体文件路径（支持中文，如 PingFang.ttc、msyh.ttc 等）')
    parser.add_argument('--tile-scale', type=float, default=1.0,
                       help='平铺时的缩放比例 (default: 1.0)')
    parser.add_argument('--tile-spacing', type=float, default=1.0,
                       help='平铺时间距比例 (default: 1.0)')
    parser.add_argument('--output-prefix', default='watermarked_',
                       help='输出文件名前缀 (default: watermarked_, 空字符串表示无前缀)')
    parser.add_argument('--create-test', action='store_true',
                       help='创建测试PDF文件')
    
    args = parser.parse_args()
    
    if args.create_test:
        create_test_pdfs(args.input)
        return
    
    if not args.text and not args.image:
        parser.error('必须提供 --text 或 --image 参数')
    
    output_dir = args.output
    if not output_dir:
        output_dir = str(Path(args.input) / 'watermarked')
    
    watermarker = PDFWatermarker(
        position=args.position,
        opacity=args.opacity,
        rotation=args.rotation,
        font_size=args.font_size,
        font_path=args.font,
        tile_scale=args.tile_scale,
        tile_spacing=args.tile_spacing
    )
    
    try:
        print(f"{'=' * 50}")
        print(f"PDF批量水印工具")
        print(f"{'=' * 50}")
        print(f"输入目录: {args.input}")
        print(f"输出目录: {output_dir}")
        if args.text:
            print(f"水印文本: {args.text}")
        if args.image:
            print(f"水印图片: {args.image}")
        print(f"位置: {args.position}")
        print(f"透明度: {args.opacity}")
        print(f"旋转角度: {args.rotation}°")
        if args.text:
            print(f"字体大小: {args.font_size}")
            if watermarker._font_registered:
                print(f"使用字体: {watermarker.font_path or '自动检测'}")
        if args.position == 'tile':
            print(f"平铺缩放: {args.tile_scale}x")
            print(f"平铺间距: {args.tile_spacing}x")
        if args.output_prefix:
            print(f"输出前缀: '{args.output_prefix}'")
        else:
            print(f"输出前缀: (无)")
        print("")
        
        count = watermarker.batch_watermark(
            args.input,
            output_dir,
            watermark_text=args.text,
            watermark_image=args.image,
            output_prefix=args.output_prefix
        )
        
    finally:
        watermarker.cleanup()


if __name__ == '__main__':
    main()
