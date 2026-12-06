import logging
from collections.abc import Iterable, Iterator
from pathlib import Path

from .artifacts import ArtifactRef, iter_jsonl, write_jsonl
from .chunking import create_chunks
from .embeddings import (
    EMBEDDING_VECTOR_SIZE,
    generate_embeddings,
    load_embedding_model,
)
from .extraction import iter_documents
from .indexing import (
    create_collection,
    create_payload_indexes,
    get_qdrant_client,
    upsert_documents,
)
from .preprocessing import preprocess_documents
from .validation import validate_documents


logger = logging.getLogger(__name__)


def extract_documents_to_file(
    source_directory: str,
    output_path: str,
) -> ArtifactRef:
    """Extrai páginas legíveis dos PDFs e grava cada página em um arquivo JSONL.

    Args:
        source_directory: Pasta que contém os PDFs de origem.
        output_path: Caminho do arquivo JSONL desta etapa.

    Returns:
        Referência pequena com o caminho do arquivo e a quantidade de páginas.
    """
    artifact = write_jsonl(output_path, iter_documents(source_directory))
    # Interrompe cedo para não gerar chunks e embeddings vazios em etapas seguintes.
    if not artifact["records"]:
        raise ValueError(f"No readable PDF pages found in {source_directory}")

    logger.info("Extracted %s PDF pages", artifact["records"])
    return artifact


def preprocess_documents_to_file(
    input_path: str,
    output_path: str,
) -> ArtifactRef:
    """Limpa o texto extraído e persiste o resultado sem carregar o arquivo todo.

    Args:
        input_path: JSONL produzido pela etapa de extração.
        output_path: Caminho do JSONL com o texto pré-processado.

    Returns:
        Referência do arquivo produzido e quantidade de registros gravados.
    """
    def processed_documents() -> Iterator[dict]:
        """Lê páginas uma a uma e produz apenas as páginas com texto útil."""
        # Cada documento é tratado isoladamente para manter o processamento em streaming.
        for document in iter_jsonl(input_path):
            yield from preprocess_documents([document])

    artifact = write_jsonl(output_path, processed_documents())
    logger.info("Preprocessed %s PDF pages", artifact["records"])
    return artifact


def create_chunks_to_file(input_path: str,output_path: str,) -> ArtifactRef:
    """Divide cada página pré-processada em chunks e salva-os em JSONL.

    Args:
        input_path: JSONL produzido pela etapa de pré-processamento.
        output_path: Caminho do JSONL que receberá os chunks.

    Returns:
        Referência do arquivo e quantidade de chunks criados.
    """
    def document_chunks() -> Iterator[dict]:
        """Gera chunks página por página para limitar o uso de memória."""
        # Uma página por vez evita carregar todas as páginas ao dividir o texto.
        for document in iter_jsonl(input_path):
            yield from create_chunks([document])

    artifact = write_jsonl(output_path, document_chunks())
    # Não deixa uma etapa vazia parecer bem-sucedida para o Airflow.
    if not artifact["records"]:
        raise ValueError("No chunks were created from the source documents")

    logger.info("Created %s text chunks", artifact["records"])
    return artifact


def _batches(records: Iterable[dict], batch_size: int) -> Iterator[list[dict]]:
    """Agrupa registros em lotes limitados para chamadas ao modelo."""
    batch = []
    # Emite um lote completo assim que atinge o limite configurado.
    for record in records:
        batch.append(record)
        if len(batch) == batch_size:
            yield batch
            batch = []

    # O último lote pode conter menos itens que batch_size.
    if batch:
        yield batch


def generate_embeddings_to_file(input_path: str,output_path: str,batch_size: int = 32,) -> ArtifactRef:
    """Gera embeddings dos chunks em lotes e persiste texto, metadados e vetores.

    Args:
        input_path: JSONL produzido pela etapa de chunking.
        output_path: Caminho do JSONL que receberá os embeddings.
        batch_size: Quantidade máxima de textos enviada ao Ollama por chamada.

    Returns:
        Referência do arquivo produzido e quantidade de vetores gerados.
    """
    model = load_embedding_model()

    def embedded_chunks() -> Iterator[dict]:
        """Lê os chunks em lotes e produz os respectivos vetores."""
        # Mantém apenas um lote e sua resposta na memória durante a inferência.
        for batch in _batches(iter_jsonl(input_path), batch_size):
            yield from generate_embeddings(batch, model, batch_size=batch_size)

    artifact = write_jsonl(output_path, embedded_chunks())
    # Falhar aqui evita que validação/indexação operem sobre arquivo vazio.
    if not artifact["records"]:
        raise ValueError("No embeddings were generated")

    logger.info("Generated %s embeddings", artifact["records"])
    return artifact


def validate_embeddings_file(input_path: str) -> ArtifactRef:
    """Valida dimensões, valores e metadados dos vetores persistidos.
    Args:
        input_path: JSONL produzido pela etapa de embeddings.

    Returns:
        A mesma referência do arquivo após sua validação.
    """
    # Valida por streaming e relê o arquivo para contar sem manter os vetores em memória.
    validate_documents(iter_jsonl(input_path),vector_size=EMBEDDING_VECTOR_SIZE,)
    artifact = {"path": input_path, "records": sum(1 for _ in iter_jsonl(input_path))}
    logger.info("Validated %s embeddings", artifact["records"])
    return artifact


def index_embeddings_file(input_path: str,collection_name: str,vector_size: int = EMBEDDING_VECTOR_SIZE,) -> dict[str, int | str]:
    """Cria a coleção/índices necessários e envia os vetores ao Qdrant.

    Args:
        input_path: JSONL validado com texto, metadados e embeddings.
        collection_name: Nome da coleção Qdrant que receberá os pontos.
        vector_size: Dimensão esperada para os embeddings.

    Returns:
        Resumo pequeno com o nome da coleção e a quantidade indexada.
    """
    client = get_qdrant_client()
    create_collection(client, collection_name, vector_size)
    create_payload_indexes(client, collection_name)

    indexed_points = upsert_documents(
        client,
        collection_name,
        iter_jsonl(input_path),
    )
    logger.info(
        "Indexed %s vectors into Qdrant collection %s",
        indexed_points,
        collection_name,
    )
    return {"collection": collection_name,"indexed_points": indexed_points,}


def next_artifact_path(artifact_directory: str, filename: str) -> str:
    """Monta o caminho de um artefato dentro da pasta da execução atual."""
    return str(Path(artifact_directory) / filename)
