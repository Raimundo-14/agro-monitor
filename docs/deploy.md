# Deploy — VPS Ubuntu 24.04

## Requisitos

- Ubuntu 24.04, 4GB RAM minimo
- Docker instalado: curl -fsSL https://get.docker.com | sh
- Dominio com DNS apontando para o IP do servidor

## Passos

1. Clonar o repositorio
git clone https://github.com/Raimundo-14/agro-monitor.git
cd agro-monitor

2. Configurar variaveis
cp .env.example .env
nano .env

3. Subir a stack
docker compose up -d

4. Criar buckets MinIO
docker compose exec airflow python -c "
import boto3
from botocore.client import Config
s3 = boto3.client('s3', endpoint_url='http://minio:9000',
    aws_access_key_id='minioadmin', aws_secret_access_key='sua_senha',
    region_name='us-east-1', config=Config(signature_version='s3v4'))
for b in ['agro-bronze', 'agro-silver', 'agro-gold']:
    s3.create_bucket(Bucket=b)
    print(b)
"

5. Disparar pipeline
docker compose exec airflow airflow dags trigger pipeline_agro
