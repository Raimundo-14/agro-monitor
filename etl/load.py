# etl/load.py
# Recebe o registro normalizado do transform.py
# e insere no PostgreSQL com segurança contra SQL injection.
# Toda interação com o banco usa queries parametrizadas.

import os
import json
import logging
import psycopg2
from psycopg2.extras import RealDictCursor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_connection():
    """
    Retorna uma conexão com o PostgreSQL.
    Lê as credenciais do .env via variáveis de ambiente.
    Usa o usuário agro_app (permissão mínima).
    """
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", 5433)),
        dbname=os.getenv("PG_DB", "agro"),
        user=os.getenv("PG_USER", "agro_app"),
        password=os.getenv("PG_PASSWORD"),
        connect_timeout=10,
    )


def carregar(registro: dict) -> bool:
    """
    Insere um registro na tabela monitoramento.
    Usa ON CONFLICT DO NOTHING para evitar duplicatas
    se a DAG rodar mais de uma vez no mesmo período.
    Retorna True se inseriu, False se era duplicata.
    """
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO monitoramento (
                ponto_id,
                coletado_em,
                classe_solo,
                ordem_solo,
                subordem_solo,
                grande_grupo,
                subgrupo,
                temp_max,
                temp_min,
                precipitacao_mm,
                umidade_pct,
                vento_kmh,
                eto_mm,
                cobertura_nuvens,
                defensivos_json
            ) VALUES (
                %(ponto_id)s,
                %(coletado_em)s,
                %(classe_solo)s,
                %(ordem_solo)s,
                %(subordem_solo)s,
                %(grande_grupo)s,
                %(subgrupo)s,
                %(temp_max)s,
                %(temp_min)s,
                %(precipitacao_mm)s,
                %(umidade_pct)s,
                %(vento_kmh)s,
                %(eto_mm)s,
                %(cobertura_nuvens)s,
                %(defensivos_json)s
            )
            ON CONFLICT (ponto_id, coletado_em) DO NOTHING
        """, {
            **registro,
            # psycopg2 precisa do JSON serializado como string
            "defensivos_json": json.dumps(
                registro.get("defensivos_json", []),
                ensure_ascii=False
            ),
        })

        inserido = cur.rowcount > 0
        conn.commit()

        if inserido:
            logger.info(f"Inserido: {registro['ponto_id']} — {registro['coletado_em']}")
        else:
            logger.info(f"Duplicata ignorada: {registro['ponto_id']} — {registro['coletado_em']}")

        cur.close()
        return inserido

    except psycopg2.OperationalError as e:
        logger.error(f"Erro de conexão com o banco: {e}")
        raise
    except psycopg2.Error as e:
        logger.error(f"Erro ao inserir no banco: {e}")
        if conn:
            conn.rollback()
        raise
    finally:
        if conn:
            conn.close()


def buscar_ultima_coleta(ponto_id: str) -> dict | None:
    """
    Retorna o registro mais recente de um ponto.
    Usada pelo motor de alertas para avaliar as regras.
    """
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT *
            FROM monitoramento
            WHERE ponto_id = %s
            ORDER BY coletado_em DESC
            LIMIT 1
        """, (ponto_id,))

        row = cur.fetchone()
        cur.close()
        return dict(row) if row else None

    except psycopg2.Error as e:
        logger.error(f"Erro ao buscar última coleta: {e}")
        return None
    finally:
        if conn:
            conn.close()


def buscar_pontos_ativos() -> list:
    """
    Retorna todos os pontos monitorados ativos.
    Usada pela DAG do Airflow para saber quais pontos processar.
    """
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT
                id,
                nome,
                lat,
                lon,
                municipio,
                estado,
                cultura,
                perfil_solo
            FROM pontos_monitorados
            WHERE ativo = TRUE
            ORDER BY id
        """)

        pontos = [dict(row) for row in cur.fetchall()]
        cur.close()
        logger.info(f"{len(pontos)} pontos ativos encontrados")
        return pontos

    except psycopg2.Error as e:
        logger.error(f"Erro ao buscar pontos ativos: {e}")
        return []
    finally:
        if conn:
            conn.close()


# ------------------------------------------------------------
# Teste local — rode com: python3 etl/load.py
# Requer o banco rodando: docker compose up -d postgres
# ------------------------------------------------------------
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    registro_teste = {
        "ponto_id":       "pe-caruaru-milho",
        "coletado_em":    "2026-07-18T17:05:36+00:00",
        "classe_solo":    "Latossolo Vermelho-Amarelo Distrófico típico",
        "ordem_solo":     "Latossolo",
        "subordem_solo":  "Vermelho-Amarelo",
        "grande_grupo":   "Distrófico",
        "subgrupo":       "típico",
        "temp_max":       36.4,
        "temp_min":       22.1,
        "precipitacao_mm": 2.3,
        "umidade_pct":    38.5,
        "vento_kmh":      12.3,
        "eto_mm":         5.8,
        "cobertura_nuvens": 15.0,
        "defensivos_json": [
            {
                "nome_comercial":      "Azoxistrobina 250 SC",
                "ingrediente_ativo":   "Azoxistrobina",
                "classe_toxicologica": "IV",
                "tipo":                "Fungicida",
            }
        ],
    }

    print("Testando conexão com o banco...")
    try:
        conn = get_connection()
        conn.close()
        print("Conexão OK")
    except Exception as e:
        print(f"Erro de conexão: {e}")
        print("Certifique-se que o banco está rodando: docker compose up -d postgres")
        exit(1)

    print("\nTestando inserção...")
    inserido = carregar(registro_teste)
    print(f"Inserido: {inserido}")

    print("\nTestando busca da última coleta...")
    ultimo = buscar_ultima_coleta("pe-caruaru-milho")
    if ultimo:
        print(f"Último registro: {ultimo['ponto_id']} — {ultimo['coletado_em']}")
        print(f"Temp máx: {ultimo['temp_max']}°C")
        print(f"Chuva: {ultimo['precipitacao_mm']}mm")
    else:
        print("Nenhum registro encontrado")

    print("\nLoad OK — pronto para alertas.py")