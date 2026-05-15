"""
File parser — extract text from PDF, Markdown, and plain text files.
Uses pypdf for PDFs (pure Python, no subprocess).
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_text(filepath: str) -> str:
    """Extract plain text from a file based on its extension."""
    path = Path(filepath)
    ext  = path.suffix.lower()

    if ext == ".txt":
        return _read_txt(path)
    elif ext in (".md", ".markdown"):
        return _read_md(path)
    elif ext == ".pdf":
        return _read_pdf(path)
    else:
        logger.warning("Unsupported file type: %s", ext)
        return ""


def _read_txt(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        logger.error("TXT read error: %s", e)
        return ""


def _read_md(path: Path) -> str:
    """Read markdown — strip common syntax for cleaner embedding."""
    try:
        import re
        text = path.read_text(encoding="utf-8", errors="replace")
        # Strip markdown syntax for better embedding quality
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)   # headings
        text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)                  # bold
        text = re.sub(r"\*(.+?)\*",     r"\1", text)                  # italic
        text = re.sub(r"`{1,3}[^`]*`{1,3}", "", text)                 # code
        text = re.sub(r"!\[.*?\]\(.*?\)", "", text)                    # images
        text = re.sub(r"\[(.+?)\]\(.*?\)", r"\1", text)               # links
        text = re.sub(r"^[-*+]\s+", "", text, flags=re.MULTILINE)     # bullets
        return text
    except Exception as e:
        logger.error("MD read error: %s", e)
        return ""


def _read_pdf(path: Path) -> str:
    """Extract text from PDF using pypdf."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages  = []
        for i, page in enumerate(reader.pages):
            try:
                text = page.extract_text()
                if text:
                    pages.append(f"--- Page {i+1} ---\n{text}")
            except Exception as pe:
                logger.warning("Page %d extraction failed: %s", i, pe)
        return "\n\n".join(pages)
    except ImportError:
        logger.error("pypdf not installed. Install it with: pip install pypdf")
        return ""
    except Exception as e:
        logger.error("PDF read error: %s", e)
        return ""
