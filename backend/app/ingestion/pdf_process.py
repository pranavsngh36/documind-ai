"""Resource-bounded Linux PDF subprocess; not a complete hostile-code sandbox."""

import json
import subprocess
import sys

from app.core.config import Settings
from app.ingestion.extract import IngestionError, Page, extract_pages


def bounded_extract(content: bytes, mime: str, settings: Settings) -> list[Page]:
    if mime == "text/plain":
        return extract_pages(content, mime, settings)
    if not sys.platform.startswith("linux"):
        raise IngestionError("pdf_isolation_requires_linux")
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "app.ingestion.pdf_process",
                str(settings.max_pdf_pages),
                str(settings.max_document_chars),
            ],
            input=content,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=25,
            check=False,
            env={"PATH": "/usr/bin:/bin", "PYTHONUNBUFFERED": "1"},
        )
    except subprocess.TimeoutExpired:
        raise IngestionError("pdf_parse_timeout") from None
    if result.returncode or len(result.stdout) > 26_000_000:
        raise IngestionError("pdf_resource_limit")
    try:
        data = json.loads(result.stdout)
        if "error" in data:
            raise IngestionError(data["error"])
        pages = [Page(i, text) for i, text in enumerate(data["pages"], 1)]
        if (
            len(pages) > settings.max_pdf_pages
            or sum(len(p.text) for p in pages) > settings.max_document_chars
        ):
            raise IngestionError("pdf_resource_limit")
        return pages
    except (ValueError, KeyError, TypeError):
        raise IngestionError("invalid_pdf") from None


def child():
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    settings = Settings(
        _env_file=None, max_pdf_pages=int(sys.argv[1]), max_document_chars=int(sys.argv[2])
    )
    try:
        pages = extract_pages(sys.stdin.buffer.read(), "application/pdf", settings)
        print(json.dumps({"pages": [p.text for p in pages]}))
    except IngestionError as exc:
        print(json.dumps({"error": exc.code}))


if __name__ == "__main__":
    child()
