from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from pathlib import Path
import re
import time
from app.schemas.parse import ImageMeta
from typing import List
from docx.oxml.ns import qn


def markdown_to_docx(md_content: str, images: List[ImageMeta], output_path: str):
    print(f"[生成DOCX] ═══════════════════════════════════")
    print(f"[生成DOCX] 🔄 开始生成 Word 文档")
    
    start = time.time()

    # 设置全局样式
    doc = Document()
    style = doc.styles['Normal']
    style.paragraph_format.space_before = Pt(0)
    style.paragraph_format.space_after = Pt(0)
    style.font.name = '宋体'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    
   
    heading_count = 0
    image_count = 0
    table_count = 0
    paragraph_count = 0

    # 对每一行进行处理
    lines = md_content.split('\n')
    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # 空行跳过
        if not line:
            i += 1
            continue

        # 处理图片: ![Image](path)
        if line.startswith('![Image]('):
            pattern = r'!\[Image\]\((.*)\)'
            matches = re.findall(pattern, line)
            if len(matches) > 0:
                original_img_name = Path(matches[0]).name
                enhanced_img = next((image for image in images if Path(image.path).name == original_img_name), None)
                if enhanced_img is not None:
                    img_path = str(enhanced_img.path)
                    if Path(img_path).exists():
                        paragraph = doc.add_paragraph()
                        run = paragraph.add_run()
                        try:
                            run.add_picture(img_path, width=Inches(5))
                            paragraph.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
                            image_count += 1
                            print(f"[生成DOCX] 插入图片 {image_count}: {img_path}")
                        except Exception as e:
                            print(f"[生成DOCX] ❌ 图片加载失败: {Path(img_path).name} - {str(e)}")
                            doc.add_paragraph(f"[图片加载失败: {img_path} - {e}]")
                    else:
                        print(f"[生成DOCX] ❌ 图片未找到: {Path(img_path).name}")
                        doc.add_paragraph(f"[图片未找到: {img_path}]")
                else:
                    print(f"[生成DOCX] ⚠️未匹配到增强图片: {original_img_name}")
            i += 1

        # 处理标题，有几个'#'就为几级标题
        elif line.startswith('#'):
            level = 0
            for ch in line:
                if ch == '#':
                    level += 1
                else:
                    break
            text = line[level:].strip()
            if text:
                doc.add_heading(text, level=min(level, 9))
                heading_count += 1
            i += 1

        # 处理表格
        elif line.startswith('|'):
            # 收集整个表格
            table_lines = []
            while i < len(lines) and '|' in lines[i]:
                table_lines.append(lines[i].strip())
                i += 1

            # 解析表格（简化处理）
            if len(table_lines) >= 2:
                headers = [cell.strip() for cell in table_lines[0].split('|')[1:-1]]
                data_rows = []
                for table_line in table_lines[2:]:
                    row = [cell.strip() for cell in table_line.split('|')[1:-1]]
                    data_rows.append(row)

                if headers:
                    table = doc.add_table(rows=1 + len(data_rows), cols=len(headers))
                    table.style = 'Table Grid'

                    for j, header in enumerate(headers):
                        table.cell(0, j).text = header

                    for row_idx, row in enumerate(data_rows):
                        for col_idx, cell_text in enumerate(row):
                            if col_idx < len(headers):
                                table.cell(row_idx + 1, col_idx).text = cell_text
                    table_count += 1
                    print(f"[生成DOCX] 插入表格 {table_count}: {len(headers)} 列 x {len(data_rows)} 行")

        # 处理普通段落
        else:
            paragraph = doc.add_paragraph(line)
            paragraph_count += 1
            i += 1

    doc.save(output_path)
    elapsed = time.time() - start
    print(f"[生成DOCX] ✅ Word 文档生成完成")
    print(f"[生成DOCX]    📌 标题: {heading_count} 个")
    print(f"[生成DOCX]    📷 图片: {image_count} 张")
    print(f"[生成DOCX]    📊 表格: {table_count} 个")
    print(f"[生成DOCX]    📝 段落: {paragraph_count} 个")
    print(f"[生成DOCX]    💾 输出: {output_path}")
    print(f"[生成DOCX]    ⏱️  耗时: {elapsed:.1f}s")
    print(f"[生成DOCX] ═══════════════════════════════════")
