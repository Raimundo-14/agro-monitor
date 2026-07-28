# etl/alertas.py
# Motor de regras — avalia os dados mais recentes de cada ponto
# e gera alertas no banco. Ao final dispara webhook para o n8n
# com boletim agrupado por Estado → Cultura.

import os
import json
import logging
import requests
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timezone
from collections import defaultdict

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL")

# Mapa de UF para nome do estado
ESTADOS = {
    "ac": "Acre", "al": "Alagoas", "ap": "Amapá", "am": "Amazonas",
    "ba": "Bahia", "ce": "Ceará", "df": "Distrito Federal",
    "es": "Espírito Santo", "go": "Goiás", "ma": "Maranhão",
    "mt": "Mato Grosso", "ms": "Mato Grosso do Sul", "mg": "Minas Gerais",
    "pa": "Pará", "pb": "Paraíba", "pr": "Paraná", "pe": "Pernambuco",
    "pi": "Piauí", "rj": "Rio de Janeiro", "rn": "Rio Grande do Norte",
    "rs": "Rio Grande do Sul", "ro": "Rondônia", "rr": "Roraima",
    "sc": "Santa Catarina", "sp": "São Paulo", "se": "Sergipe",
    "to": "Tocantins",
}

# Ícones por cultura
ICONES_CULTURA = {
    "milho": "🌽", "soja": "🫘", "feijao_carioca": "🫘", "feijao_caupi": "🫘",
    "arroz": "🌾", "trigo": "🌾", "sorgo": "🌾", "aveia": "🌾",
    "cafe_arabica": "☕", "cafe_robusta": "☕", "cana_acucar": "🎋",
    "algodao": "🌿", "mandioca": "🥔", "batata": "🥔", "batata_doce": "🥔",
    "tomate": "🍅", "banana": "🍌", "manga": "🥭", "laranja": "🍊",
    "limao": "🍋", "uva": "🍇", "melao": "🍈", "melancia": "🍉",
    "abacaxi": "🍍", "mamao": "🍈", "coco": "🥥", "cacau": "🍫",
    "amendoim": "🥜", "girassol": "🌻", "gergelim": "🌱", "sisal": "🌿",
    "mamona": "🌿",
}

# Ícones por severidade
ICONES_SEVERIDADE = {
    "critico": "🔴",
    "atencao": "🟡",
    "ok":      "🟢",
}

# ============================================================
# REGRAS DE ALERTA
# ============================================================
REGRAS = [
    {
        "tipo":       "seca_critica",
        "severidade": "critico",
        "condicao":   lambda r: r.get("precipitacao_mm") is not None
                                and r["precipitacao_mm"] < 3,
        "mensagem":   lambda r: (
            f"Precipitação crítica ({r['precipitacao_mm']}mm). "
            f"Considere irrigação emergencial."
        ),
    },
    {
        "tipo":       "calor_extremo",
        "severidade": "critico",
        "condicao":   lambda r: r.get("temp_max") is not None
                                and float(r["temp_max"]) > 38,
        "mensagem":   lambda r: (
            f"Calor extremo ({r['temp_max']}°C). "
            f"Risco severo de estresse térmico."
        ),
    },
    {
        "tipo":       "calor_elevado",
        "severidade": "atencao",
        "condicao":   lambda r: r.get("temp_max") is not None
                                and 35 < float(r["temp_max"]) <= 38,
        "mensagem":   lambda r: (
            f"Temperatura elevada ({r['temp_max']}°C). "
            f"Monitorar estresse térmico."
        ),
    },
    {
        "tipo":       "umidade_baixa",
        "severidade": "atencao",
        "condicao":   lambda r: r.get("umidade_pct") is not None
                                and float(r["umidade_pct"]) < 40,
        "mensagem":   lambda r: (
            f"Umidade baixa ({r['umidade_pct']}%). "
            f"Condição favorável a pragas de ambiente seco."
        ),
    },
    {
        "tipo":       "vento_forte",
        "severidade": "atencao",
        "condicao":   lambda r: r.get("vento_kmh") is not None
                                and float(r["vento_kmh"]) > 50,
        "mensagem":   lambda r: (
            f"Vento forte ({r['vento_kmh']} km/h). "
            f"Risco de acamamento."
        ),
    },
    {
        "tipo":       "eto_elevada",
        "severidade": "atencao",
        "condicao":   lambda r: r.get("eto_mm") is not None
                                and float(r["eto_mm"]) > 7,
        "mensagem":   lambda r: (
            f"Evapotranspiração elevada ({r['eto_mm']}mm/dia). "
            f"Demanda hídrica alta."
        ),
    },
]


def get_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", 5435)),
        dbname=os.getenv("PG_DB", "agro"),
        user=os.getenv("PG_USER", "agro_app"),
        password=os.getenv("PG_PASSWORD"),
        connect_timeout=10,
    )


def buscar_ultimas_coletas(conn) -> list:
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("SELECT * FROM ultima_coleta")
    registros = [dict(r) for r in cur.fetchall()]
    cur.close()
    logger.info(f"{len(registros)} pontos encontrados para avaliar")
    return registros


def registrar_alerta(conn, ponto_id: str, cultura: str,
                     tipo: str, severidade: str, mensagem: str) -> int:
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO alertas (ponto_id, cultura, tipo, severidade, mensagem)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
    """, (ponto_id, cultura, tipo, severidade, mensagem))
    alerta_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    return alerta_id


def buscar_usuarios_do_ponto(conn, ponto_id: str) -> list:
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT u.id, u.nome, u.email, u.whatsapp, u.telegram_id
        FROM usuarios u
        JOIN usuarios_pontos up ON up.usuario_id = u.id
        WHERE up.ponto_id = %s
          AND up.notificar = TRUE
          AND u.ativo = TRUE
    """, (ponto_id,))
    usuarios = [dict(r) for r in cur.fetchall()]
    cur.close()
    return usuarios


def extrair_uf_municipio(ponto_id: str):
    """
    Extrai UF e município do ponto_id no formato 'uf-municipio-cultura'.
    Ex: 'pb-campina-grande-milho' → ('pb', 'campina grande')
    """
    partes = ponto_id.split("-")
    if len(partes) < 3:
        return "??", ponto_id
    uf = partes[0].lower()
    municipio = " ".join(partes[1:-1]).title()
    return uf, municipio


def processar_alertas(conn) -> list:
    registros = buscar_ultimas_coletas(conn)
    alertas_gerados = []

    for registro in registros:
        ponto_id = registro["ponto_id"]
        cultura  = registro.get("cultura", "")

        for regra in REGRAS:
            try:
                if not regra["condicao"](registro):
                    continue

                mensagem  = regra["mensagem"](registro)
                alerta_id = registrar_alerta(
                    conn, ponto_id, cultura,
                    regra["tipo"], regra["severidade"], mensagem
                )

                uf, municipio = extrair_uf_municipio(ponto_id)
                usuarios = buscar_usuarios_do_ponto(conn, ponto_id)

                alertas_gerados.append({
                    "alerta_id":  alerta_id,
                    "ponto_id":   ponto_id,
                    "uf":         uf,
                    "municipio":  municipio,
                    "cultura":    cultura,
                    "tipo":       regra["tipo"],
                    "severidade": regra["severidade"],
                    "mensagem":   mensagem,
                    "usuarios":   usuarios,
                })

                logger.info(
                    f"Alerta gerado: [{regra['severidade'].upper()}] "
                    f"{regra['tipo']} — {ponto_id}"
                )

            except Exception as e:
                logger.error(f"Erro ao avaliar regra {regra['tipo']} em {ponto_id}: {e}")
                continue

    logger.info(f"Total de alertas gerados: {len(alertas_gerados)}")
    return alertas_gerados


def agrupar_por_estado(alertas: list) -> dict:
    agrupado = defaultdict(lambda: defaultdict(list))
    for a in alertas:
        agrupado[a["uf"]][a["cultura"]].append(a)
    return dict(sorted(agrupado.items()))


def formatar_boletim_estado(uf: str, culturas: dict, total_estado: int) -> str:
    nome_estado = ESTADOS.get(uf, uf.upper())
    agora = datetime.now().strftime("%d/%m/%Y, %H:%M:%S")

    criticos = sum(
        1 for lista in culturas.values()
        for a in lista if a["severidade"] == "critico"
    )
    atencoes = sum(
        1 for lista in culturas.values()
        for a in lista if a["severidade"] == "atencao"
    )

    linhas = [
        f"🌱 *AGROMONITOR — {nome_estado}*",
        f"📅 {agora}",
        "━━━━━━━━━━━━━━━━━━━━━━",
    ]

    if criticos:
        linhas.append(f"🔴 *ALERTAS CRÍTICOS ({criticos})*")
    if atencoes:
        linhas.append(f"🟡 *ATENÇÃO ({atencoes})*")

    linhas.append("")

    for cultura, lista_alertas in sorted(culturas.items()):
        icone = ICONES_CULTURA.get(cultura, "🌿")
        label = cultura.replace("_", " ").title()
        n = len(lista_alertas)
        linhas.append(f"{icone} *{label}* ({n} alerta{'s' if n > 1 else ''})")

        for a in lista_alertas:
            sev_icone = ICONES_SEVERIDADE.get(a["severidade"], "⚪")
            linhas.append(f"  {sev_icone} {a['municipio']} — {a['mensagem']}")

        linhas.append("")

    linhas += [
        "━━━━━━━━━━━━━━━━━━━━━━",
        f"📊 Total: {total_estado} alerta{'s' if total_estado > 1 else ''} | Acesse: agro.jrautomacao.cloud",
    ]

    return "\n".join(linhas)


def disparar_webhook(alertas: list):
    """
    Envia um boletim por estado para o n8n via POST.
    Sleep de 2s entre cada estado para evitar rate limit do Telegram.
    """
    if not alertas:
        logger.info("Nenhum alerta para disparar")
        return

    if not N8N_WEBHOOK_URL or "seu_token" in N8N_WEBHOOK_URL:
        logger.warning("N8N_WEBHOOK_URL não configurado — pulando disparo")
        return

    agrupado = agrupar_por_estado(alertas)

    for uf, culturas in agrupado.items():
        total_estado = sum(len(v) for v in culturas.values())
        mensagem_formatada = formatar_boletim_estado(uf, culturas, total_estado)

        payload = {
            "uf":        uf,
            "estado":    ESTADOS.get(uf, uf.upper()),
            "total":     total_estado,
            "mensagem":  mensagem_formatada,
            "alertas":   [a for lista in culturas.values() for a in lista],
            "gerado_em": datetime.now(timezone.utc).isoformat(),
        }

        try:
            r = requests.post(
                N8N_WEBHOOK_URL,
                json=payload,
                timeout=10,
                headers={"Content-Type": "application/json"},
            )
            r.raise_for_status()
            logger.info(f"Webhook disparado — {ESTADOS.get(uf, uf)} ({total_estado} alertas) — status {r.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Falha ao disparar webhook para {uf}: {e}")

        time.sleep(2)  # Evita rate limit do Telegram — FORA do try/except


def marcar_notificados(conn, alerta_ids: list):
    if not alerta_ids:
        return
    cur = conn.cursor()
    cur.execute("""
        UPDATE alertas
        SET notificado = TRUE,
            notificado_em = NOW()
        WHERE id = ANY(%s)
    """, (alerta_ids,))
    conn.commit()
    cur.close()
    logger.info(f"{len(alerta_ids)} alertas marcados como notificados")


# ============================================================
# Teste local — rode com: python3 etl/alertas.py
# ============================================================
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    print("Conectando ao banco...")
    conn = get_connection()
    print("Conexão OK\n")

    print("Processando alertas...")
    alertas = processar_alertas(conn)

    if alertas:
        print(f"\n{len(alertas)} alerta(s) gerado(s):")
        agrupado = agrupar_por_estado(alertas)
        for uf, culturas in agrupado.items():
            total = sum(len(v) for v in culturas.values())
            print(f"\n{'='*50}")
            print(formatar_boletim_estado(uf, culturas, total))
    else:
        print("Nenhum alerta gerado")

    print("\nDisparando webhook...")
    disparar_webhook(alertas)

    conn.close()
    print("\nAlertas OK")