# credit-risk-intelligence-platform

An end-to-end AI-powered credit risk intelligence platform integrating predictive machine learning, agentic RAG, hybrid retrieval, automated data pipelines, and LLMOps to support credit risk assessment, financial analysis, and explainable decision-making.

## Local development

Use Docker Compose v2 and Python 3.12. Review `.env.example` and set local values in `.env`; never commit `.env` or production credentials.

```powershell
docker-compose up --build
```

Services are available locally at:

- FastAPI: http://localhost:8000
- API docs: http://localhost:8000/docs
- Airflow: http://localhost:8080
- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090
- Ollama: http://localhost:11434

The PostgreSQL service in Compose is only for Airflow metadata. Set `APP_DATABASE_URL` to connect the API to the institution's existing PostgreSQL database. For a database running on the Windows host, use `host.docker.internal` as the hostname. Set `CLUSTER_QDRANT` and `QDRANT_API_KEY` in `.env` for the hosted Qdrant cluster; its URL and key are passed to the API and Airflow containers.

Ollama runs locally in Docker. After Compose starts, download the models once:

```powershell
docker-compose exec ollama ollama pull qwen3:8b
docker-compose exec ollama ollama pull bge-m3
```

The API and Airflow use `OLLAMA_CHAT_MODEL` and `OLLAMA_EMBEDDING_MODEL` respectively. The BAAI reranker is configured as an optional Python dependency (`uv sync --extra reranking`); it is not served by Ollama's chat/embedding endpoints.

The Airflow DAG `credit_policy_ingestion` is manually triggered in the Airflow UI and runs extraction, preprocessing, chunking, embedding, validation, and Qdrant indexing as separate tasks. Place source PDFs in `airflow/data/source/`. Intermediate JSONL files are written under `airflow/data/work/` and are passed between tasks as file-path references plus small record counts, not as large XCom payloads. Failed-run artifacts are retained for troubleshooting and excluded from Git and Docker build context.

Prometheus scrapes the API's `/metrics` endpoint, and Grafana is provisioned with Prometheus as its default data source. LangGraph is included for the agent workflow that will be implemented in the API.

This Compose setup is for local development, not production. Ollama runs on CPU by default; local model inference requires adequate memory and may be slow without GPU configuration.
