import os
from collections.abc import Iterable
from qdrant_client import QdrantClient
from qdrant_client import models
from uuid import uuid5, NAMESPACE_URL


def get_qdrant_client() -> QdrantClient:
    """Conecta ao cluster indicado por QDRANT_URL e usa a chave opcional."""
    url = os.getenv("QDRANT_URL")
    # Falha cedo com uma mensagem clara em vez de tentar conectar sem endpoint.
    if not url:
        raise RuntimeError("QDRANT_URL must be configured")

    return QdrantClient(
        url=url,
        api_key=os.getenv("QDRANT_API_KEY") or None,
    )


def create_collection(client: QdrantClient,collection_name: str,vector_size: int = 1024) -> None:
    """Cria a coleção vetorial se ela ainda não existir."""

    # Evita recriar a coleção quando uma execução anterior já a provisionou.
    if not client.collection_exists(collection_name):

        client.create_collection(
            collection_name=collection_name,
            vectors_config=models.VectorParams(size=vector_size,distance=models.Distance.COSINE),
            hnsw_config=models.HnswConfigDiff(m=16,ef_construct=100)
        )

def create_payload_indexes(client: QdrantClient,collection_name: str) -> None:
    """Cria índices para filtrar resultados por origem e página do PDF."""

    client.create_payload_index(
        collection_name=collection_name,
        field_name="source",
        field_schema=models.PayloadSchemaType.KEYWORD
    )

    client.create_payload_index(
        collection_name=collection_name,
        field_name="page",
        field_schema=models.PayloadSchemaType.INTEGER
    )

def upsert_documents(
    client: QdrantClient,
    collection_name: str,
    documents: Iterable[dict],
    batch_size: int = 128
) -> int:
    """Envia documentos ao Qdrant em lotes, sem acumular todos os pontos.

    Args:
        client: Cliente conectado ao Qdrant.
        collection_name: Coleção de destino.
        documents: Iterável com texto, metadados e embedding de cada chunk.
        batch_size: Quantidade máxima de pontos enviada por chamada.

    Returns:
        Número total de pontos confirmados pelo cliente Qdrant.
    """
    indexed_points = 0
    points = []

    # Gera IDs determinísticos para que reexecutar a ingestão atualize os mesmos pontos.
    for document in documents:
        metadata = document["metadata"]
        identifier = (
            f"{metadata['source']}:"
            f"{metadata['page']}:"
            f"{metadata['chunk_index']}"
        )
        point_id = str(uuid5(NAMESPACE_URL, identifier))
        points.append(
            models.PointStruct(
                id=point_id,
                vector=document["embedding"],
                payload={
                    **metadata,
                    "text": document["text"],
                },
            )
        )

        # Envia lotes limitados para controlar memória e tamanho das requisições.
        if len(points) == batch_size:
            client.upsert(
                collection_name=collection_name,
                points=points,
                wait=True,
            )
            indexed_points += len(points)
            points = []

    # Envia também o último lote, que pode ser menor que batch_size.
    if points:
        client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )
        indexed_points += len(points)

    return indexed_points