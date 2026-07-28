import os
import json
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import HTTPException
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", 5435)),
        dbname=os.getenv("PG_DB", "agro"),
        user=os.getenv("PG_USER", "agro_app"),
        password=os.getenv("PG_PASSWORD"),
        connect_timeout=10,
    )


# ------------------------------------------------------------
# Schemas
# ------------------------------------------------------------
class RecomendacaoRequest(BaseModel):
    ponto_id: str
    cultura:  str


class DefensivoRecomendado(BaseModel):
    nome_comercial:        str
    ingrediente_ativo:     str | None
    classe_toxicologica:   str | None
    classificacao_ambiental: str | None
    tipo:                  str | None
    pragas:                list[str] | None
    url_agrofit:           str | None
    titular:               str | None


class CategoriaDefensivos(BaseModel):
    categoria:   str
    total:       int
    top3:        list[DefensivoRecomendado]
    demais:      list[DefensivoRecomendado]


class RecomendacaoResponse(BaseModel):
    ponto_id:    str
    cultura:     str
    municipio:   str | None
    estado:      str | None
    solo:        str | None
    ordem_solo:  str | None
    descricao_solo: str | None
    clima:       dict
    alertas:     list[str]
    severidade:  str
    categorias_defensivos: list[CategoriaDefensivos]
    total_defensivos: int
    observacoes: list[str]


# ------------------------------------------------------------
# Ordem de prioridade toxicológica
# ------------------------------------------------------------
ORDEM_TOX = {
    "V": 0, "IV": 1, "III": 2, "II": 3, "I": 4,
}

ICONE_TOX = {
    "V":  "🟢 V — Improvável dano agudo",
    "IV": "🟡 IV — Pouco perigoso",
    "III":"🟠 III — Moderadamente perigoso",
    "II": "🔴 II — Muito perigoso",
    "I":  "⛔ I — Extremamente perigoso",
}

CATEGORIAS_ORDEM = [
    "Fungicida", "Inseticida", "Herbicida",
    "Acaricida", "Nematicida", "Bactericida",
    "Adjuvante", "Fertilizante Foliar",
]


# ------------------------------------------------------------
# Avaliação climática
# ------------------------------------------------------------
def avaliar_clima(dados: dict) -> tuple[list[str], list[str], str]:
    alertas     = []
    observacoes = []
    severidade  = "normal"

    temp_max     = dados.get("temp_max")
    precipitacao = dados.get("precipitacao_mm")
    umidade      = dados.get("umidade_pct")
    vento        = dados.get("vento_kmh")
    eto          = dados.get("eto_mm")

    if temp_max is not None:
        temp_max = float(temp_max)
        if temp_max > 38:
            alertas.append(f"Calor extremo: {temp_max}°C — risco severo de estresse térmico")
            severidade = "critico"
        elif temp_max > 35:
            alertas.append(f"Temperatura elevada: {temp_max}°C — monitorar estresse")
            if severidade != "critico":
                severidade = "atencao"
        elif temp_max < 10:
            alertas.append(f"Temperatura baixa: {temp_max}°C — risco de geada")
            severidade = "critico"

    if precipitacao is not None:
        precipitacao = float(precipitacao)
        if precipitacao < 3:
            alertas.append(f"Precipitação crítica: {precipitacao}mm — considere irrigação emergencial")
            severidade = "critico"
        elif precipitacao < 10:
            alertas.append(f"Precipitação baixa: {precipitacao}mm — atenção à umidade do solo")
            if severidade != "critico":
                severidade = "atencao"
        elif precipitacao > 80:
            alertas.append(f"Precipitação excessiva: {precipitacao}mm — risco de encharcamento")
            if severidade != "critico":
                severidade = "atencao"

    if umidade is not None:
        umidade = float(umidade)
        if umidade < 40:
            alertas.append(f"Umidade baixa: {umidade}% — favorável a pragas de solo seco")
            if severidade != "critico":
                severidade = "atencao"
        elif umidade > 85:
            observacoes.append(f"Umidade alta ({umidade}%) — monitorar fungos e doenças foliares")

    if vento is not None:
        vento = float(vento)
        if vento > 50:
            alertas.append(f"Vento forte: {vento} km/h — risco de acamamento")
            if severidade != "critico":
                severidade = "atencao"

    if eto is not None:
        eto = float(eto)
        if eto > 7:
            observacoes.append(f"ETo elevada ({eto}mm/dia) — demanda hídrica alta, reforçar irrigação")
        elif eto < 2:
            observacoes.append(f"ETo baixa ({eto}mm/dia) — condições de baixa evaporação")

    if not alertas:
        observacoes.insert(0, "Condições climáticas dentro do esperado para o período")

    return alertas, observacoes, severidade


# ------------------------------------------------------------
# Organizar defensivos por categoria
# ------------------------------------------------------------
def organizar_defensivos(defensivos_raw: list) -> tuple[list[CategoriaDefensivos], int]:
    """
    Organiza defensivos por categoria agronômica.
    Retorna top 3 por categoria + demais para busca.
    """
    if not defensivos_raw:
        return [], 0

    # Agrupar por categoria
    por_categoria: dict[str, list] = {}

    for d in defensivos_raw:
        # Campos no formato transformado (transform.py)
        tipo_raw = d.get("tipo", "") or ""
        categoria = tipo_raw if tipo_raw else "Outros"

        # Classe toxicológica
        tox_raw = d.get("classe_toxicologica", "") or ""
        tox = tox_raw.split(" - ")[0].strip() if " - " in tox_raw else tox_raw.strip()

        # Nome comercial
        nome = d.get("nome_comercial", "") or "N/D"

        # Ingrediente ativo
        ia_raw = d.get("ingrediente_ativo", "") or ""
        ia = ia_raw if isinstance(ia_raw, str) else ", ".join(ia_raw)

        # Pragas (podem não estar disponíveis no formato transformado)
        pragas = d.get("pragas", []) or []
        if isinstance(pragas, str):
            pragas = [pragas] if pragas else []

        defensivo = DefensivoRecomendado(
            nome_comercial=          nome,
            ingrediente_ativo=       ia[:200] if ia else None,
            classe_toxicologica=     ICONE_TOX.get(tox, tox_raw[:100] if tox_raw else None),
            classificacao_ambiental= (d.get("classe_ambiental") or "")[:100] or None,
            tipo=                    categoria,
            pragas=                  list(set(pragas))[:5] if pragas else None,
            url_agrofit=             d.get("url_agrofit"),
            titular=                 (d.get("titular") or "")[:100] or None,
        )

        por_categoria.setdefault(categoria, []).append((tox, defensivo))

    # Ordenar cada categoria por toxicidade (mais seguro primeiro)
    resultado = []
    total = 0

    # Processar na ordem preferida
    cats_ordenadas = []
    for cat in CATEGORIAS_ORDEM:
        if cat in por_categoria:
            cats_ordenadas.append(cat)
    # Adicionar categorias não previstas
    for cat in por_categoria:
        if cat not in cats_ordenadas:
            cats_ordenadas.append(cat)

    for cat in cats_ordenadas:
        lista = por_categoria[cat]
        lista_ord = sorted(lista, key=lambda x: ORDEM_TOX.get(x[0], 99))
        defensivos_ord = [d for _, d in lista_ord]

        total += len(defensivos_ord)
        resultado.append(CategoriaDefensivos(
            categoria= cat,
            total=     len(defensivos_ord),
            top3=      defensivos_ord[:3],
            demais=    defensivos_ord[3:],
        ))

    return resultado, total


# ------------------------------------------------------------
# Função principal
# ------------------------------------------------------------
def gerar_recomendacao(req: RecomendacaoRequest) -> RecomendacaoResponse:
    conn = None
    try:
        conn = get_connection()
        cur  = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT *
            FROM ultima_coleta
            WHERE ponto_id = %s
        """, (req.ponto_id,))

        dados = cur.fetchone()
        cur.close()

        if not dados:
            raise HTTPException(
                status_code=404,
                detail=f"Ponto '{req.ponto_id}' não encontrado ou sem dados coletados"
            )

        dados = dict(dados)

        # Defensivos armazenados como JSONB
        defensivos_raw = dados.get("defensivos_json") or []
        if isinstance(defensivos_raw, str):
            defensivos_raw = json.loads(defensivos_raw)

        # Avalia clima
        alertas, observacoes, severidade = avaliar_clima(dados)

        # Organiza defensivos por categoria
        categorias_defensivos, total_defensivos = organizar_defensivos(defensivos_raw)

        clima = {
            "temp_max":         dados.get("temp_max"),
            "temp_min":         dados.get("temp_min"),
            "precipitacao_mm":  dados.get("precipitacao_mm"),
            "umidade_pct":      dados.get("umidade_pct"),
            "vento_kmh":        dados.get("vento_kmh"),
            "eto_mm":           dados.get("eto_mm"),
            "cobertura_nuvens": dados.get("cobertura_nuvens"),
        }

        return RecomendacaoResponse(
            ponto_id=              req.ponto_id,
            cultura=               req.cultura,
            municipio=             dados.get("municipio"),
            estado=                dados.get("estado"),
            solo=                  dados.get("classe_solo"),
            ordem_solo=            dados.get("ordem_solo"),
            descricao_solo=        dados.get("subordem_solo"),
            clima=                 clima,
            alertas=               alertas,
            severidade=            severidade,
            categorias_defensivos= categorias_defensivos,
            total_defensivos=      total_defensivos,
            observacoes=           observacoes,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao gerar recomendação: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao gerar recomendação")
    finally:
        if conn:
            conn.close()