#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建测试用的logo图片
"""

from PIL import Image, ImageDraw, ImageFont
import os


def create_company_logo(output_path: str, size: tuple = (300, 100)):
    """
    创建公司logo图片
    
    Args:
        output_path: 输出路径
        size: 图片尺寸
    """
    width, height = size
    
    img = Image.new('RGBA', (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)
    
    try:
        font_large = ImageFont.truetype("/Library/Fonts/Arial Bold.ttf", 36)
        font_small = ImageFont.truetype("/Library/Fonts/Arial.ttf", 18)
    except:
        font_large = ImageFont.load_default()
        font_small = ImageFont.load_default()
    
    company_name = "GSB CORP"
    tagline = "内部资料 严禁泄露"
    
    blue_color = (41, 128, 185)
    gray_color = (100, 100, 100)
    
    draw.rectangle([10, 10, width - 10, height - 10], 
                   outline=blue_color, width=3)
    
    bbox_large = draw.textbbox((0, 0), company_name, font=font_large)
    text_width_large = bbox_large[2] - bbox_large[0]
    text_height_large = bbox_large[3] - bbox_large[1]
    
    bbox_small = draw.textbbox((0, 0), tagline, font=font_small)
    text_width_small = bbox_small[2] - bbox_small[0]
    text_height_small = bbox_small[3] - bbox_small[1]
    
    total_height = text_height_large + 10 + text_height_small
    start_y = (height - total_height) // 2
    
    draw.text(((width - text_width_large) // 2, start_y), 
              company_name, font=font_large, fill=blue_color)
    
    draw.text(((width - text_width_small) // 2, start_y + text_height_large + 10), 
              tagline, font=font_small, fill=gray_color)
    
    img.save(output_path, 'PNG')
    print(f"Logo已创建: {output_path}")


if __name__ == '__main__':
    logo_dir = os.path.dirname(os.path.abspath(__file__))
    logo_path = os.path.join(logo_dir, 'company_logo.png')
    create_company_logo(logo_path)
