# etl/etl_soilgrids.py
# ETL para buscar classificação de solo via SoilGrids (ISRIC)
# e popular as colunas de solo na tabela monitoramento.
#
# Fluxo:
# 1. Busca todos os pontos ativos com lat/lon
# 2. Consulta SoilGrids /classification para cada ponto
# 3. Mapeia WRB → SiBCS (ordem brasileira)
# 4. Salva na tabela staging_solo
# 5. Atualiza monitoramento com os dados de solo

import os
import time
import logging
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/classification/query"

# Mapeamento WRB → SiBCS (ordem)
WRB_PARA_SIBCS = {
    "Acrisols":      "Argissolos",
    "Alisols":       "Argissolos",
    "Andosols":      "Cambissolos",
    "Arenosols":     "Neossolos",
    "Calcisols":     "Luvissolos",
    "Cambisols":     "Cambissolos",
    "Chernozems":    "Chernossolos",
    "Cryosols":      "Neossolos",
    "Durisols":      "Planossolos",
    "Ferralsols":    "Latossolos",
    "Fluvisols":     "Neossolos",
    "Gleysols":      "Gleissolos",
    "Gypsisols":     "Luvissolos",
    "Histosols":     "Organossolos",
    "Kastanozems":   "Chernossolos",
    "Leptosols":     "Neossolos",
    "Lixisols":      "Argissolos",
    "Luvisols":      "Luvissolos",
    "Nitisols":      "Nitossolos",
    "Phaeozems":     "Chernossolos",
    "Planosols":     "Planossolos",
    "Plinthosols":   "Plintossolos",
    "Podzols":       "Espodossolos",
    "Regosols":      "Neossolos",
    "Retisols":      "Argissolos",
    "Solonchaks":    "Planossolos",
    "Solonetz":      "Planossolos",
    "Stagnosols":    "Gleissolos",
    "Technosols":    "Neossolos",
    "Umbrisols":     "Cambissolos",
    "Vertisols":     "Vertissolos",
}

# Descrição resumida por ordem SiBCS
DESCRICAO_SIBCS = {
    "Latossolos":    "Solo profundo, bem drenado, típico do Cerrado e regiões tropicais",
    "Argissolos":    "Solo com acúmulo de argila em subsuperfície, muito comum no Brasil",
    "Cambissolos":   "Solo jovem em formação, com horizontes pouco desenvolvidos",
    "Neossolos":     "Solo pouco desenvolvido, raso ou com material mineral bruto",
    "Luvissolos":    "Solo com argila de alta atividade, comum no semiárido nordestino",
    "Planossolos":   "Solo com drenagem impedida, sujeito a encharcamento",
    "Gleissolos":    "Solo hidromórfico, formado em áreas alagadas ou várzeas",
    "Organossolos":  "Solo com alto teor de matéria orgânica",
    "Espodossolos":  "Solo com acúmulo de matéria orgânica em subsuperfície",
    "Chernossolos":  "Solo escuro e fértil, rico em matéria orgânica",
    "Nitossolos":    "Solo bem estruturado, com cerosidade, geralmente fértil",
    "Vertissolos":   "Solo argiloso que expande e contrai com variação de umidade",
    "Plintossolos":  "Solo com plintita (mosqueado avermelhado), comum em várzeas",
}


def get_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", 5435)),
        dbname=os.getenv("PG_DB", "agro"),
        user=os.getenv("PG_USER", "agro_app"),
        password=os.getenv("PG_PASSWORD"),
        connect_timeout=10,
    )


def buscar_pontos(conn) -> list:
    """Busca todos os pontos ativos com coordenadas."""
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT id, lat, lon, cultura, municipio, estado
        FROM pontos_monitorados
        WHERE ativo = TRUE
        AND lat IS NOT NULL
        AND lon IS NOT NULL
        ORDER BY estado, id
    """)
    pontos = [dict(r) for r in cur.fetchall()]
    cur.close()
    logger.info(f"{len(pontos)} pontos encontrados")
    return pontos


def consultar_soilgrids(lat: float, lon: float, ponto_id: str) -> dict:
    """
    Consulta SoilGrids para classificação WRB do solo.
    Retorna dicionário com classe WRB e mapeamento SiBCS.
    """
    try:
        r = requests.get(
            SOILGRIDS_URL,
            params={"lon": lon, "lat": lat, "number_classes": 3},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()

        wrb_principal = data.get("wrb_class_name", "")
        wrb_probabilidade = data.get("wrb_class_probability", [])

        # Top 3 classes com probabilidade
        top3 = [
            {"classe": c[0], "probabilidade": c[1]}
            for c in wrb_probabilidade[:3]
        ] if wrb_probabilidade else []

        # Mapear para SiBCS
        ordem_sibcs = WRB_PARA_SIBCS.get(wrb_principal, "Não classificado")
        descricao = DESCRICAO_SIBCS.get(ordem_sibcs, "")

        logger.info(f"{ponto_id}: {wrb_principal} → {ordem_sibcs}")

        return {
            "wrb_classe":      wrb_principal,
            "wrb_top3":        top3,
            "ordem_sibcs":     ordem_sibcs,
            "descricao_solo":  descricao,
        }

    except Exception as e:
        logger.error(f"SoilGrids falhou para {ponto_id}: {e}")
        return {}


def salvar_staging(conn, ponto_id: str, dados: dict):
    """Salva resultado no staging_solo."""
    import json
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO staging_solo (ponto_id, raw_data, processado)
        VALUES (%s, %s, FALSE)
        ON CONFLICT DO NOTHING
    """, (ponto_id, json.dumps(dados)))
    conn.commit()
    cur.close()


def atualizar_monitoramento(conn, ponto_id: str, dados: dict):
    """
    Atualiza as colunas de solo no registro mais recente
    de monitoramento para o ponto.
    """
    if not dados:
        return

    cur = conn.cursor()
    cur.execute("""
        UPDATE monitoramento
        SET classe_solo   = %s,
            ordem_solo    = %s,
            subordem_solo = %s,
            grande_grupo  = %s,
            subgrupo      = %s
        WHERE id = (
            SELECT id FROM monitoramento
            WHERE ponto_id = %s
            ORDER BY coletado_em DESC
            LIMIT 1
        )
    """, (
        dados.get("wrb_classe", ""),
        dados.get("ordem_sibcs", ""),
        dados.get("descricao_solo", ""),
        ", ".join([t["classe"] for t in dados.get("wrb_top3", [])]),
        str(dados.get("wrb_top3", [])),
        ponto_id,
    ))
    conn.commit()
    cur.close()


def verificar_staging_solo(conn) -> bool:
    """Verifica se a tabela staging_solo tem a coluna ponto_id."""
    cur = conn.cursor()
    cur.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'staging_solo'
    """)
    colunas = [r[0] for r in cur.fetchall()]
    cur.close()
    return "ponto_id" in colunas


def rodar_etl_soilgrids(limite: int = None):
    """
    Função principal — busca classificação de solo para todos os pontos.
    limite: processar apenas N pontos (útil para testes)
    """
    conn = get_connection()
    logger.info("Conexão com banco OK")

    # Verificar estrutura da staging_solo
    tem_ponto_id = verificar_staging_solo(conn)

    pontos = buscar_pontos(conn)
    if limite:
        pontos = pontos[:limite]
        logger.info(f"Limitando a {limite} pontos para teste")

    ok = 0
    erros = 0

    for i, ponto in enumerate(pontos):
        ponto_id = ponto["id"]
        lat = float(ponto["lat"])
        lon = float(ponto["lon"])

        dados = consultar_soilgrids(lat, lon, ponto_id)

        if dados:
            # Atualizar monitoramento
            atualizar_monitoramento(conn, ponto_id, dados)
            ok += 1
        else:
            erros += 1

        # Sleep para não sobrecarregar a API (máx ~1 req/seg)
        if i < len(pontos) - 1:
            time.sleep(1.2)

        # Log de progresso a cada 50 pontos
        if (i + 1) % 50 == 0:
            logger.info(f"Progresso: {i+1}/{len(pontos)} — OK: {ok}, Erros: {erros}")

    logger.info(f"ETL SoilGrids concluído — OK: {ok}, Erros: {erros}")
    conn.close()
    return ok, erros


# ============================================================
# Teste local — rode com: python3 etl/etl_soilgrids.py
# ============================================================
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    print("=== ETL SoilGrids — Teste com 5 pontos ===\n")
    ok, erros = rodar_etl_soilgrids(limite=5)
    print(f"\nResultado: {ok} OK, {erros} erros")