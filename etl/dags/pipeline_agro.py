# ============================================================
# etl/dags/pipeline_agro.py
# DAG integrado com MinIO (Bronze → Silver → Gold)
# Mantém estrutura atual + adiciona camadas MinIO
# ============================================================

import sys
import json
import logging
import io
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import boto3
from botocore.client import Config
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, "/opt/airflow/scripts")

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
    "owner":            "agro-monitor",
    "retries":          0,
    "email_on_failure": False,
    "email_on_retry":   False,
}


# ============================================================
# HELPERS — Conexões
# ============================================================

def get_conn():
    from load import get_connection
    return get_connection()

def get_pontos():
    from load import buscar_pontos_ativos
    pontos = buscar_pontos_ativos()
    for p in pontos:
        if isinstance(p.get("perfil_solo"), str):
            try:
                p["perfil_solo"] = json.loads(p["perfil_solo"])
            except:
                p["perfil_solo"] = {}
        elif not p.get("perfil_solo"):
            p["perfil_solo"] = {}
    return pontos

def get_s3_client():
    """Retorna cliente boto3 para MinIO"""
    return boto3.client(
        's3',
        endpoint_url=MINIO_ENDPOINT,
        aws_access_key_id=MINIO_ACCESS_KEY,
        aws_secret_access_key=MINIO_SECRET_KEY,
        region_name='us-east-1',
        config=Config(signature_version='s3v4')
    )

# ============================================================
# HELPERS — MinIO
# ============================================================

def save_to_minio_bronze(data, source_name):
    """Salva JSON bruto no MinIO/Bronze"""
    try:
        s3 = get_s3_client()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        date_key = datetime.now().strftime('%Y/%m/%d')
        file_key = f"{date_key}/{source_name}-{timestamp}.json"
        
        s3.put_object(
            Bucket=BUCKETS['bronze'],
            Key=file_key,
            Body=json.dumps(data, ensure_ascii=False, indent=2),
            ContentType='application/json'
        )
        logger.info(f"✅ Bronze: {len(data)} registros salvos em {source_name}")
        
        # Registrar metadados
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO bronze_metadata 
            (source_name, bucket_name, file_key, extracted_at, record_count)
            VALUES (%s, %s, %s, %s, %s)
        """, (source_name, BUCKETS['bronze'], file_key, datetime.now(), len(data)))
        conn.commit()
        cur.close()
        conn.close()
        
        return file_key
    except Exception as e:
        logger.error(f"❌ Erro ao salvar Bronze: {e}")
        return None

def save_to_minio_silver(df, source_name, partition_cols=None):
    """Salva Parquet no MinIO/Silver (com particionamento opcional)"""
    try:
        if df is None or len(df) == 0:
            logger.warning(f"⚠️  Nenhum dado para salvar em Silver: {source_name}")
            return None
        
        s3 = get_s3_client()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if partition_cols and all(col in df.columns for col in partition_cols):
            # Particionar por coluna (ex: state, municipality)
            for group_values in df.groupby(partition_cols).groups:
                group_data = df.groupby(partition_cols).get_group(group_values)
                
                partition_path = "/".join([f"{col}={val}" for col, val in zip(partition_cols, group_values if isinstance(group_values, tuple) else [group_values])])
                file_key = f"{source_name}/{partition_path}/{timestamp}.parquet"
                
                table = pa.Table.from_pandas(group_data)
                parquet_bytes = io.BytesIO()
                pq.write_table(table, parquet_bytes)
                parquet_bytes.seek(0)
                
                s3.put_object(
                    Bucket=BUCKETS['silver'],
                    Key=file_key,
                    Body=parquet_bytes.read(),
                    ContentType='application/octet-stream'
                )
        else:
            # Sem particionamento
            file_key = f"{source_name}/{timestamp}.parquet"
            table = pa.Table.from_pandas(df)
            parquet_bytes = io.BytesIO()
            pq.write_table(table, parquet_bytes)
            parquet_bytes.seek(0)
            
            s3.put_object(
                Bucket=BUCKETS['silver'],
                Key=file_key,
                Body=parquet_bytes.read(),
                ContentType='application/octet-stream'
            )
        
        logger.info(f"✅ Silver: {len(df)} registros salvos (Parquet)")
        
        # Registrar metadados
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO silver_metadata 
            (source_name, bucket_name, stage, file_key, rows_valid, rows_invalid)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (source_name, BUCKETS['silver'], f"transformar_{source_name}", file_key, len(df), 0))
        conn.commit()
        cur.close()
        conn.close()
        
        return file_key
    except Exception as e:
        logger.error(f"❌ Erro ao salvar Silver: {e}")
        return None

# ============================================================
# FASE 1 — EXTRAÇÃO + BRONZE
# ============================================================

def task_extrair_clima(**context):
    """Extrai clima, salva JSON bruto no Bronze, depois no staging."""
    from extract import extrair_clima

    pontos = get_pontos()
    conn   = get_conn()
    cur    = conn.cursor()

    # Limpa staging do ciclo anterior
    cur.execute("DELETE FROM staging_clima WHERE coletado_em < NOW() - INTERVAL '6 hours'")
    conn.commit()

    clima_raw = []
    ok = 0
    
    for i, p in enumerate(pontos):
        try:
            raw = extrair_clima(p["lat"], p["lon"])
            if raw:
                clima_raw.append({
                    'ponto_id': p['id'],
                    'state': p.get('state', ''),
                    'municipality': p.get('municipality', ''),
                    'culture': p.get('culture', ''),
                    'latitude': p['lat'],
                    'longitude': p['lon'],
                    'api_response': raw,
                    'extracted_at': datetime.now().isoformat()
                })
                
                cur.execute(
                    "INSERT INTO staging_clima (ponto_id, raw_data) VALUES (%s, %s)",
                    (p["id"], json.dumps(raw))
                )
                conn.commit()
                ok += 1
            
            if (i + 1) % 20 == 0:
                logger.info(f"Clima: {i+1}/{len(pontos)}")
        except Exception as e:
            logger.error(f"Clima erro {p['id']}: {e}")
            conn.rollback()

    cur.close()
    conn.close()
    
    # Salvar JSON bruto no Bronze
    if clima_raw:
        save_to_minio_bronze(clima_raw, 'open-meteo')
    
    logger.info(f"Extração clima: {ok}/{len(pontos)}")
    context['task_instance'].xcom_push(key='clima_count', value=ok)

def task_extrair_defensivos(**context):
    """Extrai defensivos, salva JSON bruto no Bronze, depois no staging."""
    from extract import extrair_defensivos

    conn = get_conn()
    cur  = conn.cursor()

    # Limpa staging anterior
    cur.execute("DELETE FROM staging_defensivos WHERE coletado_em < NOW() - INTERVAL '6 hours'")
    conn.commit()

    # Busca culturas únicas
    cur.execute("SELECT DISTINCT cultura FROM pontos_monitorados WHERE ativo = TRUE")
    culturas = [row[0] for row in cur.fetchall()]
    logger.info(f"AGROFIT: {len(culturas)} culturas únicas")

    defensivos_raw = []
    
    for cultura in culturas:
        try:
            raw = extrair_defensivos(cultura)
            if raw:
                defensivos_raw.append({
                    'cultura': cultura,
                    'api_response': raw,
                    'extracted_at': datetime.now().isoformat()
                })
                
                cur.execute(
                    "INSERT INTO staging_defensivos (cultura, raw_data) VALUES (%s, %s)",
                    (cultura, json.dumps(raw))
                )
                conn.commit()
                logger.info(f"AGROFIT: {cultura} — {len(raw)} produtos")
        except Exception as e:
            logger.error(f"AGROFIT erro {cultura}: {e}")
            conn.rollback()

    cur.close()
    conn.close()
    
    # Salvar JSON bruto no Bronze
    if defensivos_raw:
        save_to_minio_bronze(defensivos_raw, 'agrofit')

def task_extrair_solo(**context):
    """Extrai solo (SoilGrids), salva JSON bruto no Bronze, depois no staging."""
    import requests as req_lib
    import time

    session = req_lib.Session()
    retry = Retry(
        total=3,
        connect=3,
        read=3,
        backoff_factor=2,
        status_forcelist=[503, 504, 429],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount('http://', adapter)
    session.mount('https://', adapter)

    pontos = get_pontos()
    conn   = get_conn()
    cur    = conn.cursor()

    SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/classification/query"
    WRB_PARA_SIBCS = {
        "Acrisols": "Argissolos", "Alisols": "Argissolos", "Andosols": "Cambissolos",
        "Arenosols": "Neossolos", "Calcisols": "Luvissolos", "Cambisols": "Cambissolos",
        "Chernozems": "Chernossolos", "Cryosols": "Neossolos", "Durisols": "Planossolos",
        "Ferralsols": "Latossolos", "Fluvisols": "Neossolos", "Gleysols": "Gleissolos",
        "Gypsisols": "Luvissolos", "Histosols": "Organossolos", "Kastanozems": "Chernossolos",
        "Leptosols": "Neossolos", "Lixisols": "Argissolos", "Luvisols": "Luvissolos",
        "Nitisols": "Nitossolos", "Phaeozems": "Chernossolos", "Planosols": "Planossolos",
        "Plinthosols": "Plintossolos", "Podzols": "Espodossolos", "Regosols": "Neossolos",
        "Retisols": "Argissolos", "Solonchaks": "Planossolos", "Solonetz": "Planossolos",
        "Stagnosols": "Gleissolos", "Technosols": "Neossolos", "Umbrisols": "Cambissolos",
        "Vertisols": "Vertissolos",
    }

    cur.execute("""
        SELECT p.id, p.lat, p.lon FROM pontos_monitorados p
        WHERE p.ativo = TRUE
        AND NOT EXISTS (
            SELECT 1 FROM monitoramento m
            WHERE m.ponto_id = p.id
            AND m.classe_solo IS NOT NULL
            AND m.classe_solo != ''
            AND m.coletado_em >= NOW() - INTERVAL '7 days'
        )
        LIMIT 50
    """)
    pontos_sem_solo = cur.fetchall()
    logger.info(f"SoilGrids: {len(pontos_sem_solo)} pontos sem dados de solo")

    solo_raw = []
    ok = erros = 0
    
    for ponto_id, lat, lon in pontos_sem_solo:
        try:
            r = session.get(
                SOILGRIDS_URL,
                params={"lon": float(lon), "lat": float(lat), "number_classes": 3},
                timeout=60,
            )
            r.raise_for_status()
            data = r.json()

            wrb_principal = data.get("wrb_class_name", "")
            
            if not wrb_principal:
                logger.warning(f"SoilGrids {ponto_id}: resposta vazia")
                continue
            
            wrb_prob = data.get("wrb_class_probability", [])
            top3 = [{"classe": c[0], "prob": c[1]} for c in wrb_prob[:3]]

            ordem_sibcs = WRB_PARA_SIBCS.get(wrb_principal, "Não classificado")

            raw_data = {
                "ponto_id": ponto_id,
                "wrb_classe": wrb_principal,
                "ordem_sibcs": ordem_sibcs,
                "wrb_top3": top3,
                "extracted_at": datetime.now().isoformat()
            }
            
            solo_raw.append(raw_data)

            cur.execute(
                "INSERT INTO staging_solo (ponto_id, raw_data) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (ponto_id, json.dumps(raw_data))
            )
            conn.commit()
            ok += 1
            time.sleep(1.2)

        except Exception as e:
            logger.error(f"SoilGrids erro {ponto_id}: {e}")
            erros += 1
            conn.rollback()

    cur.close()
    conn.close()
    
    # Salvar JSON bruto no Bronze
    if solo_raw:
        save_to_minio_bronze(solo_raw, 'soilgrids')
    
    logger.info(f"SoilGrids: {ok} extraídos, {erros} erros")


# ============================================================
# FASE 2 — TRANSFORMAÇÃO + SILVER
# ============================================================

def task_transformar_clima(**context):
    """Lê staging_clima, normaliza, insere em monitoramento e salva Parquet em Silver."""
    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("SELECT id, ponto_id, raw_data FROM staging_clima WHERE processado = FALSE")
    rows = cur.fetchall()
    logger.info(f"Transformar clima: {len(rows)} registros")

    climate_records = []

    for row_id, ponto_id, raw in rows:
        try:
            d = raw if isinstance(raw, dict) else json.loads(raw)

            climate_records.append({
                'ponto_id': ponto_id,
                'temp_max': d.get("tmax"),
                'temp_min': d.get("tmin"),
                'precipitation': d.get("precipitation"),
                'humidity': d.get("humidity"),
                'processed_at': datetime.now().isoformat()
            })

            cur.execute("""
                INSERT INTO monitoramento (
                    ponto_id, coletado_em,
                    temp_max, temp_min, precipitacao_mm,
                    umidade_pct, vento_kmh, eto_mm, cobertura_nuvens
                ) VALUES (%s, NOW(), %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (ponto_id, coletado_em) DO UPDATE SET
                    temp_max         = EXCLUDED.temp_max,
                    temp_min         = EXCLUDED.temp_min,
                    precipitacao_mm  = EXCLUDED.precipitacao_mm,
                    umidade_pct      = EXCLUDED.umidade_pct,
                    vento_kmh        = EXCLUDED.vento_kmh,
                    eto_mm           = EXCLUDED.eto_mm,
                    cobertura_nuvens = EXCLUDED.cobertura_nuvens
            """, (
                ponto_id,
                d.get("tmax"),
                d.get("tmin"),
                d.get("precipitation"),
                d.get("humidity"),
                d.get("wind_speed"),
                d.get("eto"),
                d.get("cloud_cover"),
            ))

            cur.execute("UPDATE staging_clima SET processado = TRUE WHERE id = %s", (row_id,))
            conn.commit()

        except Exception as e:
            logger.error(f"Transform clima erro {ponto_id}: {e}")
            conn.rollback()

    cur.close()
    conn.close()
    
    # Salvar Parquet em Silver
    if climate_records:
        df = pd.DataFrame(climate_records)
        save_to_minio_silver(df, 'clima')

def task_transformar_defensivos(**context):
    """Lê staging_defensivos, normaliza e atualiza monitoramento."""
    from transform import transformar_defensivos

    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("SELECT id, cultura, raw_data FROM staging_defensivos WHERE processado = FALSE")
    rows = cur.fetchall()
    logger.info(f"Transformar defensivos: {len(rows)} culturas")

    for row_id, cultura, raw in rows:
        try:
            raw_list = raw if isinstance(raw, list) else json.loads(raw)
            norm     = transformar_defensivos(raw_list)
            norm_json = json.dumps(norm, ensure_ascii=False)

            cur.execute("""
                UPDATE monitoramento m
                SET defensivos_json = %s
                FROM pontos_monitorados p
                WHERE m.ponto_id = p.id
                  AND p.cultura = %s
                  AND m.coletado_em >= NOW() - INTERVAL '30 days'
            """, (norm_json, cultura))

            cur.execute("UPDATE staging_defensivos SET processado = TRUE WHERE id = %s", (row_id,))
            conn.commit()
            logger.info(f"Defensivos {cultura}: {len(norm)} produtos normalizados")

        except Exception as e:
            logger.error(f"Transform defensivos erro {cultura}: {e}")
            conn.rollback()

    cur.close()
    conn.close()

def task_transformar_solo(**context):
    """Lê staging_solo, normaliza e atualiza monitoramento."""
    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("SELECT id, ponto_id, raw_data FROM staging_solo WHERE processado = FALSE")
    rows = cur.fetchall()
    logger.info(f"Transformar solo: {len(rows)} registros")

    soil_records = []

    for row_id, ponto_id, raw in rows:
        try:
            d = raw if isinstance(raw, dict) else json.loads(raw)

            soil_records.append({
                'ponto_id': ponto_id,
                'classe_solo': d.get("wrb_classe"),
                'ordem_solo': d.get("ordem_sibcs"),
                'processed_at': datetime.now().isoformat()
            })

            cur.execute("""
                UPDATE monitoramento SET
                    classe_solo   = %s,
                    ordem_solo    = %s,
                    subordem_solo = %s,
                    grande_grupo  = %s,
                    subgrupo      = %s
                WHERE ponto_id = %s
                  AND coletado_em >= NOW() - INTERVAL '30 days'
            """, (
                d.get("wrb_classe", ""),
                d.get("ordem_sibcs", ""),
                "",
                ", ".join([t["classe"] for t in d.get("wrb_top3", [])]),
                str(d.get("wrb_top3", [])),
                ponto_id,
            ))

            cur.execute("UPDATE staging_solo SET processado = TRUE WHERE id = %s", (row_id,))
            conn.commit()

        except Exception as e:
            logger.error(f"Transform solo erro {ponto_id}: {e}")
            conn.rollback()

    cur.close()
    conn.close()
    
    # Salvar Parquet em Silver
    if soil_records:
        df = pd.DataFrame(soil_records)
        save_to_minio_silver(df, 'solo')


# ============================================================
# FASE 3 — CARGA + GOLD
# ============================================================

def task_carregar(**context):
    """Valida registros do ciclo atual e salva agregados em Gold."""
    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("""
        SELECT COUNT(*) FROM monitoramento
        WHERE coletado_em >= NOW() - INTERVAL '2 hours'
    """)
    total = cur.fetchone()[0]
    logger.info(f"Registros inseridos neste ciclo: {total}")

    # Agregações para Gold
    cur.execute("""
        SELECT 
            p.id,
            p.state,
            p.municipality,
            p.culture,
            AVG(m.temp_max) as temp_mean,
            MIN(m.temp_min) as temp_min,
            MAX(m.temp_max) as temp_max,
            AVG(m.umidade_pct) as humidity_mean,
            SUM(m.precipitacao_mm) as precip_total
        FROM monitoramento m
        JOIN pontos_monitorados p ON m.ponto_id = p.id
        WHERE m.coletado_em >= NOW() - INTERVAL '2 hours'
        GROUP BY p.id, p.state, p.municipality, p.culture
    """)
    
    rows = cur.fetchall()
    if rows:
        gold_records = []
        for row in rows:
            gold_records.append({
                'point_id': row[0],
                'state': row[1],
                'municipality': row[2],
                'culture': row[3],
                'temp_mean': row[4],
                'temp_min': row[5],
                'temp_max': row[6],
                'humidity_mean': row[7],
                'precip_total': row[8],
                'aggregation_date': datetime.now().strftime('%Y-%m-%d')
            })
        
        df = pd.DataFrame(gold_records)
        save_to_minio_silver(df, 'analytics/climate_daily', partition_cols=['state'])
        
        # Registrar metadados
        cur.execute("""
            INSERT INTO gold_metadata 
            (source_name, bucket_name, aggregation_level, file_key)
            VALUES (%s, %s, %s, %s)
        """, ('clima', BUCKETS['gold'], 'daily_by_state', 'analytics/climate_daily/'))

    # Limpa staging processado
    cur.execute("SELECT limpar_staging()")
    conn.commit()

    cur.close()
    conn.close()
    return total


# ============================================================
# FASE 4 — ALERTAS
# ============================================================

def task_alertas(**context):
    """Avalia regras e dispara webhook para o n8n."""
    from alertas import processar_alertas, disparar_webhook, get_connection

    conn = get_connection()
    try:
        alertas = processar_alertas(conn)
        disparar_webhook(alertas)
        logger.info(f"{len(alertas)} alertas gerados")
        return len(alertas)
    except Exception as e:
        logger.error(f"Erro nos alertas: {e}")
        raise
    finally:
        conn.close()


# ============================================================
# DAG — INTEGRADO COM MinIO
# ============================================================

with DAG(
    dag_id="pipeline_agro",
    description="ETL AgroMonitor com MinIO (Bronze → Silver → Gold)",
    schedule="0 1 * * *",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["agro-monitor", "etl", "minio"],
    max_active_runs=1,
    max_active_tasks=1,
) as dag:

    inicio = EmptyOperator(task_id="inicio")
    fim    = EmptyOperator(task_id="fim")

    # FASE 1 — Extração + Bronze
    ext_clima       = PythonOperator(task_id="extrair_clima",       python_callable=task_extrair_clima,       execution_timeout=timedelta(hours=1))
    ext_defensivos  = PythonOperator(task_id="extrair_defensivos",  python_callable=task_extrair_defensivos,  execution_timeout=timedelta(minutes=30))
    ext_solo        = PythonOperator(task_id="extrair_solo",        python_callable=task_extrair_solo,        execution_timeout=timedelta(minutes=30))

    # FASE 2 — Transformação + Silver
    trn_clima       = PythonOperator(task_id="transformar_clima",       python_callable=task_transformar_clima,       execution_timeout=timedelta(minutes=20))
    trn_defensivos  = PythonOperator(task_id="transformar_defensivos",  python_callable=task_transformar_defensivos,  execution_timeout=timedelta(minutes=20))
    trn_solo        = PythonOperator(task_id="transformar_solo",        python_callable=task_transformar_solo,        execution_timeout=timedelta(minutes=10))

    # FASE 3 — Carga + Gold
    carregar = PythonOperator(task_id="carregar", python_callable=task_carregar, execution_timeout=timedelta(minutes=10))

    # FASE 4 — Alertas
    alertas = PythonOperator(task_id="alertas", python_callable=task_alertas, execution_timeout=timedelta(minutes=10))

    # Fluxo sequencial
    (
        inicio
        >> ext_clima
        >> ext_defensivos
        >> ext_solo
        >> trn_clima
        >> trn_defensivos
        >> trn_solo
        >> carregar
        >> alertas
        >> fim
    )