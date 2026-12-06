# Tratamento de dados da ingestão de políticas de crédito

Este documento explica o fluxo que transforma PDFs de políticas de crédito em vetores pesquisáveis no Qdrant. A implementação está na DAG [`credit_policy_ingestion.py`](../airflow/dags/credit_policy_ingestion.py) e nos módulos de [`data_functions`](../airflow/dags/data_functions/).

## Escopo do fluxo

O fluxo trata documentos PDF de políticas e normas. Ele **não** consulta o PostgreSQL institucional nem combina os documentos com as respostas do LightGBM. A recuperação RAG, o reranking e o agente LangGraph também não fazem parte desta ingestão.

```text
PDFs
  -> extração de páginas
  -> limpeza do texto
  -> divisão em chunks
  -> geração de embeddings
  -> validação
  -> indexação no Qdrant
```

Cada etapa é uma task do Airflow. Se uma etapa falhar, o Airflow registra a falha e aplica a política de retry configurada na DAG.

## Etapas de tratamento

| Etapa | O que acontece | Saída |
|---|---|---|
| Preparação da execução | Cria um diretório de trabalho identificado por um hash do `run_id` e define os caminhos e a coleção de destino. | Referências para a origem, os artefatos e a coleção. |
| Extração | Percorre os PDFs e extrai texto página a página. Páginas sem texto extraível são ignoradas. Cada registro preserva o nome do arquivo (`source`) e o número da página (`page`, começando em 1). | `extracted.jsonl` |
| Pré-processamento | Remove caracteres nulos, reduz sequências repetidas de espaços e quebras de linha e descarta páginas vazias após a limpeza. Os metadados são preservados. | `preprocessed.jsonl` |
| Chunking | Divide cada página usando `RecursiveCharacterTextSplitter`, com `chunk_size=1000` e `chunk_overlap=150`. O tamanho é contado em caracteres; chunks não atravessam páginas. Cada um recebe `chunk_index`. | `chunks.jsonl` |
| Embeddings | Envia ao Ollama somente o texto dos chunks, em lotes de até 32, usando `OLLAMA_EMBEDDING_MODEL` (padrão `bge-m3`). A resposta é associada ao chunk correspondente e o vetor é incluído no registro. | `embeddings.jsonl` |
| Validação | Confere se texto e metadados existem, se há embedding, se cada vetor tem 1024 valores finitos e se o arquivo contém registros. | Referência ao JSONL validado. |
| Indexação | Garante a coleção no Qdrant, cria índices de payload para `source` e `page`, monta os pontos e envia lotes de até 128. | Resumo com o nome da coleção e a quantidade indexada. |

O registro final de cada chunk contém o texto, os metadados de origem e o embedding. Na indexação, texto e metadados são armazenados no payload do ponto do Qdrant.

## Persistência e comunicação entre tasks

Os artefatos ficam em um diretório próprio para cada execução, abaixo de `airflow/data/work/credit_policy_ingestion/`. Assim, páginas, chunks e embeddings podem ser inspecionados sem transportar seus conteúdos pelo Airflow.

Os arquivos são JSON Lines: cada linha contém um registro JSON. `iter_jsonl()` lê uma linha por vez e `write_jsonl()` grava os registros incrementalmente. A gravação usa um arquivo temporário com extensão `.tmp` e só o renomeia para o nome final quando a escrita termina.

O XCom transporta somente referências pequenas, como `path` e `records`. Essa separação entre **metadados de orquestração** e **dados persistidos** evita enviar textos ou vetores grandes pelo mecanismo de comunicação do Airflow.

## Conceitos de engenharia aplicados

- **Pipeline de ingestão:** separa extração, transformação, enriquecimento, validação e carga em etapas observáveis.
- **Processamento incremental:** trabalha registro a registro quando possível, limitando o volume mantido em memória. As chamadas ao modelo e ao Qdrant também são limitadas por lotes.
- **Rastreabilidade:** mantém a origem, a página e o índice do chunk para relacionar um resultado de busca ao trecho do PDF.
- **Validação antes da carga:** impede que registros vazios ou vetores incompatíveis cheguem à coleção.
- **Isolamento por execução:** o diretório associado ao `run_id` reduz colisões entre execuções e facilita investigar seus artefatos.
- **Reprocessamento previsível:** o identificador UUIDv5 do ponto é derivado de `source`, `page` e `chunk_index`. Reenviar o mesmo identificador ao Qdrant atualiza aquele ponto em vez de criar outro com um ID diferente.

## Limitações conhecidas

- Não há OCR. PDFs compostos por imagens, sem camada de texto, não produzem páginas extraíveis neste fluxo.
- O chunking é baseado em caracteres, não em tokens nem na estrutura semântica de títulos e seções.
- A atualização por UUIDv5 não remove automaticamente pontos antigos que deixem de existir se um PDF for reduzido ou reorganizado. Uma estratégia de limpeza ou versionamento dos documentos deverá ser definida antes de depender de reindexações completas.
- A dimensão esperada é 1024 e precisa permanecer consistente entre o modelo de embedding e a coleção do Qdrant.
