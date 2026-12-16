import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def extract_text(file) -> str:
    """Plain text of an uploaded PDF or HTML file, for search and the agent."""
    suffix = Path(file.name).suffix.lower()
    try:
        file.open("rb")
        file.seek(0)
        if suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(file)
            return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
        if suffix in {".html", ".htm"}:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(file.read(), "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            return " ".join(soup.get_text(" ").split())
    except Exception:
        logger.exception("Could not extract text from %s", file.name)
    finally:
        try:
            file.seek(0)
        except Exception:  # noqa: S110
            pass
    return ""
