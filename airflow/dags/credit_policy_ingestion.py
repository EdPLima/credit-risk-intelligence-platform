import hashlib
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

import pendulum
from airflow.sdk import dag, task

from data_functions.ingestion_pipeline import (
    create_chunks_to_file,
    extract_documents_to_file,
    generate_embeddings_to_file,
    index_embeddings_file,
    next_artifact_path,
    preprocess_documents_to_file,
    validate_embeddings_file,
)

# Sem agenda automática: a ingestão é disparada manualmente no Airflow.
@dag(
    dag_id="credit_policy_ingestion",
    description="Extract, prepare, embed, validate, and index credit policy PDFs.",
    schedule=None,
    start_date=pendulum.datetime(2026, 1, 1, tz="UTC"),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["credit-risk", "rag", "ingestion"],
)

def credit_policy_ingestion():
    """Declara a DAG e encadeia as etapas de ingestão como tasks do Airflow."""

    @task
    def prepare_run(**context: Any) -> dict[str, str]:
        """Prepara caminhos específicos para os dados de uma execução da DAG."""
        run_id = context["run_id"]
        # O hash evita caracteres especiais do run_id em caminhos no Windows/volumes.
        run_key = hashlib.sha256(run_id.encode("utf-8")).hexdigest()[:20]
        data_directory = Path(os.getenv("AIRFLOW_DATA_DIR", "/opt/airflow/data"))
        artifact_directory = (
            data_directory / "work" / "credit_policy_ingestion" / run_key
        )
        # Execuções diferentes não sobrescrevem os artefatos umas das outras.
        artifact_directory.mkdir(parents=True, exist_ok=True)

        return {
            "source_directory": os.getenv(
                "POLICY_DOCUMENTS_DIR",
                "/opt/airflow/data/source",
            ),
            "artifact_directory": str(artifact_directory),
            "collection_name": os.getenv(
                "QDRANT_COLLECTION",
                "credit-policy-documents",
            ),
        }

    @task
    def extract(run: dict[str, str]) -> dict[str, str | int]:
        """Extrai as páginas dos PDFs e retorna uma referência ao JSONL."""
        return extract_documents_to_file(
            run["source_directory"],
            next_artifact_path(run["artifact_directory"], "extracted.jsonl"),
        )

    @task
    def preprocess(artifact: dict[str, str | int]) -> dict[str, str | int]:
        """Limpa o texto do arquivo produzido pela extração."""
        return preprocess_documents_to_file(
            str(artifact["path"]),
            str(Path(str(artifact["path"])).with_name("preprocessed.jsonl")),
        )

    @task
    def chunk(artifact: dict[str, str | int]) -> dict[str, str | int]:
        """Divide o texto pré-processado em chunks para busca semântica."""
        return create_chunks_to_file(
            str(artifact["path"]),
            str(Path(str(artifact["path"])).with_name("chunks.jsonl")),
        )

    @task
    def embed(artifact: dict[str, str | int]) -> dict[str, str | int]:
        """Gera embeddings e salva os vetores em um novo artefato JSONL."""
        return generate_embeddings_to_file(
            str(artifact["path"]),
            str(Path(str(artifact["path"])).with_name("embeddings.jsonl")),
        )

    @task
    def validate(artifact: dict[str, str | int]) -> dict[str, str | int]:
        """Confere a integridade dos embeddings antes de enviá-los ao Qdrant."""
        return validate_embeddings_file(str(artifact["path"]))

    @task
    def index(artifact: dict[str, str | int],run: dict[str, str],) -> dict[str, int | str]:
        """Indexa os vetores validados e retorna um resumo da operação."""
        return index_embeddings_file(str(artifact["path"]),run["collection_name"],)

    # Passar o resultado de uma task à próxima cria as dependências no grafo da DAG.
    run = prepare_run()
    extracted = extract(run)
    preprocessed = preprocess(extracted)
    chunks = chunk(preprocessed)
    embeddings = embed(chunks)
    validated = validate(embeddings)
    index(validated, run)

credit_policy_ingestion()
