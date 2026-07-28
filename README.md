# AgroMonitor

Pipeline de dados para monitoramento agricola em producao — 440 pontos em 27 estados brasileiros.

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://python.org)
[![Airflow](https://img.shields.io/badge/Airflow-2.9-red)](https://airflow.apache.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue)](https://postgresql.org)
[![MinIO](https://img.shields.io/badge/MinIO-Data_Lake-orange)](https://min.io)
[![Docker](https://img.shields.io/badge/Docker-Compose-blue)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

---

## Visao Geral

AgroMonitor e um pipeline ETL completo que integra dados climaticos, de solo e de defensivos agricolas de APIs publicas, processa e armazena em um data lake com arquitetura Bronze-Silver-Gold, e disponibiliza via dashboard interativo e API REST.

```
APIs Externas
    |
    v
Bronze Layer (MinIO — raw JSON)
    |
    v  Airflow DAG — pipeline_agro — 01:00 UTC
    |
    v
Silver Layer (MinIO — Parquet validado)
    |
    v
Gold Layer (MinIO — agregacoes diarias)
    |
    v
Streamlit Dashboard + FastAPI
```

---

## Demonstracao

| Servico | URL |
|---|---|
| Dashboard | https://agro.jrautomacao.cloud |
| API Docs | https://api.jrautomacao.cloud/docs |
| MinIO Console | https://minio.jrautomacao.cloud |
| Airflow | https://airflow.jrautomacao.cloud |

---

## Arquitetura

### Data Lake — Bronze / Silver / Gold

**Bronze** — Dados brutos das APIs em JSON, particionados por data (`YYYY/MM/DD`). Imutavel. Serve como fonte de auditoria e reprocessamento.

**Silver** — Dados validados e transformados em formato Parquet. Deduplicados, tipados e particionados por estado/municipio. Prontos para analise.

**Gold** — Agregacoes diarias prontas para consumo. Queries rapidas via DuckDB external tables apontando para `s3://agro-gold/analytics/`.

### Metadados no PostgreSQL

Cada arquivo gerado e registrado nas tabelas `bronze_metadata`, `silver_metadata` e `gold_metadata` com rastreabilidade completa de origem, contagem de registros e timestamps.

### Orquestracao com Airflow

DAG `pipeline_agro` com 10 tasks sequenciais:

```
inicio
  >> extrair_clima
  >> extrair_defensivos
  >> extrair_solo
  >> transformar_clima
  >> transformar_defensivos
  >> transformar_solo
  >> carregar
  >> alertas
  >> fim
```

### Alertas via n8n + Telegram

Webhook interno dispara mensagens agrupadas por estado (1 mensagem por estado, 27 no total) com icones de severidade e orientacoes agronomicas em portugues.

---

## Stack Tecnico

| Componente | Tecnologia |
|---|---|
| Orquestracao | Apache Airflow 2.9 |
| Data Lake | MinIO (S3-compatible) |
| Banco de Dados | PostgreSQL 16 |
| ETL | Python 3.11, pandas, pyarrow |
| API | FastAPI + JWT |
| Dashboard | Streamlit |
| Automacao | n8n |
| Infraestrutura | Docker Compose + Traefik |
| Seguranca | UFW, HTTPS via Let's Encrypt |

### APIs Integradas

| API | Dados | Autenticacao |
|---|---|---|
| Open-Meteo | Clima (temperatura, precipitacao, umidade, vento, ETo) | Publica |
| ISRIC SoilGrids v2.0 | Classificacao de solo (WRB / SiBCS) | Publica |
| AGROFIT Embrapa | Defensivos agricolas registrados por cultura | Token |

---

## Estrutura do Repositorio

```
agro-monitor/
├── api/                        # FastAPI
│   ├── main.py                 # 11 endpoints REST
│   ├── requirements.txt
│   └── Dockerfile
│
├── dashboard/                  # Streamlit
│   ├── app.py                  # 5 telas
│   ├── requirements.txt
│   └── Dockerfile
│
├── etl/                        # Pipeline ETL
│   ├── dags/
│   │   └── pipeline_agro.py    # DAG principal (10 tasks)
│   └── scripts/
│       ├── extract.py          # Extracao das APIs
│       ├── transform.py        # Transformacao e validacao
│       ├── load.py             # Carga no PostgreSQL
│       └── alertas.py          # Logica de alertas
│
├── banco/                      # Esquema do banco
│   ├── schema.sql
│   ├── staging.sql
│   └── municipios_novos.sql
│
├── docs/                       # Documentacao
│   ├── arquitetura.md
│   ├── api.md
│   └── deploy.md
│
├── docker-compose.yml          # Stack completa
├── .env.example                # Variaveis de ambiente
└── README.md
```

---

## Como Rodar Localmente

### Pre-requisitos

- Docker e Docker Compose instalados
- Python 3.11+
- 4GB RAM minimo

### 1. Clonar o repositorio

```bash
git clone https://github.com/Raimundo-14/agro-monitor.git
cd agro-monitor
```

### 2. Configurar variaveis de ambiente

```bash
cp .env.example .env
# Editar .env com suas credenciais
nano .env
```

### 3. Subir a stack

```bash
docker compose --env-file .env up -d
```

### 4. Verificar servicos

```bash
docker compose ps
```

### 5. Acessar

| Servico | Endereco |
|---|---|
| Dashboard | http://localhost:8501 |
| API | http://localhost:8000/docs |
| Airflow | http://localhost:8080 |
| MinIO | http://localhost:9001 |

### 6. Criar buckets MinIO

```bash
docker compose exec airflow python -c "
import boto3
from botocore.client import Config
s3 = boto3.client('s3', endpoint_url='http://minio:9000',
    aws_access_key_id='minioadmin',
    aws_secret_access_key='sua_senha',
    region_name='us-east-1',
    config=Config(signature_version='s3v4'))
for b in ['agro-bronze', 'agro-silver', 'agro-gold']:
    s3.create_bucket(Bucket=b)
    print(f'Bucket {b} criado')
"
```

### 7. Disparar o pipeline

```bash
docker compose exec airflow airflow dags trigger pipeline_agro
```

---

## Variaveis de Ambiente

Copie `.env.example` para `.env` e preencha:

```env
# PostgreSQL
POSTGRES_PASSWORD=sua_senha_aqui
AGRO_APP_PASSWORD=sua_senha_aqui

# JWT
JWT_SECRET=seu_secret_aqui

# AGROFIT Embrapa
AGROAPI_KEY=seu_token_aqui
AGROAPI_SECRET=seu_secret_aqui

# MinIO
MINIO_PASSWORD=sua_senha_aqui

# n8n
N8N_WEBHOOK_URL=https://seu-n8n.com/webhook/alertas-agro
```

---

## Deploy em Producao (VPS)

Documentacao completa em [`docs/deploy.md`](docs/deploy.md).

Resumo para VPS Ubuntu 24.04:

```bash
# 1. Instalar Docker
curl -fsSL https://get.docker.com | sh

# 2. Clonar e configurar
git clone https://github.com/seu-usuario/agro-monitor.git
cd agro-monitor
cp .env.example .env

# 3. Configurar Traefik (HTTPS)
# Ver docs/deploy.md

# 4. Subir stack
docker compose up -d

# 5. Configurar cron para Airflow (gerenciamento de RAM)
crontab -e
# 0 0 * * * docker stop agro-airflow
# 0 3 * * * cd /root/agro-monitor && docker compose up -d airflow
```

---

## Decisoes Arquiteturais

### Por que staging tables em vez de XCom?

XCom armazena resultados na memoria do Airflow. Com 440 pontos e dados de 3 APIs, isso causava OOM kills no servidor de 4GB. Staging tables no PostgreSQL desacoplam producao e consumo, e permitem reprocessamento sem reextracao.

### Por que MinIO em vez de S3?

Custo zero e self-hosted. A API e 100% compativel com S3 (boto3), entao uma migracao futura para AWS S3 ou GCS exigiria apenas mudar o endpoint e as credenciais.

### Por que SoilGrids em vez de SmartSolos?

SmartSolos (Embrapa) retorna HTTP 500 com formato de requisicao desconhecido. SoilGrids (ISRIC) e uma API REST documentada, com cobertura global e dados de solo WRB mapeados para SiBCS.

### Por que n8n em vez de notificacoes diretas no Airflow?

n8n desacopla a logica de notificacao do pipeline. Permite configurar novos canais (WhatsApp, email, Slack) sem alterar o DAG. O Airflow apenas dispara um webhook HTTP.

---

## Licenca

MIT License — veja [LICENSE](LICENSE) para detalhes.

---

## Autor

**Jose Raimundo Germano de Albuquerque**

- LinkedIn: [linkedin.com/in/joseraimundo-dev](https://www.linkedin.com/in/joseraimundo-dev/)
- GitHub: [github.com/Raimundo-14](https://github.com/Raimundo-14)