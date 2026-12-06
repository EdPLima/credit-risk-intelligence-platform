import os

from ollama import Client


EMBEDDING_VECTOR_SIZE = 1024


def load_embedding_model() -> Client:
    """Cria o cliente Ollama usando a URL definida no ambiente."""
    return Client(host=os.getenv("OLLAMA_URL", "http://localhost:11434"))


def generate_embeddings(chunks: list[dict],model: Client,batch_size: int = 32) -> list[dict]:
    """Gera vetores para os textos e os adiciona aos respectivos chunks.

    Args:
        chunks: Trechos de texto e seus metadados.
        model: Cliente conectado ao serviço Ollama.
        batch_size: Quantidade de textos por chamada ao modelo.

    Returns:
        Os chunks recebidos, agora contendo também o campo ``embedding``.
    """
    model_name = os.getenv("OLLAMA_EMBEDDING_MODEL", "bge-m3")
    embedded_documents = []

    # Limita cada chamada ao Ollama ao tamanho do lote configurado.
    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]
        response = model.embed(
            model=model_name,
            input=[chunk["text"] for chunk in batch],
        )

        # Associa cada vetor ao chunk correspondente; strict detecta respostas incompletas.
        embedded_documents.extend(
            {
                **chunk,
                "embedding": embedding,
            }
            for chunk, embedding in zip(batch, response.embeddings, strict=True)
        )

    return embedded_documents