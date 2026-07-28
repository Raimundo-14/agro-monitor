#!/usr/bin/env python3
"""
Patch para expandir mapa_culturas no extract.py com todas as 80 culturas.
Rodar na VPS: python3 patch_mapa_culturas.py
"""

import re

EXTRACT_PATH = "/opt/airflow/etl/extract.py"

NOVO_MAPA = '''    mapa_culturas = {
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
    }'''

with open(EXTRACT_PATH, "r") as f:
    conteudo = f.read()

# Localizar o bloco mapa_culturas atual
padrao = r"    mapa_culturas = \{.*?\}"
match = re.search(padrao, conteudo, re.DOTALL)

if match:
    conteudo_novo = conteudo[:match.start()] + NOVO_MAPA + conteudo[match.end():]
    with open(EXTRACT_PATH, "w") as f:
        f.write(conteudo_novo)
    print("✅ mapa_culturas atualizado com 80 culturas!")
    print(f"   Posição: {match.start()} → {match.end()}")
else:
    print("❌ Bloco mapa_culturas não encontrado. Verifique o arquivo manualmente.")