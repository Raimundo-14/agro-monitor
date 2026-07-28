# Arquitetura — AgroMonitor

## Visao Geral

Pipeline ETL com arquitetura Bronze-Silver-Gold usando MinIO como data lake e Airflow como orquestrador.

## Camadas

**Bronze** — raw JSON das APIs, particionado por YYYY/MM/DD. Imutavel.

**Silver** — Parquet validado e tipado, particionado por estado/municipio.

**Gold** — Parquets agregados diariamente, prontos para consumo via DuckDB.

## Stack

- Airflow 2.9 — orquestracao (DAG pipeline_agro, 10 tasks, 01:00 UTC)
- MinIO — data lake S3-compatible self-hosted
- PostgreSQL 16 — metadados + dados operacionais
- FastAPI + JWT — 11 endpoints REST
- Streamlit — dashboard com 5 telas
- n8n — alertas Telegram agrupados por estado
- Docker Compose + Traefik — infraestrutura e HTTPS

## Decisoes

**Staging tables em vez de XCom** — evita OOM kills em servidor 4GB RAM.

**MinIO em vez de S3** — custo zero, API identica (boto3), migracao trivial.

**SoilGrids em vez de SmartSolos** — SmartSolos retorna HTTP 500 com formato desconhecido.

**n8n em vez de notificacoes diretas** — desacopla canais de notificacao do DAG.
