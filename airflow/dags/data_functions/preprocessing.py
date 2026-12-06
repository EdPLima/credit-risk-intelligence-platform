import re

def clean_text(text: str) -> str:
    """Remove caracteres nulos e espaços repetidos de um texto."""

    # Padroniza espaços e quebras de linha antes de dividir o conteúdo em chunks.
    text = text.replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def preprocess_documents(documents: list[dict]) -> list[dict]:
    """Limpa páginas extraídas e descarta aquelas sem texto após a limpeza.

    Os metadados originais, como nome do PDF e número da página, são preservados.
    """

    processed = []

    # Mantém somente páginas que ainda têm conteúdo depois da limpeza.
    for document in documents:

        text = clean_text(document["text"])

        if text:
            processed.append({"text": text,"metadata": document["metadata"]})

    return processed