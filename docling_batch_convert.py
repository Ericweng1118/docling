import json
import logging
import time
from collections.abc import Iterable
from pathlib import Path

import yaml
from docling_core.types.doc import ImageRefMode

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.document import ConversionResult
# 引入 PDF 管線與格式配置選項
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

_log = logging.getLogger(__name__)

USE_V2 = True


def export_documents(
    conv_results: Iterable[ConversionResult],
    output_dir: Path,
):
    output_dir.mkdir(parents=True, exist_ok=True)

    success_count = 0
    failure_count = 0
    partial_success_count = 0

    for conv_res in conv_results:
        if conv_res.status == ConversionStatus.SUCCESS:
            success_count += 1
            doc_filename = conv_res.input.file.stem

            if USE_V2:
                # 1. 儲存為 JSON 格式
                conv_res.document.save_as_json(
                    output_dir / f"{doc_filename}.json",
                    image_mode=ImageRefMode.PLACEHOLDER,
                )
                # 2. 儲存為 HTML 格式（會包含嵌入圖片）
                conv_res.document.save_as_html(
                    output_dir / f"{doc_filename}.html",
                    image_mode=ImageRefMode.EMBEDDED,
                )
                # 3. 儲存為 Doctags 標籤純文字格式
                conv_res.document.save_as_doctags(
                    output_dir / f"{doc_filename}.doctags.txt"
                )
                # 4. 儲存為 Markdown 格式（最推薦餵給 LLM 用的格式）
                conv_res.document.save_as_markdown(
                    output_dir / f"{doc_filename}.md",
                    image_mode=ImageRefMode.PLACEHOLDER,
                )
                # 5. 儲存為一般的文字檔（移除了過時的 strict_text 參數，避免警告）
                conv_res.document.save_as_markdown(
                    output_dir / f"{doc_filename}.txt",
                    image_mode=ImageRefMode.PLACEHOLDER,
                )

        elif conv_res.status == ConversionStatus.PARTIAL_SUCCESS:
            _log.info(f"Document {conv_res.input.file} was partially converted.")
            partial_success_count += 1
        else:
            _log.info(f"Document {conv_res.input.file} failed to convert.")
            failure_count += 1

    return success_count, partial_success_count, failure_count


def main():
    logging.basicConfig(level=logging.INFO)

    # ==================== 自訂路徑設定區 ====================
    INPUT_FOLDER = Path("docling_input")
    OUTPUT_FOLDER = Path("docling_output")
    # =======================================================

    if not INPUT_FOLDER.exists():
        _log.error(f"找不到輸入資料夾：{INPUT_FOLDER}，請先建立此資料夾並放入檔案。")
        return

    # 1. 定義 Docling 支援的所有常見副檔名（大小寫通吃）
    SUPPORTED_EXTENSIONS = {
        ".pdf", 
        ".docx", ".docm", ".dotx", ".dotm", 
        ".pptx", ".pptm", ".potx", ".potm", 
        ".xlsx", ".xlsm", ".xltx", ".xltm",
        ".html", ".htm", ".xhtml",
        ".md", ".markdown",
        ".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"
    }

    # 2. 自動搜集符合支援副檔名的所有檔案
    input_doc_paths = []
    for file_path in INPUT_FOLDER.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
            input_doc_paths.append(file_path)

    if not input_doc_paths:
        _log.warning(f"在 {INPUT_FOLDER} 裡面沒有找到任何支援的文件檔案！")
        return

    _log.info(f"成功找到 {len(input_doc_paths)} 個支援的文件，準備開始轉換...")

    # 3. 初始化 PDF 專用的管線參數，開啟頁面圖片生成（可解析 PDF 內的圖表與圖片）
    pipeline_options = PdfPipelineOptions()
    pipeline_options.generate_page_images = True

    # 4. 初始化 DocumentConverter，並將 PDF 格式綁定上面設定的管線參數
    # 其他格式（Word, PPT 等）則會自動使用 Docling 預設的高效解析配置
    doc_converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
        }
    )

    start_time = time.time()

    # 5. 執行批次轉換
    conv_results = doc_converter.convert_all(
        input_doc_paths,
        raises_on_error=False,
    )

    # 6. 匯出成果至指定的輸出資料夾
    _success_count, _partial_success_count, failure_count = export_documents(
        conv_results, output_dir=OUTPUT_FOLDER
    )

    end_time = time.time() - start_time
    _log.info(f"所有文件轉換完成！總耗時: {end_time:.2f} 秒。")
    _log.info(f"輸出成果已儲存至：{OUTPUT_FOLDER}")

    if failure_count > 0:
        _log.error(f"本次執行中有 {failure_count} 個檔案轉換失敗。")


if __name__ == "__main__":
    main()