import math
from collections.abc import Iterable


def validate_documents(documents: Iterable[dict], vector_size: int = 1024) -> None:
    """Interrompe a ingestão se algum texto, vetor ou metadado for inválido.

    Args:
        documents: Iterável de chunks já enriquecidos com embeddings.
        vector_size: Dimensão que cada vetor deve possuir.

    Raises:
        ValueError: Quando há dados vazios, dimensão incorreta, valores não
            finitos, metadados ausentes ou nenhum documento para validar.
    """
    document_count = 0
    # Valida um registro por vez para funcionar também com leitores em streaming.
    for document in documents:
        document_count += 1

        # Impede que chunks vazios ou sem vetores cheguem ao índice vetorial.
        if not document.get("text", "").strip():
            raise ValueError("Empty document")

        embedding = document.get("embedding")

        # Sem vetor não há como indexar o chunk na coleção de busca.
        if embedding is None:
            raise ValueError("Missing embedding")

        # O tamanho precisa coincidir com o schema da coleção Qdrant.
        if len(embedding) != vector_size:
            raise ValueError("Invalid vector dimension")

        # Qdrant não deve receber NaN ou infinito como coordenadas do vetor.
        if not all(math.isfinite(x) for x in embedding):
            raise ValueError("Invalid vector values")

        if not document.get("metadata"):
            raise ValueError("Missing metadata")

    # Um arquivo vazio não pode ser considerado uma ingestão bem-sucedida.
    if not document_count:
        raise ValueError("No embedded documents to validate")