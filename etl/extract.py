# etl/extract.py
# Extração de dados das APIs em paralelo.
# - Open-Meteo: dados climáticos (gratuito, sem token)
# - AGROFIT: defensivos registrados no MAPA
# - SmartSolos: classificação de solo (endpoint a confirmar)

import os
import requests
import concurrent.futures
import logging
import warnings
from dotenv import load_dotenv
load_dotenv()
warnings.filterwarnings('ignore')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

AGROAPI_KEY    = os.getenv("AGROAPI_KEY")
AGROAPI_SECRET = os.getenv("AGROAPI_SECRET")
TIMEOUT        = 30


def obter_token_agroapi() -> str:
    import base64
    credencial = base64.b64encode(
        f"{AGROAPI_KEY}:{AGROAPI_SECRET}".encode()
    ).decode()
    try:
        r = requests.post(
            "https://api.cnptia.embrapa.br/token",
            data={"grant_type": "client_credentials"},
            headers={
                "Authorization": f"Basic {credencial}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            verify=False,
            timeout=15,
        )
        r.raise_for_status()
        return r.json().get("access_token", "")
    except Exception as e:
        logger.error(f"Erro ao obter token AgroAPI: {e}")
        return ""


# ------------------------------------------------------------
# Open-Meteo — dados climáticos (gratuito, sem token)
# ------------------------------------------------------------
def extrair_clima(lat: float, lon: float) -> dict:
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude":      lat,
        "longitude":     lon,
        "daily":         "temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max",
        "hourly":        "relativehumidity_2m,et0_fao_evapotranspiration,cloudcover",
        "timezone":      "America/Sao_Paulo",
        "forecast_days": 1,
    }
    try:
        r = requests.get(url, params=params, timeout=TIMEOUT)
        r.raise_for_status()
        dados  = r.json()
        daily  = dados.get("daily", {})
        hourly = dados.get("hourly", {})

        umid_lista   = hourly.get("relativehumidity_2m", [])
        eto_lista    = hourly.get("et0_fao_evapotranspiration", [])
        nuvens_lista = hourly.get("cloudcover", [])

        resultado = {
            "tmax":          daily.get("temperature_2m_max",  [None])[0],
            "tmin":          daily.get("temperature_2m_min",  [None])[0],
            "precipitation": daily.get("precipitation_sum",   [None])[0],
            "wind_speed":    daily.get("windspeed_10m_max",   [None])[0],
            "humidity":      round(sum(umid_lista)   / len(umid_lista),   1) if umid_lista   else None,
            "eto":           round(sum(eto_lista),                        2) if eto_lista    else None,
            "cloud_cover":   round(sum(nuvens_lista) / len(nuvens_lista), 1) if nuvens_lista else None,
        }
        logger.info(f"Open-Meteo OK — tmax={resultado['tmax']}°C, chuva={resultado['precipitation']}mm")
        return resultado
    except Exception as e:
        logger.error(f"Open-Meteo falhou: {e}")
        return {}


# ------------------------------------------------------------
# AGROFIT — defensivos registrados no MAPA
# URL confirmada: https://api.cnptia.embrapa.br/agrofit/v1
# ------------------------------------------------------------
def extrair_defensivos(cultura: str) -> list:
    token = obter_token_agroapi()
    if not token:
        return []

    headers = {"Authorization": f"Bearer {token}"}

    # Mapeia nomes internos para nomes aceitos pelo AGROFIT
    mapa_culturas = {
        # Grãos e cereais
        "milho":          "milho",
        "soja":           "soja",
        "arroz":          "arroz",
        "trigo":          "trigo",
        "aveia":          "aveia",
        "cevada":         "cevada",
        "centeio":        "centeio",
        "sorgo":          "sorgo",
        "canola":         "canola",
        "girassol":       "girassol",
        "quinoa":         "quinoa",
        "linho":          "linho",
        # Leguminosas
        "feijao_carioca": "feijão",
        "feijao_caupi":   "feijão",
        "amendoim":       "amendoim",
        "ervilha":        "ervilha",
        "grao_de_bico":   "grão-de-bico",
        "fava":           "fava",
        # Raízes e tubérculos
        "mandioca":       "mandioca",
        "batata":         "batata",
        "batata_doce":    "batata-doce",
        "inhame":         "inhame",
        "beterraba":      "beterraba",
        # Hortaliças
        "tomate":         "tomate",
        "cebola":         "cebola",
        "alho":           "alho",
        "pimentao":       "pimentão",
        "pimenta":        "pimenta",
        "pepino":         "pepino",
        "alface":         "alface",
        "repolho":        "repolho",
        "couve":          "couve",
        "cenoura":        "cenoura",
        "espinafre":      "espinafre",
        "abobora":        "abóbora",
        # Frutas tropicais
        "banana":         "banana",
        "manga":          "manga",
        "mamao":          "mamão",
        "abacaxi":        "abacaxi",
        "maracuja":       "maracujá",
        "goiaba":         "goiaba",
        "acerola":        "acerola",
        "coco":           "coco",
        "laranja":        "laranja",
        "limao":          "limão",
        "tangerina":      "tangerina",
        "melao":          "melão",
        "melancia":       "melancia",
        "graviola":       "graviola",
        "umbu":           "umbu",
        "pitanga":        "pitanga",
        "jabuticaba":     "jabuticaba",
        "abacate":        "abacate",
        # Frutas temperadas
        "uva":            "uva",
        "maca":           "maçã",
        "pera":           "pera",
        "pessego":        "pêssego",
        "ameixa":         "ameixa",
        "figo":           "figo",
        "kiwi":           "kiwi",
        "azeitona":       "azeitona",
        "noz_pecan":      "nogueira-pecã",
        "macadamia":      "macadâmia",
        # Culturas industriais
        "cana_acucar":    "cana-de-açúcar",
        "algodao":        "algodão",
        "cafe_arabica":   "café",
        "cafe_robusta":   "café",
        "cacau":          "cacau",
        "fumo":           "fumo",
        "mamona":         "mamona",
        "gergelim":       "gergelim",
        "sisal":          "sisal",
        "dende":          "dendê",
        "seringueira":    "seringueira",
        "guarana":        "guaraná",
        "erva_mate":      "erva-mate",
        # Silvicultura
        "eucalipto":      "eucalipto",
        "pinus":          "pinus",
        # Castanhas
        "castanha_caju":  "caju",
        "castanha_para":  "castanha-do-brasil",
    }
    cultura_agrofit = mapa_culturas.get(cultura, cultura)

    try:
        r = requests.get(
            "https://api.cnptia.embrapa.br/agrofit/v1/produtos-formulados",
            params={"cultura": cultura_agrofit},
            headers=headers,
            verify=False,
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        dados = r.json()
        result = dados if isinstance(dados, list) else []
        logger.info(f"AGROFIT OK — {len(result)} produtos para {cultura_agrofit}")
        return result
    except Exception as e:
        logger.error(f"AGROFIT falhou: {e}")
        return []


# ------------------------------------------------------------
# SmartSolos Expert — classificação de solo
# URL base: https://api.cnptia.embrapa.br/smartsolos/expert/v1
# Endpoint exato a confirmar via API Console
# ------------------------------------------------------------
def extrair_solo(perfil: dict) -> dict:
    token = obter_token_agroapi()
    if not token:
        return {}

    headers = {"Authorization": f"Bearer {token}"}
    base    = "https://api.cnptia.embrapa.br/smartsolos/expert/v1"

    # Endpoints a testar em ordem
    endpoints = ["/classification", "/classify", "/solo", "/sibcs"]
    for ep in endpoints:
        try:
            r = requests.post(
                base + ep,
                json=perfil,
                headers=headers,
                verify=False,
                timeout=TIMEOUT,
            )
            if r.status_code == 200:
                logger.info(f"SmartSolos OK via {ep}")
                return r.json()
            elif r.status_code not in [404]:
                logger.warning(f"SmartSolos {ep}: status {r.status_code}")
        except Exception as e:
            logger.error(f"SmartSolos {ep} falhou: {e}")

    logger.warning("SmartSolos: nenhum endpoint respondeu")
    return {}


# ------------------------------------------------------------
# Extração paralela
# ------------------------------------------------------------
def extrair_tudo(ponto: dict) -> dict:
    logger.info(f"Extraindo: {ponto['id']} — {ponto['cultura']}")

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        f_clima = executor.submit(extrair_clima,      ponto["lat"], ponto["lon"])
        f_agro  = executor.submit(extrair_defensivos, ponto["cultura"])
        f_solo  = executor.submit(extrair_solo,       ponto.get("perfil_solo", {}))

    return {
        "meta":       ponto,
        "clima":      f_clima.result(),
        "defensivos": f_agro.result(),
        "solo":       f_solo.result(),
    }


# ------------------------------------------------------------
# Teste local — python3 etl/extract.py
# ------------------------------------------------------------
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()  # ← deve ser a primeira linha do bloco
    
    import os
    # força as variáveis globais após o load
    AGROAPI_KEY    = os.getenv("AGROAPI_KEY")
    AGROAPI_SECRET = os.getenv("AGROAPI_SECRET")

    ponto_teste = {
        "id":      "pe-caruaru-milho",
        "lat":     -8.2826,
        "lon":     -35.9736,
        "cultura": "milho",
        "perfil_solo": {"textura": "argilosa", "cor": "vermelho-amarelado"},
    }

    print("\n=== CLIMA (Open-Meteo) ===")
    clima = extrair_clima(ponto_teste["lat"], ponto_teste["lon"])
    for k, v in clima.items():
        print(f"  {k}: {v}")

    print("\n=== DEFENSIVOS (AGROFIT) ===")
    defensivos = extrair_defensivos(ponto_teste["cultura"])
    print(f"  {len(defensivos)} produtos encontrados")
    if defensivos:
        d = defensivos[0]
        print(f"  Primeiro: {d.get('marca_comercial', ['N/D'])[0]}")
        print(f"  Classe: {d.get('classe_categoria_agronomica', ['N/D'])[0]}")
        print(f"  Tox: {d.get('classificacao_toxicologica', 'N/D')}")

    print("\n=== SOLO (SmartSolos) ===")
    solo = extrair_solo(ponto_teste["perfil_solo"])
    print(f"  Resultado: {solo}")