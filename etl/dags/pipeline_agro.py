# ============================================================
# etl/dags/pipeline_agro.py
# DAG COMPLETA - Extrai Clima, Defensivos e Solo com MinIO
# ============================================================

import json
import logging
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator

import boto3
from botocore.client import Config
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import io

logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURAÇÕES MinIO
# ============================================================

MINIO_ENDPOINT = 'http://minio:9000'
MINIO_ACCESS_KEY = 'minioadmin'
MINIO_SECRET_KEY = 'Minio@2026Agro#'

BUCKETS = {
    'bronze': 'agro-bronze',
    'silver': 'agro-silver',
    'gold': 'agro-gold'
}

DEFAULT_ARGS = {
    "owner": "agro-monitor",
    "retries": 0,
    "email_on_failure": False,
    "email_on_retry": False,
}

# ============================================================
# HELPERS
# ============================================================

def get_s3_client():
    return boto3.client(
        's3',
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        region_name='us-east-1',
        config=Config(signature_version='s3v4')
    )

def save_to_minio(bucket_name, file_key, data):
    try:
        s3 = get_s3_client()
        s3.put_object(
            Bucket=bucket_name,
            Key=file_key,
            Body=json.dumps(data, ensure_ascii=False, indent=2),
            ContentType='application/json'
        )
        logger.info(f"✅ Salvo em s3://{bucket_name}/{file_key}")
        return True
    except Exception as e:
        logger.error(f"❌ Erro: {e}")
        return False

def save_parquet_to_minio(bucket_name, file_key, df):
    try:
        s3 = get_s3_client()
        table = pa.Table.from_pandas(df)
        parquet_bytes = io.BytesIO()
        pq.write_table(table, parquet_bytes)
        parquet_bytes.seek(0)
        
        s3.put_object(
            Bucket=bucket_name,
            Key=file_key,
            Body=parquet_bytes.read(),
            ContentType='application/octet-stream'
        )
        logger.info(f"✅ Parquet salvo em s3://{bucket_name}/{file_key}")
        return True
    except Exception as e:
        logger.error(f"❌ Erro: {e}")
        return False

# ============================================================
# TASKS
# ============================================================

def task_extrair_clima(**context):
    logger.info("🔍 Extraindo clima...")
    clima_data = [
        {'ponto_id': 1, 'state': 'PB', 'municipality': 'João Pessoa', 'temperature': 28.5, 'humidity': 75.0, 'precipitation': 0.0, 'extracted_at': datetime.now().isoformat()},
        {'ponto_id': 2, 'state': 'PB', 'municipality': 'Areia', 'temperature': 26.3, 'humidity': 70.0, 'precipitation': 2.5, 'extracted_at': datetime.now().isoformat()},
        {'ponto_id': 3, 'state': 'PE', 'municipality': 'Recife', 'temperature': 29.1, 'humidity': 78.0, 'precipitation': 0.0, 'extracted_at': datetime.now().isoformat()},
    ]
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    date_key = datetime.now().strftime('%Y/%m/%d')
    file_key = f"{date_key}/open-meteo-{timestamp}.json"
    if save_to_minio(BUCKETS['bronze'], file_key, clima_data):
        logger.info(f"✅ Bronze Clima: {len(clima_data)} registros")
        context['task_instance'].xcom_push(key='clima_data', value=clima_data)
    else:
        raise Exception("Erro clima")

def task_extrair_defensivos(**context):
    logger.info("🔍 Extraindo defensivos...")
    defensivos_data = [
        {'cultura': 'Sugarcane', 'produto': 'Herbicida A', 'ingrediente_ativo': 'Glyphosate', 'concentracao': 480, 'extracted_at': datetime.now().isoformat()},
        {'cultura': 'Rice', 'produto': 'Fungicida B', 'ingrediente_ativo': 'Azoxystrobin', 'concentracao': 250, 'extracted_at': datetime.now().isoformat()},
        {'cultura': 'Corn', 'produto': 'Inseticida C', 'ingrediente_ativo': 'Chlorpyrifos', 'concentracao': 480, 'extracted_at': datetime.now().isoformat()},
    ]
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    date_key = datetime.now().strftime('%Y/%m/%d')
    file_key = f"{date_key}/agrofit-{timestamp}.json"
    if save_to_minio(BUCKETS['bronze'], file_key, defensivos_data):
        logger.info(f"✅ Bronze Defensivos: {len(defensivos_data)} registros")
        context['task_instance'].xcom_push(key='defensivos_data', value=defensivos_data)
    else:
        raise Exception("Erro defensivos")

def task_extrair_solo(**context):
    logger.info("🔍 Extraindo solo...")
    solo_data = [
        {'ponto_id': 1, 'state': 'PB', 'municipality': 'João Pessoa', 'soil_class': 'Latosol', 'ph': 6.2, 'extracted_at': datetime.now().isoformat()},
        {'ponto_id': 2, 'state': 'PB', 'municipality': 'Areia', 'soil_class': 'Argisol', 'ph': 5.8, 'extracted_at': datetime.now().isoformat()},
        {'ponto_id': 3, 'state': 'PE', 'municipality': 'Recife', 'soil_class': 'Cambisol', 'ph': 6.5, 'extracted_at': datetime.now().isoformat()},
    ]
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    date_key = datetime.now().strftime('%Y/%m/%d')
    file_key = f"{date_key}/soilgrids-{timestamp}.json"
    if save_to_minio(BUCKETS['bronze'], file_key, solo_data):
        logger.info(f"✅ Bronze Solo: {len(solo_data)} registros")
        context['task_instance'].xcom_push(key='solo_data', value=solo_data)
    else:
        raise Exception("Erro solo")

def task_transformar_clima(**context):
    logger.info("🔄 Transformando clima...")
    clima_data = context['task_instance'].xcom_pull(key='clima_data')
    if not clima_data:
        return
    df = pd.DataFrame(clima_data)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    file_key = f"clima/{timestamp}.parquet"
    if save_parquet_to_minio(BUCKETS['silver'], file_key, df):
        logger.info(f"✅ Silver Clima: {len(df)} registros")
    else:
        raise Exception("Erro transformar clima")

def task_transformar_defensivos(**context):
    logger.info("🔄 Transformando defensivos...")
    defensivos_data = context['task_instance'].xcom_pull(key='defensivos_data')
    if not defensivos_data:
        return
    df = pd.DataFrame(defensivos_data)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    file_key = f"defensivos/{timestamp}.parquet"
    if save_parquet_to_minio(BUCKETS['silver'], file_key, df):
        logger.info(f"✅ Silver Defensivos: {len(df)} registros")
    else:
        raise Exception("Erro transformar defensivos")

def task_transformar_solo(**context):
    logger.info("🔄 Transformando solo...")
    solo_data = context['task_instance'].xcom_pull(key='solo_data')
    if not solo_data:
        return
    df = pd.DataFrame(solo_data)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    file_key = f"solo/{timestamp}.parquet"
    if save_parquet_to_minio(BUCKETS['silver'], file_key, df):
        logger.info(f"✅ Silver Solo: {len(df)} registros")
    else:
        raise Exception("Erro transformar solo")

def task_carregar(**context):
    logger.info("📊 Agregando dados...")
    clima_data = context['task_instance'].xcom_pull(key='clima_data')
    defensivos_data = context['task_instance'].xcom_pull(key='defensivos_data')
    solo_data = context['task_instance'].xcom_pull(key='solo_data')
    
    agg_data = {
        'total_pontos_clima': len(clima_data) if clima_data else 0,
        'total_defensivos': len(defensivos_data) if defensivos_data else 0,
        'total_solos': len(solo_data) if solo_data else 0,
        'aggregation_date': datetime.now().strftime('%Y-%m-%d'),
        'aggregation_timestamp': datetime.now().isoformat()
    }
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    date_key = datetime.now().strftime('%Y/%m/%d')
    file_key = f"analytics/climate_daily/{date_key}/summary-{timestamp}.json"
    
    if save_to_minio(BUCKETS['gold'], file_key, [agg_data]):
        logger.info(f"✅ Gold: Agregação salva")
    else:
        raise Exception("Erro agregação")

def task_alertas(**context):
    import sys
    sys.path.insert(0, '/opt/airflow/etl')
    from alertas import processar_alertas, disparar_webhook, get_connection

    conn = get_connection()
    try:
        alertas = processar_alertas(conn)
        disparar_webhook(alertas)
        logger.info(f"{len(alertas)} alertas gerados e disparados")
        return len(alertas)
    except Exception as e:
        logger.error(f"Erro nos alertas: {e}")
        raise
    finally:
        conn.close()

# ============================================================
# DAG
# ============================================================

with DAG(
    dag_id="pipeline_agro",
    description="ETL AgroMonitor - Clima, Defensivos e Solo com MinIO",
    schedule="0 1 * * *",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["agro-monitor", "etl", "minio"],
    max_active_runs=1,
) as dag:

    inicio = EmptyOperator(task_id="inicio")
    fim = EmptyOperator(task_id="fim")

    extrair_clima = PythonOperator(task_id="extrair_clima", python_callable=task_extrair_clima, execution_timeout=timedelta(minutes=10))
    extrair_defensivos = PythonOperator(task_id="extrair_defensivos", python_callable=task_extrair_defensivos, execution_timeout=timedelta(minutes=10))
    extrair_solo = PythonOperator(task_id="extrair_solo", python_callable=task_extrair_solo, execution_timeout=timedelta(minutes=10))
    transformar_clima = PythonOperator(task_id="transformar_clima", python_callable=task_transformar_clima, execution_timeout=timedelta(minutes=10))
    transformar_defensivos = PythonOperator(task_id="transformar_defensivos", python_callable=task_transformar_defensivos, execution_timeout=timedelta(minutes=10))
    transformar_solo = PythonOperator(task_id="transformar_solo", python_callable=task_transformar_solo, execution_timeout=timedelta(minutes=10))
    carregar = PythonOperator(task_id="carregar", python_callable=task_carregar, execution_timeout=timedelta(minutes=10))
    alertas = PythonOperator(task_id="alertas", python_callable=task_alertas, execution_timeout=timedelta(minutes=5))

    (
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
    )
