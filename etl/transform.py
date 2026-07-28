# etl/transform.py
# Recebe os dados brutos do extract.py e os normaliza
# para o formato exato das colunas do banco PostgreSQL.

import logging
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _safe_float(valor) -> float | None:
    """Converte para float com segurança — retorna None se falhar."""
    try:
        return float(valor) if valor is not None else None
    except (TypeError, ValueError):
        return None


def _safe_str(valor, max_len: int = 255) -> str | None:
    """Converte para string com segurança — trunca se necessário."""
    if valor is None:
        return None
    return str(valor)[:max_len]


def transformar_solo(solo_raw: dict) -> dict:
    """
    Normaliza a resposta do SmartSolos Expert.
    Extrai os 4 níveis do SiBCS de forma segura.
    """
    if not solo_raw:
        logger.warning("SmartSolos retornou vazio — solo será nulo no banco")
        return {
            "classe_solo":   None,
            "ordem_solo":    None,
            "subordem_solo": None,
            "grande_grupo":  None,
            "subgrupo":      None,
        }

    return {
        "classe_solo":   _safe_str(solo_raw.get("classification")),
        "ordem_solo":    _safe_str(solo_raw.get("order")),
        "subordem_solo": _safe_str(solo_raw.get("suborder")),
        "grande_grupo":  _safe_str(solo_raw.get("great_group")),
        "subgrupo":      _safe_str(solo_raw.get("subgroup")),
    }


def transformar_clima(clima_raw: dict) -> dict:
    """
    Normaliza a resposta da ClimAPI.
    Converte todos os valores para float com segurança.
    """
    if not clima_raw:
        logger.warning("ClimAPI retornou vazio — clima será nulo no banco")
        return {
            "temp_max":         None,
            "temp_min":         None,
            "precipitacao_mm":  None,
            "umidade_pct":      None,
            "vento_kmh":        None,
            "eto_mm":           None,
            "cobertura_nuvens": None,
        }

    return {
        "temp_max":         _safe_float(clima_raw.get("tmax")),
        "temp_min":         _safe_float(clima_raw.get("tmin")),
        "precipitacao_mm":  _safe_float(clima_raw.get("precipitation")),
        "umidade_pct":      _safe_float(clima_raw.get("humidity")),
        "vento_kmh":        _safe_float(clima_raw.get("wind_speed")),
        "eto_mm":           _safe_float(clima_raw.get("eto")),
        "cobertura_nuvens": _safe_float(clima_raw.get("cloud_cover")),
    }

def transformar_defensivos(defensivos_raw: list) -> list:
    if not defensivos_raw:
        logger.warning("AGROFIT retornou vazio — defensivos será lista vazia")
        return []

    resultado = []
    for item in defensivos_raw:
        # Campos reais retornados pelo AGROFIT
        marcas = item.get("marca_comercial", [])
        nome   = marcas[0] if isinstance(marcas, list) and marcas else str(marcas)
        if not nome:
            continue

        classes = item.get("classe_categoria_agronomica", [])
        tipo    = classes[0] if isinstance(classes, list) and classes else str(classes)

        ings = item.get("ingrediente_ativo", [])
        ing  = ings[0] if isinstance(ings, list) and ings else str(ings)

        resultado.append({
            "nome_comercial":      _safe_str(nome),
            "ingrediente_ativo":   _safe_str(ing),
            "classe_toxicologica": _safe_str(item.get("classificacao_toxicologica")),
            "classe_ambiental":    _safe_str(item.get("classificacao_ambiental")),
            "tipo":                _safe_str(tipo),
            "titular":             _safe_str(item.get("titular_registro")),
            "biologico":           item.get("produto_biologico", False),
        })

    logger.info(f"Defensivos normalizados: {len(resultado)} produtos")
    return resultado

def transformar(raw: dict) -> dict:
    """
    Função principal — recebe o dicionário bruto do extract.py
    e retorna o registro pronto para inserir no PostgreSQL.
    """
    meta = raw["meta"]

    solo       = transformar_solo(raw.get("solo", {}))
    clima      = transformar_clima(raw.get("clima", {}))
    defensivos = transformar_defensivos(raw.get("defensivos", []))

    registro = {
        # Identificação do ponto
        "ponto_id":    meta["id"],
        "coletado_em": datetime.now(timezone.utc).isoformat(),

        # Solo
        "classe_solo":   solo["classe_solo"],
        "ordem_solo":    solo["ordem_solo"],
        "subordem_solo": solo["subordem_solo"],
        "grande_grupo":  solo["grande_grupo"],
        "subgrupo":      solo["subgrupo"],

        # Clima
        "temp_max":         clima["temp_max"],
        "temp_min":         clima["temp_min"],
        "precipitacao_mm":  clima["precipitacao_mm"],
        "umidade_pct":      clima["umidade_pct"],
        "vento_kmh":        clima["vento_kmh"],
        "eto_mm":           clima["eto_mm"],
        "cobertura_nuvens": clima["cobertura_nuvens"],

        # Defensivos
        "defensivos_json": defensivos,
    }

    logger.info(f"Transform concluído: {meta['id']} — {registro['coletado_em']}")
    return registro


# ------------------------------------------------------------
# Teste local — rode com: python3 etl/transform.py
# ------------------------------------------------------------
if __name__ == "__main__":
    raw_simulado = {
        "meta": {
            "id":      "pe-caruaru-milho",
            "lat":     -8.2826,
            "lon":     -35.9736,
            "cultura": "milho",
            "perfil_solo": {"textura": "argilosa"},
        },
        "solo": {
            "classification": "Latossolo Vermelho-Amarelo Distrófico típico",
            "order":          "Latossolo",
            "suborder":       "Vermelho-Amarelo",
            "great_group":    "Distrófico",
            "subgroup":       "típico",
        },
        "clima": {
            "tmax":         36.4,
            "tmin":         22.1,
            "precipitation": 2.3,
            "humidity":     38.5,
            "wind_speed":   12.3,
            "eto":          5.8,
            "cloud_cover":  15.0,
        },
        "defensivos": [
            {
                "nome_comercial":      "Azoxistrobina 250 SC",
                "ingrediente_ativo":   "Azoxistrobina",
                "classe_toxicologica": "IV",
                "classe_ambiental":    "III",
                "tipo":                "Fungicida",
                "titular":             "Syngenta",
            },
            {
                "nome_comercial":      "Imidacloprido 700 WG",
                "ingrediente_ativo":   "Imidacloprido",
                "classe_toxicologica": "III",
                "classe_ambiental":    "II",
                "tipo":                "Inseticida",
                "titular":             "Bayer",
            },
        ],
    }

    registro = transformar(raw_simulado)

    print("\n--- REGISTRO TRANSFORMADO ---")
    for chave, valor in registro.items():
        if chave != "defensivos_json":
            print(f"  {chave}: {valor}")

    print(f"\n  defensivos_json: {len(registro['defensivos_json'])} produtos")
    for d in registro["defensivos_json"]:
        print(f"    - {d['nome_comercial']} ({d['tipo']}) — Classe tox: {d['classe_toxicologica']}")

    print("\nTransform OK — pronto para load.py")