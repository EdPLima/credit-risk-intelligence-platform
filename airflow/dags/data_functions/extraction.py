from collections.abc import Iterator
from pathlib import Path
from pypdf import PdfReader


def iter_pdf_pages(file_path: Path) -> Iterator[dict]:
    """Produz texto e metadados para cada página legível de um PDF."""
    reader = PdfReader(file_path)

    # Mantém apenas páginas com texto extraível; páginas escaneadas exigiriam OCR.
    for page_number, page in enumerate(reader.pages):
        text = page.extract_text()
        if text and text.strip():
            yield {
                "text": text,
                "metadata": {
                    "source": file_path.name,
                    "page": page_number + 1,
                },
            }


def extract_pdf(file_path: Path) -> list[dict]:
    """Retorna em uma lista as páginas legíveis de um único PDF."""
    return list(iter_pdf_pages(file_path))


def iter_documents(directory: str) -> Iterator[dict]:
    """Percorre recursivamente uma pasta e produz páginas de todos os PDFs."""
    # A iteração permite gravar cada página sem manter todos os PDFs na memória.
    for file_path in Path(directory).rglob("*.pdf"):
        yield from iter_pdf_pages(file_path)


def load_documents(directory: str) -> list[dict]:
    """Carrega em memória todas as páginas legíveis dos PDFs da pasta."""
    return list(iter_documents(directory))