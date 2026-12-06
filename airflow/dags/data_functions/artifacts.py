import json
from pathlib import Path
from typing import Iterable, Iterator, TypedDict


class ArtifactRef(TypedDict):
    """Referência leve enviada pelo XCom para um artefato salvo em disco."""

    path: str
    records: int


def iter_jsonl(path: str | Path) -> Iterator[dict]:
    """Lê registros JSONL um por vez e informa a linha se o arquivo for inválido.

    Args:
        path: Caminho local do arquivo JSON Lines.

    Yields:
        Um dicionário decodificado por linha.
    """
    artifact_path = Path(path)

    with artifact_path.open("r", encoding="utf-8") as artifact:
        # A leitura linha a linha evita carregar todo o artefato na memória.
        for line_number, line in enumerate(artifact, start=1):
            try:
                yield json.loads(line)
            except json.JSONDecodeError as error:
                # Indica o ponto exato do arquivo que precisa ser corrigido.
                raise ValueError(
                    f"Invalid JSONL in {artifact_path} at line {line_number}"
                ) from error


def write_jsonl(path: str | Path, records: Iterable[dict]) -> ArtifactRef:
    """Grava registros JSONL e retorna somente o caminho e a contagem.

    O arquivo temporário é renomeado ao final para evitar deixar um artefato
    incompleto caso a escrita falhe.

    Args:
        path: Caminho de destino do arquivo.
        records: Registros que serão serializados, aceitando iteráveis.

    Returns:
        Referência pequena adequada para ser retornada por uma task do Airflow.
    """
    artifact_path = Path(path)
    # Garante que a pasta exista mesmo na primeira execução do pipeline.
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    # Escreve em temporário para só publicar o artefato quando estiver completo.
    temporary_path = artifact_path.with_name(f"{artifact_path.name}.tmp")
    record_count = 0

    with temporary_path.open("w", encoding="utf-8", newline="\n") as artifact:
        # Itera os registros para permitir escrever dados sem montar outra lista.
        for record in records:
            artifact.write(
                json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"
            )
            record_count += 1

    # Substitui o arquivo final de forma atômica após concluir a serialização.
    temporary_path.replace(artifact_path)
    return {"path": str(artifact_path), "records": record_count}
