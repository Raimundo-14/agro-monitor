#!/usr/bin/env python3
"""
Patch para adicionar sleep entre disparos de webhook por estado.
Evita rate limit do Telegram.
"""

ALERTAS_PATH = "/root/agro-monitor/etl/alertas.py"

with open(ALERTAS_PATH, "r") as f:
    conteudo = f.read()

# 1. Adicionar import time após import requests
if "import time" not in conteudo:
    conteudo = conteudo.replace("import requests", "import requests\nimport time")
    print("✅ import time adicionado")
else:
    print("ℹ️  import time já existe")

# 2. Adicionar sleep após o log de webhook disparado
antigo = '            logger.info(f"Webhook disparado — {ESTADOS.get(uf, uf)} ({total_estado} alertas) — status {r.status_code}")'
novo   = '            logger.info(f"Webhook disparado — {ESTADOS.get(uf, uf)} ({total_estado} alertas) — status {r.status_code}")\n        time.sleep(2)  # Evita rate limit do Telegram'

if "time.sleep(2)" not in conteudo:
    if antigo in conteudo:
        conteudo = conteudo.replace(antigo, novo)
        print("✅ sleep(2) adicionado após cada disparo")
    else:
        print("❌ Trecho não encontrado — verifique manualmente")
else:
    print("ℹ️  sleep já existe")

with open(ALERTAS_PATH, "w") as f:
    f.write(conteudo)

print("\n✅ Patch aplicado com sucesso!")