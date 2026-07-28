#!/usr/bin/env python3
"""
Patch para substituir task_extrair_solo e task_transformar_solo
na DAG pipeline_agro.py para usar SoilGrids em vez de SmartSolos.
"""

PIPELINE_PATH = "/root/agro-monitor/etl/dags/pipeline_agro.py"

NOVA_EXTRAIR = '''def task_extrair_solo(**context):
    """Busca classificação de solo via SoilGrids (ISRIC) para pontos sem dados."""
    import requests as req_lib
    import time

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
    DESCRICAO_SIBCS = {
        "Latossolos": "Solo profundo, bem drenado, típico do Cerrado e regiões tropicais",
        "Argissolos": "Solo com acúmulo de argila em subsuperfície, muito comum no Brasil",
        "Cambissolos": "Solo jovem em formação, com horizontes pouco desenvolvidos",
        "Neossolos": "Solo pouco desenvolvido, raso ou com material mineral bruto",
        "Luvissolos": "Solo com argila de alta atividade, comum no semiárido nordestino",
        "Planossolos": "Solo com drenagem impedida, sujeito a encharcamento",
        "Gleissolos": "Solo hidromórfico, formado em áreas alagadas ou várzeas",
        "Organossolos": "Solo com alto teor de matéria orgânica",
        "Espodossolos": "Solo com acúmulo de matéria orgânica em subsuperfície",
        "Chernossolos": "Solo escuro e fértil, rico em matéria orgânica",
        "Nitossolos": "Solo bem estruturado, com cerosidade, geralmente fértil",
        "Vertissolos": "Solo argiloso que expande e contrai com variação de umidade",
        "Plintossolos": "Solo com plintita (mosqueado avermelhado), comum em várzeas",
    }

    # Só atualiza pontos sem dados de solo no registro mais recente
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

    ok = erros = 0
    for ponto_id, lat, lon in pontos_sem_solo:
        try:
            r = req_lib.get(
                SOILGRIDS_URL,
                params={"lon": float(lon), "lat": float(lat), "number_classes": 3},
                timeout=30,
            )
            r.raise_for_status()
            data = r.json()

            wrb_principal = data.get("wrb_class_name", "")
            wrb_prob = data.get("wrb_class_probability", [])
            top3 = [{"classe": c[0], "prob": c[1]} for c in wrb_prob[:3]]

            ordem_sibcs = WRB_PARA_SIBCS.get(wrb_principal, "Não classificado")
            descricao = DESCRICAO_SIBCS.get(ordem_sibcs, "")

            raw_data = {
                "wrb_classe": wrb_principal,
                "ordem_sibcs": ordem_sibcs,
                "descricao_solo": descricao,
                "wrb_top3": top3,
            }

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
    logger.info(f"SoilGrids: {ok} extraídos, {erros} erros")
'''

NOVA_TRANSFORMAR = '''def task_transformar_solo(**context):
    """Lê staging_solo (SoilGrids), normaliza e atualiza monitoramento."""
    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("SELECT id, ponto_id, raw_data FROM staging_solo WHERE processado = FALSE")
    rows = cur.fetchall()
    logger.info(f"Transformar solo: {len(rows)} registros")

    for row_id, ponto_id, raw in rows:
        try:
            d = raw if isinstance(raw, dict) else json.loads(raw)

            cur.execute("""
                UPDATE monitoramento SET
                    classe_solo   = %s,
                    ordem_solo    = %s,
                    subordem_solo = %s,
                    grande_grupo  = %s,
                    subgrupo      = %s
                WHERE ponto_id = %s
                  AND coletado_em >= NOW() - INTERVAL '2 hours'
            """, (
                d.get("wrb_classe", ""),
                d.get("ordem_sibcs", ""),
                d.get("descricao_solo", ""),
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
'''

with open(PIPELINE_PATH, "r") as f:
    conteudo = f.read()

# Substituir task_extrair_solo
inicio_extrair = conteudo.index("def task_extrair_solo(**context):")
fim_extrair = conteudo.index("# ============================================================\n# FASE 2", inicio_extrair)
conteudo = conteudo[:inicio_extrair] + NOVA_EXTRAIR + "\n\n" + conteudo[fim_extrair:]

# Substituir task_transformar_solo
inicio_transf = conteudo.index("def task_transformar_solo(**context):")
fim_transf = conteudo.index("# ============================================================\n# FASE 3", inicio_transf)
conteudo = conteudo[:inicio_transf] + NOVA_TRANSFORMAR + "\n\n" + conteudo[fim_transf:]

with open(PIPELINE_PATH, "w") as f:
    f.write(conteudo)

print("✅ pipeline_agro.py atualizado com SoilGrids!")