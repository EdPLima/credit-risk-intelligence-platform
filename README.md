# Plataforma de Inteligência de Risco de Crédito

Este projeto está sendo desenvolvido para apoiar a análise de risco de crédito. A proposta é reunir dados estruturados, resultados de modelos preditivos e informações de políticas de crédito em um fluxo rastreável, com recursos de busca e apoio baseado em IA.

> **Status:** em desenvolvimento. A ingestão de políticas em PDF até o Qdrant está implementada. A API ainda oferece apenas verificações de saúde e métricas; a análise com LLM, a integração com os dados institucionais e o fluxo de agentes ainda serão construídos.

## Visão geral da solução

| Componente | Responsabilidade | Situação atual |
|---|---|---|
| Apache Airflow | Orquestrar a ingestão dos documentos | DAG de ingestão de políticas implementada |
| Ollama | Executar os modelos localmente | `bge-m3` usado na ingestão; `qwen3:8b` definido para o futuro fluxo de chat |
| Qdrant Cloud | Armazenar vetores e trechos das políticas | Indexação implementada; recuperação para consultas ainda não integrada |
| FastAPI | Expor os endpoints do backend | Esqueleto com endpoints de saúde e métricas |
| Streamlit | Fornecer a interface web | Tela inicial com verificação de conectividade; análise ainda não integrada |
| PostgreSQL e LightGBM | Fornecer dados estruturados e resultados do modelo de crédito | Integração com a API ainda pendente |
| LangGraph | Coordenar o futuro fluxo de agente | Dependência configurada; fluxo ainda não implementado |
| Prometheus e Grafana | Coletar e visualizar métricas | Coleta da API e fonte de dados do Grafana configuradas |

## Modelos de IA

| Função | Modelo | Uso no projeto |
|---|---|---|
| LLM | `qwen3:8b` | Escolhido para o futuro fluxo de chat e agentes. A API ainda não chama esse modelo. |
| Embeddings | `bge-m3` (BAAI BGE-M3, 1024 dimensões) | Gera os vetores dos chunks na DAG de ingestão do Airflow, em lotes de até 32. |
| Reranker | `BAAI/bge-reranker-v2-m3` | Dependência opcional; ainda não integrada ao fluxo de recuperação. |

O Ollama serve os modelos. A dependência Python `sentence-transformers` para o reranker pode ser instalada com `uv sync --extra reranking`.

## Ingestão de políticas

A DAG `credit_policy_ingestion` é disparada manualmente pela interface do Airflow. O fluxo atual:

1. Extrai o texto de cada página legível dos PDFs.
2. Limpa o texto e o divide em chunks de até 1000 caracteres, com sobreposição de 150 caracteres.
3. Gera embeddings com `bge-m3`.
4. Valida o conteúdo e os vetores antes da indexação.
5. Grava os chunks e seus vetores no Qdrant.

Coloque os PDFs em `airflow/data/source/`. Os arquivos intermediários JSONL ficam em `airflow/data/work/`, separados por execução. Entre as tasks, o XCom transporta somente caminhos e contagens de registros; textos e vetores permanecem nos arquivos. Os artefatos de execuções com falha são mantidos para investigação e excluídos do Git e do contexto de build do Docker.

## Estratégia de indexação no Qdrant

Por padrão, a DAG grava um ponto por chunk na coleção `credit-policy-documents`. O nome pode ser alterado por `QDRANT_COLLECTION`. O endpoint e a chave são obtidos de `CLUSTER_QDRANT` e `QDRANT_API_KEY` no `.env`; mantenha esses valores fora deste README e do controle de versão.

- **Vetores:** 1024 dimensões, distância cosseno e índice HNSW (`m=16`, `ef_construct=100`).
- **Payload:** texto do chunk e metadados `source`, `page` e `chunk_index`. Há índices de payload para `source` (keyword) e `page` (inteiro).
- **Identificadores:** UUIDv5 derivado de `source`, `page` e `chunk_index`. Ao reprocessar um chunk com o mesmo identificador, o upsert atualiza o ponto existente.
- **Lotes:** até 128 pontos por upsert, com `wait=True`. A geração de embeddings usa lotes de até 32 chunks.
- **Reindexação:** o fluxo atual não remove pontos antigos quando um PDF é apagado ou passa a gerar menos chunks. A substituição completa de documentos exigirá uma estratégia de limpeza ou versionamento.

## Como executar localmente

### Pré-requisitos

- Docker com Docker Compose
- Python 3.12 para executar ferramentas fora dos containers
- Acesso ao cluster Qdrant configurado para o projeto

### Configuração e inicialização

1. Na primeira configuração, crie o arquivo local de variáveis a partir do exemplo:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Preencha `CLUSTER_QDRANT` e `QDRANT_API_KEY` no `.env`. Configure `APP_DATABASE_URL` somente se a API precisar se conectar ao PostgreSQL institucional. Nunca faça commit desse arquivo nem de credenciais.

3. Inicie os serviços:

   ```powershell
   docker-compose up --build
   ```

4. Baixe o modelo de embeddings necessário para executar a ingestão:

   ```powershell
   docker-compose exec ollama ollama pull bge-m3
   ```

   O modelo `qwen3:8b` pode ser baixado quando o fluxo de chat for implementado:

   ```powershell
   docker-compose exec ollama ollama pull qwen3:8b
   ```

### Endereços locais

| Serviço | Endereço |
|---|---|
| Interface Streamlit | http://localhost:8501 |
| API FastAPI | http://localhost:8000 |
| Documentação da API | http://localhost:8000/docs |
| Airflow | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Ollama | http://localhost:11435 |

Para executar a ingestão, coloque os PDFs em `airflow/data/source/`, abra o Airflow e dispare manualmente a DAG `credit_policy_ingestion`.

## Configurações importantes

- `APP_DATABASE_URL` aponta para o PostgreSQL institucional. O PostgreSQL definido no Compose é exclusivo dos metadados do Airflow.
- `CLUSTER_QDRANT` e `QDRANT_API_KEY` configuram o acesso ao Qdrant Cloud.
- `OLLAMA_CHAT_MODEL` define o modelo de chat, com padrão `qwen3:8b`.
- `OLLAMA_EMBEDDING_MODEL` define o modelo de embeddings, com padrão `bge-m3`.
- `QDRANT_COLLECTION` define a coleção de destino, com padrão `credit-policy-documents`.

## Limitações atuais

- PDFs sem camada de texto não são processados; OCR ainda não está implementado.
- A divisão em chunks é baseada em caracteres, não em tokens ou na estrutura semântica do documento.
- A interface Streamlit ainda não oferece análise de crédito; ela apresenta o estado da API enquanto os endpoints funcionais do backend são desenvolvidos.
- A consulta RAG, o reranking, o agente LangGraph e a integração da API com o PostgreSQL e o LightGBM ainda estão pendentes.
- Esta configuração do Compose é destinada ao desenvolvimento local, não à produção. O Ollama usa CPU por padrão e pode exigir bastante memória; sem GPU, a inferência pode ser lenta.

Mais detalhes sobre as etapas e os conceitos usados estão em [`docs/tratamento-de-dados.md`](docs/tratamento-de-dados.md).
