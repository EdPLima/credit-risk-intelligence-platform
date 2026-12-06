from langchain_text_splitters import (RecursiveCharacterTextSplitter)


def create_chunks(documents: list[dict],chunk_size: int = 1000,chunk_overlap: int = 150) -> list[dict]:
    """Divide o texto de cada documento em trechos menores com metadados.

    Args:
        documents: Páginas pré-processadas, cada uma com texto e metadados.
        chunk_size: Tamanho máximo de cada trecho, em caracteres.
        chunk_overlap: Sobreposição entre trechos consecutivos.

    Returns:
        Lista de chunks; cada chunk mantém a origem, a página e seu índice.
    """

    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size,chunk_overlap=chunk_overlap)
    chunks = []

    # Processa cada página separadamente para manter a origem dos seus trechos.
    for document in documents:

        texts = splitter.split_text(document["text"])

        # O índice identifica a posição do trecho dentro da página de origem.
        for index, text in enumerate(texts):

            chunks.append({
                "text": text,
                "metadata": {
                    **document["metadata"],
                    "chunk_index": index
                }
            })

    return chunks