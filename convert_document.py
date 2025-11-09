import logging
import tempfile
import uuid
from pathlib import Path

import streamlit as st
from docling_core.types.doc import ImageRefMode

from docling_service import DoclingConversionService


DEFAULT_IMAGE_MODE = ImageRefMode.EMBEDDED
DEFAULT_IMAGES_SCALE = 1.0
RESULTS_DIR = Path(__file__).parent / "results"


@st.cache_resource(show_spinner=False)
def _get_service(image_scale: float) -> DoclingConversionService:
    return DoclingConversionService(
        images_scale=image_scale,
        image_mode=DEFAULT_IMAGE_MODE,
    )


def _convert_document(uploaded_file, image_scale: float) -> Path:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir) / uploaded_file.name
        tmp_path.write_bytes(uploaded_file.getbuffer())

        service = _get_service(image_scale=image_scale)
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)

        output_name = f"{Path(uploaded_file.name).stem}_{uuid.uuid4().hex[:8]}.md"
        destination = RESULTS_DIR / output_name

        service.convert_to_markdown(
            tmp_path,
            destination=destination,
            overwrite=True,
        )

    return destination


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s - %(message)s",
    )

    st.set_page_config(page_title="Docling Markdown Converter", layout="wide")
    st.title("Docling Markdown Converter")
    st.write(
        "Upload a document (PDF, DOCX, TXT, …) and Docling will convert it to Markdown "
        "with base64-embedded images for LLM-friendly consumption."
    )

    with st.sidebar:
        st.header("Conversion Settings")
        image_scale = st.slider(
            "PDF image scale",
            min_value=0.5,
            max_value=3.0,
            value=DEFAULT_IMAGES_SCALE,
            step=0.25,
            help="Lower values speed up conversion; higher values produce higher-resolution images.",
        )

    uploaded_file = st.file_uploader(
        "Choose a document",
        type=[
            "pdf",
            "doc",
            "docx",
            "txt",
            "ppt",
            "pptx",
            "xls",
            "xlsx",
            "html",
            "md",
        ],
    )

    if uploaded_file is None:
        st.info("Upload a document to begin.")
        return

    if st.button("Convert to Markdown", type="primary"):
        with st.spinner("Converting…"):
            try:
                destination = _convert_document(
                    uploaded_file=uploaded_file,
                    image_scale=image_scale,
                )
            except Exception as exc:  # pragma: no cover - interactive UI
                logging.getLogger("convert_document").error("Conversion failed: %s", exc)
                st.error(f"Conversion failed: {exc}")
                return

        st.success(f"Conversion complete. Saved to {destination}")
        markdown = destination.read_text(encoding="utf-8")
        st.download_button(
            label="Download Markdown",
            data=markdown,
            file_name=destination.name,
            mime="text/markdown",
        )
        st.subheader("Preview")
        st.code(markdown, language="markdown")


if __name__ == "__main__":  # pragma: no cover - interactive UI
    main()

