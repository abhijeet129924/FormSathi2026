
import pymupdf
import pytesseract

from pathlib import Path
from PIL import Image
from io import BytesIO


def extract_pdf_text(file_path: str) -> dict:
    """Extract text from a PDF, using OCR when necessary."""

    document = pymupdf.open(file_path)
    pages = []
    methods = set()

    try:
        for page in document:
            text = page.get_text("text").strip()

            if len(text) < 30:
                pixmap = page.get_pixmap(dpi=200)
                image = Image.open(BytesIO(pixmap.tobytes("png")))
                text = pytesseract.image_to_string(image, lang="eng")
                methods.add("ocr")
            else:
                methods.add("pymupdf")

            pages.append(text)

    finally:
        document.close()

    return {
        "text": "\n\n".join(pages).strip(),
        "pages": len(pages),
        "method": "hybrid" if len(methods) > 1 else (
            next(iter(methods)) if methods else "none"
        ),
    }
