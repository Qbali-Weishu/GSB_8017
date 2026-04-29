#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF批量水印工具
支持文本水印和图片水印，可配置位置、透明度、旋转角度等参数
"""

import os
import argparse
import math
from pathlib import Path
from typing import Tuple, Optional

from PyPDF2 import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.colors import Color
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from PIL import Image


class PDFWatermarker:
    """PDF水印处理器"""
    
    POSITIONS = ['center', 'tile', 'header', 'footer']
    
    def __init__(self, 
                 position: str = 'center',
                 opacity: float = 0.3,
                 rotation: float = 45,
                 font_size: int = 40,
                 font_name: str = 'Helvetica'):
        """
        初始化水印处理器
        
        Args:
            position: 水印位置 (center, tile, header, footer)
            opacity: 透明度 (0.0 - 1.0)
            rotation: 旋转角度 (度)
            font_size: 字体大小
            font_name: 字体名称
        """
        if position not in self.POSITIONS:
            raise ValueError(f"位置必须是: {self.POSITIONS}")
        
        self.position = position
        self.opacity = max(0.0, min(1.0, opacity))
        self.rotation = rotation
        self.font_size = font_size
        self.font_name = font_name
    
    def create_text_watermark(self, 
                               text: str, 
                               page_width: float, 
                               page_height: float,
                               output_path: str) -> str:
        """
        创建文本水印PDF
        
        Args:
            text: 水印文本
            page_width: 页面宽度
            page_height: 页面高度
            output_path: 输出水印PDF路径
            
        Returns:
            水印PDF路径
        """
        c = canvas.Canvas(output_path, pagesize=(page_width, page_height))
        
        gray_color = Color(0.5, 0.5, 0.5, alpha=self.opacity)
        c.setFillColor(gray_color)
        c.setFont(self.font_name, self.font_size)
        
        text_width = c.stringWidth(text, self.font_name, self.font_size)
        text_height = self.font_size
        
        c.saveState()
        
        if self.position == 'center':
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            c.drawCentredString(0, -text_height / 2, text)
            
        elif self.position == 'tile':
            spacing_x = text_width + 100
            spacing_y = text_height + 80
            
            diag_length = math.sqrt(page_width ** 2 + page_height ** 2)
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            
            num_cols = int(diag_length / spacing_x) + 2
            num_rows = int(diag_length / spacing_y) + 2
            
            for row in range(-num_rows, num_rows + 1):
                for col in range(-num_cols, num_cols + 1):
                    x = col * spacing_x - diag_length / 2
                    y = row * spacing_y - diag_length / 2
                    c.drawCentredString(x, y, text)
                    
        elif self.position == 'header':
            c.setFont(self.font_name, self.font_size * 0.6)
            header_text = text
            text_w = c.stringWidth(header_text, self.font_name, self.font_size * 0.6)
            c.drawString((page_width - text_w) / 2, page_height - 50, header_text)
            
        elif self.position == 'footer':
            c.setFont(self.font_name, self.font_size * 0.6)
            footer_text = text
            text_w = c.stringWidth(footer_text, self.font_name, self.font_size * 0.6)
            c.drawString((page_width - text_w) / 2, 30, footer_text)
        
        c.restoreState()
        c.save()
        
        return output_path
    
    def create_image_watermark(self, 
                                image_path: str, 
                                page_width: float, 
                                page_height: float,
                                output_path: str) -> str:
        """
        创建图片水印PDF
        
        Args:
            image_path: 图片路径
            page_width: 页面宽度
            page_height: 页面高度
            output_path: 输出水印PDF路径
            
        Returns:
            水印PDF路径
        """
        with Image.open(image_path) as img:
            img_width, img_height = img.size
            
            if self.position == 'tile':
                scale_factor = min(100 / img_width, 100 / img_height)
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
            spacing_x = wm_width + 50
            spacing_y = wm_height + 50
            
            diag_length = math.sqrt(page_width ** 2 + page_height ** 2)
            center_x = page_width / 2
            center_y = page_height / 2
            
            c.translate(center_x, center_y)
            c.rotate(self.rotation)
            c.setFillAlpha(self.opacity)
            
            num_cols = int(diag_length / spacing_x) + 3
            num_rows = int(diag_length / spacing_y) + 3
            
            for row in range(-num_rows, num_rows + 1):
                for col in range(-num_cols, num_cols + 1):
                    x = col * spacing_x - diag_length / 2
                    y = row * spacing_y - diag_length / 2
                    c.drawImage(image_path, 
                               x - wm_width / 2, 
                               y - wm_height / 2,
                               width=wm_width, 
                               height=wm_height,
                               preserveAspectRatio=True,
                               mask='auto')
                    
        elif self.position == 'header':
            header_scale = min(80 / img_width, 40 / img_height)
            header_w = img_width * header_scale
            header_h = img_height * header_scale
            
            c.setFillAlpha(self.opacity)
            c.drawImage(image_path,
                       (page_width - header_w) / 2,
                       page_height - 60,
                       width=header_w,
                       height=header_h,
                       preserveAspectRatio=True,
                       mask='auto')
            
        elif self.position == 'footer':
            footer_scale = min(80 / img_width, 40 / img_height)
            footer_w = img_width * footer_scale
            footer_h = img_height * footer_scale
            
            c.setFillAlpha(self.opacity)
            c.drawImage(image_path,
                       (page_width - footer_w) / 2,
                       20,
                       width=footer_w,
                       height=footer_h,
                       preserveAspectRatio=True,
                       mask='auto')
        
        c.restoreState()
        c.save()
        
        return output_path
    
    def add_watermark_to_pdf(self, 
                              input_path: str, 
                              output_path: str,
                              watermark_text: Optional[str] = None,
                              watermark_image: Optional[str] = None) -> None:
        """
        为单个PDF添加水印
        
        Args:
            input_path: 输入PDF路径
            output_path: 输出PDF路径
            watermark_text: 水印文本（与图片二选一）
            watermark_image: 水印图片路径（与文本二选一）
        """
        if not watermark_text and not watermark_image:
            raise ValueError("必须提供水印文本或水印图片")
        
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        first_page = reader.pages[0]
        page_width = float(first_page.mediabox.width)
        page_height = float(first_page.mediabox.height)
        
        temp_watermark_pdf = "temp_watermark.pdf"
        
        try:
            if watermark_text:
                self.create_text_watermark(watermark_text, page_width, page_height, temp_watermark_pdf)
            else:
                self.create_image_watermark(watermark_image, page_width, page_height, temp_watermark_pdf)
            
            watermark_reader = PdfReader(temp_watermark_pdf)
            watermark_page = watermark_reader.pages[0]
            
            for page in reader.pages:
                page_width = float(page.mediabox.width)
                page_height = float(page.mediabox.height)
                
                if watermark_text:
                    self.create_text_watermark(watermark_text, page_width, page_height, temp_watermark_pdf)
                else:
                    self.create_image_watermark(watermark_image, page_width, page_height, temp_watermark_pdf)
                
                watermark_reader = PdfReader(temp_watermark_pdf)
                watermark_page = watermark_reader.pages[0]
                
                page.merge_page(watermark_page)
                writer.add_page(page)
            
            with open(output_path, 'wb') as output_file:
                writer.write(output_file)
                
        finally:
            if os.path.exists(temp_watermark_pdf):
                os.remove(temp_watermark_pdf)
    
    def batch_watermark(self, 
                         input_dir: str, 
                         output_dir: str,
                         watermark_text: Optional[str] = None,
                         watermark_image: Optional[str] = None) -> int:
        """
        批量为目录下的PDF添加水印
        
        Args:
            input_dir: 输入目录
            output_dir: 输出目录
            watermark_text: 水印文本
            watermark_image: 水印图片路径
            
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
        for pdf_file in pdf_files:
            output_file = output_path / f"watermarked_{pdf_file.name}"
            print(f"处理中: {pdf_file.name} -> {output_file.name}")
            
            try:
                self.add_watermark_to_pdf(
                    str(pdf_file), 
                    str(output_file),
                    watermark_text=watermark_text,
                    watermark_image=watermark_image
                )
                count += 1
            except Exception as e:
                print(f"错误: 处理 {pdf_file.name} 时出错: {e}")
        
        print(f"\n完成! 共处理 {count} 个PDF文件")
        return count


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
  # 文本水印 - 居中
  python pdf_watermark.py --input ./pdfs --output ./output --text "内部资料" --position center
  
  # 文本水印 - 平铺
  python pdf_watermark.py --input ./pdfs --output ./output --text "机密文件" --position tile --opacity 0.2 --rotation 30
  
  # 图片水印 - 页眉
  python pdf_watermark.py --input ./pdfs --output ./output --image ./logo.png --position header --opacity 0.4
  
  # 创建测试PDF
  python pdf_watermark.py --create-test --input ./test_pdfs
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
        font_size=args.font_size
    )
    
    print(f"=== PDF批量水印工具 ===")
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
    print("")
    
    count = watermarker.batch_watermark(
        args.input,
        output_dir,
        watermark_text=args.text,
        watermark_image=args.image
    )
    
    if count > 0:
        print(f"\n输出文件位于: {output_dir}")


if __name__ == '__main__':
    main()
