from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, Union

from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling_core.types.doc import ImageRefMode


class DoclingConversionService:
    """Singleton service that converts documents to Markdown with embedded images."""

    _instance: Optional["DoclingConversionService"] = None

    def __new__(cls, *args, **kwargs) -> "DoclingConversionService":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        *,
        images_scale: float = 2.0,
        image_mode: ImageRefMode = ImageRefMode.EMBEDDED,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        if getattr(self, "_initialized", False):
            return

        self._logger = logger or logging.getLogger(self.__class__.__name__)
        self._image_mode = image_mode

        pdf_pipeline_options = PdfPipelineOptions()
        # Disable OCR for faster conversion of born-digital PDFs.
        # Remove the next line or set it to True to re-enable OCR.
        pdf_pipeline_options.do_ocr = False
        pdf_pipeline_options.images_scale = images_scale
        pdf_pipeline_options.generate_page_images = True
        pdf_pipeline_options.generate_picture_images = True

        self._converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_pipeline_options)
            }
        )

        self._initialized = True

    def convert_to_markdown(
        self,
        source: Union[str, Path],
        *,
        destination: Optional[Union[str, Path]] = None,
        overwrite: bool = True,
    ) -> Path:
        """Convert the input file to Markdown with embedded base64 images."""

        source_path = Path(source).expanduser().resolve()
        if not source_path.exists():
            raise FileNotFoundError(f"Source file does not exist: {source_path}")

        if destination is None:
            try:
                destination_path = source_path.with_suffix(".md")
            except ValueError:
                destination_path = source_path.parent / f"{source_path.name}.md"
        else:
            destination_path = Path(destination).expanduser().resolve()

        if destination_path.exists() and not overwrite:
            raise FileExistsError(
                f"Destination file already exists: {destination_path}"
            )

        conv_result = self._converter.convert(str(source_path))
        if conv_result.status is ConversionStatus.PARTIAL_SUCCESS:
            self._logger.warning(
                "Docling reported partial success when converting %s", source_path
            )
        elif conv_result.status is not ConversionStatus.SUCCESS:
            raise RuntimeError(
                f"Docling conversion failed with status {conv_result.status}: {source_path}"
            )

        doc = conv_result.document
        origin_name = doc.origin.filename if doc.origin and doc.origin.filename else source_path.name

        page_markdowns: list[str] = []
        for page_no in sorted(doc.pages):
            page_header = f"<!-- page {page_no} | source: {origin_name} -->"
            page_body = doc.export_to_markdown(
                page_no=page_no,
                image_mode=self._image_mode,
            )
            page_markdowns.append("\n".join((page_header, page_body)))

        markdown = "\n\n<!-- page break -->\n\n".join(page_markdowns)

        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_path.write_text(markdown, encoding="utf-8")

        self._logger.info(
            "Converted %s to Markdown with embedded images at %s",
            source_path,
            destination_path,
        )

        return destination_path


