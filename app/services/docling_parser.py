from __future__ import annotations

from pathlib import Path
import time
import os
import re


from docling_core.types.doc.base import ImageRefMode
from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend

from app.schemas.parse import ImageMeta, ParseResponse


# ── 模块级单例 DocumentConverter（避免每次请求重复加载模型）──────────
_converter: DocumentConverter | None = None

# ── CPU 核心数检测，合理设置线程数 ──
_CPU_COUNT = os.cpu_count() or 4
_OPTIMAL_THREADS = min(max(_CPU_COUNT - 1, 4), 16)  # 至少4，最多16，留1核给系统


from docling.document_converter import DocumentConverter, PdfFormatOption, WordFormatOption
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    PdfPipelineOptions,
    AcceleratorOptions,
)
def _get_converter() -> DocumentConverter:
    global _converter
    if _converter is None:
        start_time = time.time()
        print(f"[解析] 🔄 首次初始化 Docling 引擎（检测到 {_CPU_COUNT} 个CPU核心，使用 {_OPTIMAL_THREADS} 线程）...")
        accel = AcceleratorOptions(num_threads=_OPTIMAL_THREADS)

        # ── PDF 管线选项 ──
        pdf_opts = PdfPipelineOptions()
        pdf_opts.generate_picture_images = True     # 关键！解析PDF中图片并导出为磁盘文件
        pdf_opts.generate_page_images = False       # 不需要整页图，加速
        pdf_opts.generate_table_images = False      # 不需要表格截图，加速
        pdf_opts.do_ocr = False                     # 不考虑扫描版PDF，不需要 OCR，加速
        pdf_opts.do_picture_classification = False  # 不需要图片分类
        pdf_opts.do_picture_description = False     # 不需要图片描述
        pdf_opts.images_scale = 3.0                 # 3.0x 保证图片清晰度
        pdf_opts.accelerator_options = accel        # 硬件多线程加速

        _converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_options=pdf_opts,
                    backend=PyPdfiumDocumentBackend,    
                    # 使用轻量级的解析后端，解析更快，避免内存资源不够而无法完全解析全部PDF页面
                )
            }
        )
        print(f"[解析] ✅ Docling 引擎初始化完成，耗时 {(time.time() - start_time) : .1f} s")
    else:
        print("[解析] ✅ Docling 引擎已存在，无需重复加载")
    return _converter


def parse_with_docling(
    uploaded_dir: Path, # 上传文件存储所在磁盘目录：backend\tmp_uploads
    uploaded_path: Path, # 上传文件存储所在磁盘路径：backend\tmp_uploads\test.docx
    original_filename: str, # 上传文件名：test.docx
) -> ParseResponse:
    print(f"[解析] ═══════════════════════════════════")
    start = time.time()
    
    uploaded_dir = uploaded_dir.resolve()
    uploaded_path = uploaded_path.resolve()

    md_file = uploaded_dir / f"{uploaded_path.stem}.md"
    artifacts_dir = uploaded_dir / f"{uploaded_path.stem}_images"

    suffix = uploaded_path.suffix.lower()
    file_size_mb = uploaded_path.stat().st_size / 1024 / 1024
    print(f"[解析] 文件: {original_filename}，大小: {file_size_mb:.1f} MB")

    # ── 阶段1: 格式判断, DOCX 先转为 PDF ──
    # ，再利用 Docling PDF 管线解析（图片提取能力更强）
    phase1_start = time.time()
    if suffix == ".docx":
        pdf_file = uploaded_dir / f"{uploaded_path.stem}.pdf"
        print(f"[解析] 🔄 检测到 DOCX 文件，DOCX 转 PDF...")
        from docx2pdf import convert
        convert(str(uploaded_path), str(pdf_file))
        parse_input_path = pdf_file
    elif suffix == ".pdf":
        print(f"[解析] ✅ 检测到 PDF 文件，直接解析")
        parse_input_path = uploaded_path
    else:
        print(f"[解析] 不支持直接解析 {suffix}")
        raise ValueError(f"不支持直接解析 {suffix}")
    phase1_elapsed = time.time() - phase1_start
    print(f"[解析] ⏱️  阶段1-转化为PDF耗时: {phase1_elapsed:.1f}s")

    # ── 阶段2: PDF -> MD ──
    print(f"[解析] 🔄 正在解析PDF为MD...")
    converter = _get_converter()
    phase2_start = time.time()
    result = converter.convert(str(parse_input_path))
    doc = result.document
    phase2_elapsed = time.time() - phase2_start
    print(f"[解析] ✅ 解析生成Markdown完成 (耗时 {phase2_elapsed:.1f}s)")

    # ── 阶段3: 保存 Markdown + 图片 ──
    print(f"[解析] 🔄 正在保存 Markdown 和图片资源...")
    phase3_start = time.time()
    doc.save_as_markdown(
        md_file,
        artifacts_dir=artifacts_dir,
        image_mode=ImageRefMode.REFERENCED,
    )
    phase3_elapsed = time.time() - phase3_start
    print(f"[解析] ✅ Markdown + 图片保存完成 (耗时 {phase3_elapsed:.1f}s)")

    # ── 阶段4: 构建图片元数据 ──
    phase4_start = time.time()

    with open(md_file, "r", encoding="utf-8") as f:
        markdown = f.read()

    # 收集 artifacts_dir 中的实际图片文件
    actual_files: list[Path] = []
    if artifacts_dir.exists():
        actual_files = artifacts_dir.iterdir() 

    images = []
    for img_path in actual_files:
        images.append(
            ImageMeta(
                image_id=img_path.stem,
                path=str(img_path),
                dirname=str(artifacts_dir)
            )
        )

    picture_count = len(images)
    print(f"[解析] 提取到 {picture_count} 张图片")
    phase4_elapsed = time.time() - phase4_start
    print(f"[解析] ✅ 图片提取完成 (耗时 {phase4_elapsed:.1f}s)")

    elapsed = time.time() - start
    
    print(f"[解析] ✅ 解析完成: {original_filename}")
    print(f"[解析] 图片: {len(images)} 张")
    print(f"[解析] Markdown: {len(markdown)} 字符")
    print(f"[解析] ⏱️  总耗时: {elapsed:.1f}s")
    print(f"[解析] ═══════════════════════════════════")

    return ParseResponse(
        markdown=markdown,
        images=images,
    )
