# dashboard/app.py
# Dashboard AgroMonitor — Streamlit
# Cinco telas: Mapa público, Recomendação, Painel Analítico, Alertas e Meus Pontos

import os
import requests
import psycopg2
import pandas as pd
import plotly.express as px
import streamlit as st
import folium
from streamlit_folium import st_folium
from streamlit_cookies_manager import EncryptedCookieManager
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="AgroMonitor",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = os.getenv("API_URL", "http://localhost:8001")
COOKIE_PASSWORD = os.getenv("JWT_SECRET", "agromonitor-cookie-secret-2026")[:32].ljust(32, "0")

# ------------------------------------------------------------
# Cookies — sessão persistente
# ------------------------------------------------------------
cookies = EncryptedCookieManager(prefix="agro_", password=COOKIE_PASSWORD)
if not cookies.ready():
    st.stop()

# ------------------------------------------------------------
# Conexão com o banco
# ------------------------------------------------------------
@st.cache_resource
def get_connection():
    return psycopg2.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", 5435)),
        dbname=os.getenv("PG_DB", "agro"),
        user=os.getenv("PG_USER", "agro_app"),
        password=os.getenv("PG_PASSWORD"),
        connect_timeout=10,
    )

@st.cache_data(ttl=300)
def buscar_pontos():
    try:
        r = requests.get(f"{API_URL}/pontos/publico", timeout=10)
        return r.json().get("pontos", [])
    except:
        return []

@st.cache_data(ttl=300)
def buscar_alertas_publicos():
    try:
        r = requests.get(f"{API_URL}/alertas/publico", timeout=10)
        return r.json().get("alertas", [])
    except:
        return []

@st.cache_data(ttl=600)
def buscar_culturas():
    try:
        r = requests.get(f"{API_URL}/culturas", timeout=10)
        return r.json().get("culturas", [])
    except:
        return []

# ------------------------------------------------------------
# Estado da sessão — restaurar do cookie
# ------------------------------------------------------------
if "token" not in st.session_state:
    st.session_state.token = cookies.get("token") or None
if "usuario_nome" not in st.session_state:
    st.session_state.usuario_nome = cookies.get("usuario_nome") or None
if "pagina" not in st.session_state:
    st.session_state.pagina = "mapa"

def fazer_login(token: str, nome: str):
    st.session_state.token = token
    st.session_state.usuario_nome = nome
    cookies["token"] = token
    cookies["usuario_nome"] = nome
    cookies.save()

def fazer_logout():
    st.session_state.token = None
    st.session_state.usuario_nome = None
    cookies["token"] = ""
    cookies["usuario_nome"] = ""
    cookies.save()

# ------------------------------------------------------------
# Sidebar
# ------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🌱 AgroMonitor")
    st.divider()

    st.markdown("### Navegação")
    if st.button("🗺️ Mapa de Monitoramento", use_container_width=True):
        st.session_state.pagina = "mapa"
    if st.button("🌾 Recomendação Agronômica", use_container_width=True):
        st.session_state.pagina = "recomendacao"
    if st.button("📊 Painel Analítico", use_container_width=True):
        st.session_state.pagina = "painel"

    st.divider()

    if st.session_state.token:
        nome_curto = (st.session_state.usuario_nome or "Usuário").split()[0]
        st.success(f"Olá, {nome_curto}!")
        if st.button("🔔 Meus Alertas", use_container_width=True):
            st.session_state.pagina = "alertas"
        if st.button("⚙️ Meus Pontos", use_container_width=True):
            st.session_state.pagina = "pontos_usuario"
        if st.button("Sair", use_container_width=True):
            fazer_logout()
            st.rerun()
    else:
        st.markdown("### Acesso")
        aba = st.radio("", ["Entrar", "Cadastrar"], horizontal=True)

        if aba == "Entrar":
            email = st.text_input("E-mail", key="login_email")
            senha = st.text_input("Senha", type="password", key="login_senha")
            if st.button("Entrar", use_container_width=True):
                try:
                    r = requests.post(f"{API_URL}/auth/login",
                        json={"email": email, "senha": senha}, timeout=10)
                    if r.status_code == 200:
                        dados = r.json()
                        fazer_login(dados["access_token"], dados.get("nome", email))
                        st.success("Login realizado!")
                        st.rerun()
                    else:
                        st.error("E-mail ou senha incorretos")
                except:
                    st.error("Erro ao conectar na API")
        else:
            nome  = st.text_input("Nome completo")
            email = st.text_input("E-mail", key="cad_email")
            senha = st.text_input("Senha", type="password", key="cad_senha")
            whats = st.text_input("WhatsApp (opcional)", placeholder="5581999990000")
            if st.button("Cadastrar", use_container_width=True):
                try:
                    payload = {"nome": nome, "email": email, "senha": senha}
                    if whats:
                        payload["whatsapp"] = whats
                    r = requests.post(f"{API_URL}/auth/cadastro",
                        json=payload, timeout=10)
                    if r.status_code == 200:
                        st.success("Cadastro realizado! Faça login.")
                    else:
                        st.error(r.json().get("detail", "Erro ao cadastrar"))
                except:
                    st.error("Erro ao conectar na API")


# ============================================================
# TELA 1 — MAPA
# ============================================================
def tela_mapa():
    st.title("🗺️ Mapa de Monitoramento Agrícola")
    st.caption("Pontos monitorados em tempo real — atualizado diariamente às 1h da manhã")

    pontos  = buscar_pontos()
    alertas = buscar_alertas_publicos()

    if not pontos:
        st.warning("Nenhum ponto monitorado encontrado.")
        return

    col1, col2, col3, col4 = st.columns(4)
    criticos = sum(1 for a in alertas if a.get("severidade") == "critico")
    atencao  = sum(1 for a in alertas if a.get("severidade") == "atencao")
    col1.metric("Pontos monitorados", len(pontos))
    col2.metric("Alertas críticos",   criticos)
    col3.metric("Alertas atenção",    atencao)
    col4.metric("Total de alertas",   len(alertas))

    st.divider()
    col_mapa, col_lista = st.columns([2, 1])

    with col_mapa:
        m = folium.Map(location=[-15.0, -50.0], zoom_start=4, tiles="CartoDB positron")

        alertas_por_ponto = {}
        for a in alertas:
            pid = a["ponto_id"]
            alertas_por_ponto.setdefault(pid, []).append(a)

        for p in pontos:
            lat = float(p["lat"])
            lon = float(p["lon"])
            pid = p["id"]
            al  = alertas_por_ponto.get(pid, [])
            cor = "red" if any(a["severidade"] == "critico" for a in al) \
                  else "orange" if any(a["severidade"] == "atencao" for a in al) \
                  else "green"

            popup_html = f"""
            <b>{p['nome']}</b><br>
            Cultura: {p['cultura']}<br>
            Município: {p['municipio']}/{p['estado']}<br>
            Temp. máx: {p.get('temp_max') or 'N/D'}°C<br>
            Chuva: {p.get('precipitacao_mm') or 'N/D'}mm<br>
            Solo: {p.get('classe_solo') or 'N/D'}<br>
            Alertas: {len(al)}
            """
            folium.CircleMarker(
                location=[lat, lon], radius=10,
                color=cor, fill=True, fill_color=cor, fill_opacity=0.8,
                popup=folium.Popup(popup_html, max_width=250),
                tooltip=p["nome"],
            ).add_to(m)

        legenda = """
        <div style="position:fixed;bottom:30px;left:30px;z-index:1000;
             background:white;padding:10px;border-radius:8px;
             border:1px solid #ccc;font-size:12px">
        <b>Legenda</b><br>🔴 Crítico<br>🟠 Atenção<br>🟢 Normal
        </div>
        """
        m.get_root().html.add_child(folium.Element(legenda))
        st_folium(m, width=700, height=500)

    with col_lista:
        st.markdown("### Alertas recentes")
        if alertas:
            for a in alertas[:10]:
                icone = "🔴" if a["severidade"] == "critico" else "🟡"
                with st.expander(f"{icone} {a['ponto_id']}"):
                    st.write(a["mensagem"])
                    st.caption(a["gerado_em"])
        else:
            st.info("Nenhum alerta ativo")

        st.divider()
        st.markdown("### Pontos")
        df = pd.DataFrame(pontos)[["nome", "municipio", "estado", "cultura"]]
        st.dataframe(df, use_container_width=True, hide_index=True)


# ============================================================
# EXPLICAÇÃO DOS ALERTAS
# ============================================================
EXPLICACOES_ALERTA = {
    "seca_critica": {
        "titulo": "🌵 Por que esse alerta de seca?",
        "texto": "A chuva registrada está abaixo de 3mm, o que é insuficiente para a maioria das culturas. "
                 "Sem irrigação, as plantas podem sofrer estresse hídrico severo em poucos dias, "
                 "reduzindo a produtividade ou causando perdas.",
        "acao": "Verifique o sistema de irrigação e considere irrigar nas próximas 24-48 horas.",
    },
    "calor_extremo": {
        "titulo": "🔥 Por que esse alerta de calor extremo?",
        "texto": "A temperatura máxima está acima de 38°C, causando estresse térmico severo nas plantas. "
                 "Nessa faixa, processos vitais como fotossíntese e polinização são prejudicados, "
                 "podendo causar queda de flores e frutos.",
        "acao": "Evite aplicação de defensivos nas horas mais quentes. Reforce a irrigação no início da manhã.",
    },
    "calor_elevado": {
        "titulo": "🌡️ Por que esse alerta de temperatura elevada?",
        "texto": "A temperatura está entre 35°C e 38°C, zona de atenção para muitas culturas. "
                 "Algumas plantas como milho e feijão são especialmente sensíveis nessa faixa.",
        "acao": "Monitore sinais de murcha nas plantas. Mantenha o solo úmido.",
    },
    "umidade_baixa": {
        "titulo": "💨 Por que esse alerta de umidade baixa?",
        "texto": "A umidade do ar está abaixo de 40%, criando condições favoráveis para ácaros e tripes, "
                 "pragas que se proliferam em ambientes secos. Também aumenta a perda de água pelas plantas.",
        "acao": "Inspecione as folhas para sinais de ácaros (manchas amareladas). Considere irrigação por aspersão.",
    },
    "vento_forte": {
        "titulo": "💨 Por que esse alerta de vento forte?",
        "texto": "Ventos acima de 50 km/h podem causar acamamento (tombamento das plantas), "
                 "quebra de hastes e dispersão ineficiente de defensivos aplicados.",
        "acao": "Suspenda aplicações de defensivos. Verifique tutores e amarrações nas plantas.",
    },
    "eto_elevada": {
        "titulo": "💧 O que significa ETo elevada?",
        "texto": "ETo (Evapotranspiração de referência) elevada indica que as condições climáticas "
                 "estão causando alta perda de água do solo e das plantas. Mais calor + vento + baixa umidade = "
                 "mais água evaporada.",
        "acao": "Aumente a frequência de irrigação. Considere cobertura morta (mulching) para reduzir evaporação.",
    },
}

def mostrar_explicacoes(alertas_texto: list):
    """Mostra explicações dos alertas em linguagem simples."""
    tipos_detectados = []
    for alerta in alertas_texto:
        for tipo, info in EXPLICACOES_ALERTA.items():
            tipo_label = tipo.replace("_", " ")
            if tipo_label in alerta.lower() or tipo.split("_")[0] in alerta.lower():
                if tipo not in tipos_detectados:
                    tipos_detectados.append(tipo)

    if tipos_detectados:
        st.markdown("### 📖 Entenda os alertas")
        for tipo in tipos_detectados:
            info = EXPLICACOES_ALERTA[tipo]
            with st.expander(info["titulo"], expanded=True):
                st.write(info["texto"])
                st.success(f"✅ **O que fazer:** {info['acao']}")


# ============================================================
# TELA 2 — RECOMENDAÇÃO
# ============================================================
def tela_recomendacao():
    st.title("🌾 Recomendação Agronômica")
    st.caption("Selecione um ponto monitorado para receber análise completa")

    if not st.session_state.token:
        st.warning("Faça login para acessar as recomendações personalizadas.")
        return

    pontos = buscar_pontos()
    if not pontos:
        st.warning("Nenhum ponto disponível.")
        return

    col1, col2 = st.columns(2)
    with col1:
        opcoes     = {p["nome"]: p["id"] for p in pontos}
        ponto_nome = st.selectbox("Ponto monitorado", list(opcoes.keys()))
        ponto_id   = opcoes[ponto_nome]
    with col2:
        culturas       = buscar_culturas()
        cultura_opcoes = {c["label"]: c["nome"] for c in culturas}
        cultura_label  = st.selectbox("Cultura", list(cultura_opcoes.keys()))
        cultura_nome   = cultura_opcoes[cultura_label]

    if st.button("🔍 Gerar Recomendação", type="primary", use_container_width=True):
        with st.spinner("Analisando dados de solo, clima e defensivos..."):
            try:
                headers = {"Authorization": f"Bearer {st.session_state.token}"}
                r = requests.post(f"{API_URL}/recomendar",
                    json={"ponto_id": ponto_id, "cultura": cultura_nome},
                    headers=headers, timeout=30)

                if r.status_code == 200:
                    rec     = r.json()
                    sev_cor = {"critico": "🔴", "atencao": "🟡", "normal": "🟢"}
                    sev     = rec.get("severidade", "normal")

                    # Situação com explicação
                    st.markdown(f"## {sev_cor.get(sev,'🟢')} Situação: {sev.upper()}")

                    if sev == "critico":
                        st.error("⚠️ **Atenção necessária!** Um ou mais fatores climáticos estão em nível crítico para esta cultura. Veja abaixo o que está acontecendo e o que fazer.")
                    elif sev == "atencao":
                        st.warning("👀 **Fique de olho!** As condições estão fora do ideal mas ainda não são críticas. Monitore nos próximos dias.")
                    else:
                        st.success("✅ **Tudo certo!** As condições climáticas estão favoráveis para esta cultura.")

                    st.divider()

                    # Solo e Clima
                    col_solo, col_clima = st.columns(2)
                    with col_solo:
                        st.markdown("### 🌱 Solo")
                        st.metric("Classe WRB", rec.get("solo") or "N/D")
                        st.metric("Ordem SiBCS", rec.get("ordem_solo") or "N/D")
                        if rec.get("descricao_solo"):
                            st.info(rec["descricao_solo"])
                        st.metric("Município", f"{rec.get('municipio')}/{rec.get('estado')}")

                    with col_clima:
                        st.markdown("### 🌦️ Clima")
                        clima = rec.get("clima", {})
                        c1, c2 = st.columns(2)
                        c1.metric("Temp. máx.", f"{clima.get('temp_max') or 'N/D'}°C")
                        c2.metric("Temp. mín.", f"{clima.get('temp_min') or 'N/D'}°C")
                        c1.metric("Precipitação", f"{clima.get('precipitacao_mm') or 'N/D'}mm")
                        c2.metric("Umidade", f"{clima.get('umidade_pct') or 'N/D'}%")
                        c1.metric("Vento", f"{clima.get('vento_kmh') or 'N/D'} km/h")
                        c2.metric("ETo", f"{clima.get('eto_mm') or 'N/D'}mm/dia")

                    # Alertas
                    if rec.get("alertas"):
                        st.divider()
                        st.markdown("### ⚠️ Alertas detectados")
                        for alerta in rec["alertas"]:
                            st.error(alerta)
                        # Explicações em linguagem simples
                        mostrar_explicacoes(rec["alertas"])

                    if rec.get("observacoes"):
                        st.divider()
                        st.markdown("### 💡 Observações")
                        for obs in rec["observacoes"]:
                            st.info(obs)

                    # Defensivos por categoria
                    st.divider()
                    total = rec.get("total_defensivos", 0)
                    st.markdown(f"### 🧪 Defensivos registrados — {total} produtos")
                    st.caption("Top 3 por categoria, ordenados do menos tóxico para o mais tóxico. Clique em 'Ver mais' para buscar outros produtos.")

                    categorias = rec.get("categorias_defensivos", [])
                    if categorias:
                        for cat in categorias:
                            with st.expander(f"**{cat['categoria']}** — {cat['total']} produtos", expanded=True):
                                cols = st.columns(3)
                                for i, d in enumerate(cat["top3"]):
                                    with cols[i % 3]:
                                        with st.container(border=True):
                                            st.markdown(f"**{d['nome_comercial']}**")
                                            if d.get("ingrediente_ativo"):
                                                st.caption(f"🧬 {d['ingrediente_ativo'][:80]}")
                                            if d.get("classe_toxicologica"):
                                                st.caption(f"☣️ {d['classe_toxicologica']}")
                                            if d.get("classificacao_ambiental"):
                                                st.caption(f"🌿 {d['classificacao_ambiental'][:60]}")
                                            if d.get("pragas"):
                                                st.caption(f"🐛 {', '.join(d['pragas'][:3])}")
                                            if d.get("url_agrofit"):
                                                st.markdown(f"[📋 Ver bula]({d['url_agrofit']})")

                                if cat.get("demais"):
                                    with st.expander(f"🔍 Ver mais {len(cat['demais'])} produtos de {cat['categoria']}"):
                                        busca = st.text_input(
                                            f"Buscar em {cat['categoria']}",
                                            placeholder="Digite nome comercial ou ingrediente...",
                                            key=f"busca_{cat['categoria']}"
                                        )
                                        demais_filtrados = cat["demais"]
                                        if busca:
                                            busca_lower = busca.lower()
                                            demais_filtrados = [
                                                d for d in cat["demais"]
                                                if busca_lower in (d["nome_comercial"] or "").lower()
                                                or busca_lower in (d["ingrediente_ativo"] or "").lower()
                                            ]
                                        for d in demais_filtrados:
                                            with st.container(border=True):
                                                col_a, col_b = st.columns([2, 1])
                                                with col_a:
                                                    st.markdown(f"**{d['nome_comercial']}**")
                                                    if d.get("ingrediente_ativo"):
                                                        st.caption(f"🧬 {d['ingrediente_ativo'][:100]}")
                                                    if d.get("pragas"):
                                                        st.caption(f"🐛 {', '.join(d['pragas'][:3])}")
                                                with col_b:
                                                    if d.get("classe_toxicologica"):
                                                        st.caption(f"☣️ {d['classe_toxicologica']}")
                                                    if d.get("url_agrofit"):
                                                        st.markdown(f"[📋 Bula]({d['url_agrofit']})")
                    else:
                        st.info("Nenhum defensivo encontrado para essa cultura")

                elif r.status_code == 404:
                    st.warning("Ponto sem dados coletados ainda. Aguarde o próximo ciclo do ETL.")
                else:
                    st.error(f"Erro: {r.json().get('detail','Erro desconhecido')}")

            except Exception as e:
                st.error(f"Erro ao conectar na API: {e}")


# ============================================================
# TELA 3 — PAINEL ANALÍTICO
# ============================================================
def tela_painel():
    st.title("📊 Painel Analítico")
    st.caption("Filtre por estado, município, cultura e período para visualizar os dados")

    try:
        conn = get_connection()

        with st.container(border=True):
            st.markdown("### 🔍 Filtros")
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                estados_df  = pd.read_sql(
                    "SELECT DISTINCT estado FROM pontos_monitorados WHERE ativo=TRUE ORDER BY estado", conn)
                estados     = ["Todos"] + estados_df["estado"].tolist()
                estado_sel  = st.selectbox("Estado", estados)

            with col2:
                query_mun = (
                    "SELECT DISTINCT municipio FROM pontos_monitorados WHERE estado=%s AND ativo=TRUE ORDER BY municipio"
                    if estado_sel != "Todos"
                    else "SELECT DISTINCT municipio FROM pontos_monitorados WHERE ativo=TRUE ORDER BY municipio"
                )
                params_mun    = (estado_sel,) if estado_sel != "Todos" else None
                mun_df        = pd.read_sql(query_mun, conn, params=params_mun)
                municipios    = ["Todos"] + mun_df["municipio"].tolist()
                municipio_sel = st.selectbox("Município", municipios)

            with col3:
                cult_df       = pd.read_sql(
                    "SELECT DISTINCT cultura FROM pontos_monitorados WHERE ativo=TRUE ORDER BY cultura", conn)
                culturas_list = ["Todas"] + cult_df["cultura"].tolist()
                cultura_sel   = st.selectbox("Cultura", culturas_list)

            with col4:
                periodos = {
                    "Último dia":      "1 day",
                    "Última semana":   "7 days",
                    "Último mês":      "30 days",
                    "Últimos 3 meses": "90 days",
                    "Todo o período":  None,
                }
                periodo_label = st.selectbox("Período", list(periodos.keys()), index=4)
                periodo_sql   = periodos[periodo_label]

        where  = ["1=1"]
        params = []

        if estado_sel != "Todos":
            where.append("p.estado = %s")
            params.append(estado_sel)
        if municipio_sel != "Todos":
            where.append("p.municipio = %s")
            params.append(municipio_sel)
        if cultura_sel != "Todas":
            where.append("p.cultura = %s")
            params.append(cultura_sel)
        if periodo_sql:
            where.append(f"m.coletado_em >= NOW() - INTERVAL '{periodo_sql}'")

        where_clause = " AND ".join(where)

        df_mon = pd.read_sql(f"""
            SELECT m.ponto_id, p.municipio, p.estado, p.cultura,
                   m.coletado_em, m.temp_max, m.temp_min,
                   m.precipitacao_mm, m.umidade_pct, m.eto_mm, m.vento_kmh
            FROM monitoramento m
            JOIN pontos_monitorados p ON p.id = m.ponto_id
            WHERE {where_clause}
            ORDER BY m.coletado_em DESC
        """, conn, params=params if params else None)

        sub_where = "1=1"
        if estado_sel != "Todos":
            sub_where += f" AND estado = '{estado_sel}'"
        if municipio_sel != "Todos":
            sub_where += f" AND municipio = '{municipio_sel}'"
        if cultura_sel != "Todas":
            sub_where += f" AND cultura = '{cultura_sel}'"

        alerta_where = f"ponto_id IN (SELECT id FROM pontos_monitorados WHERE {sub_where})"
        if periodo_sql:
            alerta_where += f" AND gerado_em >= NOW() - INTERVAL '{periodo_sql}'"

        df_alertas = pd.read_sql(f"""
            SELECT tipo, severidade, cultura, ponto_id, gerado_em
            FROM alertas WHERE {alerta_where}
            ORDER BY gerado_em DESC LIMIT 200
        """, conn)

        st.divider()
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Registros encontrados", len(df_mon))
        col2.metric("Temp. máx. média",
            f"{df_mon['temp_max'].mean():.1f}°C"
            if not df_mon.empty and not df_mon['temp_max'].isna().all() else "N/D")
        col3.metric("Chuva média",
            f"{df_mon['precipitacao_mm'].mean():.1f}mm"
            if not df_mon.empty and not df_mon['precipitacao_mm'].isna().all() else "N/D")
        col4.metric("Total alertas", len(df_alertas))

        if df_mon.empty:
            st.info("Nenhum dado encontrado para os filtros selecionados.")
            return

        st.divider()
        col_g1, col_g2 = st.columns(2)

        with col_g1:
            st.markdown("### 🌡️ Temperatura ao longo do tempo")
            if not df_mon['temp_max'].isna().all():
                fig = px.line(df_mon.sort_values("coletado_em"),
                    x="coletado_em", y=["temp_max", "temp_min"],
                    color_discrete_map={"temp_max": "#e63946", "temp_min": "#457b9d"},
                    labels={"coletado_em": "Data", "value": "°C", "variable": ""},
                    title="Temperatura máx. e mín.")
                fig.update_layout(legend_title_text="")
                st.plotly_chart(fig, use_container_width=True)

        with col_g2:
            st.markdown("### 🌧️ Precipitação ao longo do tempo")
            if not df_mon['precipitacao_mm'].isna().all():
                fig2 = px.bar(df_mon.sort_values("coletado_em"),
                    x="coletado_em", y="precipitacao_mm", color="ponto_id",
                    labels={"coletado_em": "Data", "precipitacao_mm": "mm", "ponto_id": "Ponto"},
                    title="Precipitação por coleta")
                st.plotly_chart(fig2, use_container_width=True)

        col_g3, col_g4 = st.columns(2)

        with col_g3:
            st.markdown("### 💧 Umidade vs Evapotranspiração")
            if not df_mon['umidade_pct'].isna().all():
                fig3 = px.scatter(df_mon, x="umidade_pct", y="eto_mm", color="cultura",
                    hover_data=["municipio", "estado", "coletado_em"],
                    labels={"umidade_pct": "Umidade (%)", "eto_mm": "ETo (mm/dia)"},
                    title="Umidade vs Evapotranspiração")
                st.plotly_chart(fig3, use_container_width=True)

        with col_g4:
            st.markdown("### ⚠️ Alertas por tipo")
            if not df_alertas.empty:
                fig4 = px.pie(df_alertas, names="tipo",
                    title="Distribuição de alertas", hole=0.3)
                st.plotly_chart(fig4, use_container_width=True)

        st.divider()
        st.markdown("### 📋 Dados detalhados")
        aba1, aba2 = st.tabs(["Monitoramento", "Alertas"])

        with aba1:
            st.dataframe(df_mon.rename(columns={
                "ponto_id": "Ponto", "municipio": "Município", "estado": "UF",
                "cultura": "Cultura", "coletado_em": "Coletado em",
                "temp_max": "Temp. máx (°C)", "temp_min": "Temp. mín (°C)",
                "precipitacao_mm": "Chuva (mm)", "umidade_pct": "Umidade (%)",
                "eto_mm": "ETo (mm)", "vento_kmh": "Vento (km/h)",
            }), use_container_width=True, hide_index=True)

        with aba2:
            if not df_alertas.empty:
                st.dataframe(df_alertas.rename(columns={
                    "tipo": "Tipo", "severidade": "Severidade",
                    "cultura": "Cultura", "ponto_id": "Ponto", "gerado_em": "Gerado em",
                }), use_container_width=True, hide_index=True)
            else:
                st.info("Nenhum alerta no período selecionado")

    except Exception as e:
        st.error(f"Erro ao buscar dados: {e}")


# ============================================================
# TELA 4 — MEUS ALERTAS
# ============================================================
def tela_alertas_usuario():
    st.title("🔔 Meus Alertas")

    if not st.session_state.token:
        st.warning("Faça login para ver seus alertas.")
        return

    try:
        headers = {"Authorization": f"Bearer {st.session_state.token}"}
        r       = requests.get(f"{API_URL}/alertas/me", headers=headers, timeout=10)
        alertas = r.json().get("alertas", [])

        if not alertas:
            st.info("Nenhum alerta para os seus pontos ainda.")
            return

        criticos = [a for a in alertas if a["severidade"] == "critico"]
        atencao  = [a for a in alertas if a["severidade"] == "atencao"]

        col1, col2 = st.columns(2)
        col1.metric("🔴 Críticos", len(criticos))
        col2.metric("🟡 Atenção",  len(atencao))
        st.divider()

        for a in alertas:
            icone = "🔴" if a["severidade"] == "critico" else "🟡"
            with st.expander(f"{icone} {a['tipo'].replace('_',' ').title()} — {a['ponto_id']}"):
                st.write(a["mensagem"])
                st.caption(f"Gerado em: {a['gerado_em']}")
                st.caption(f"Notificado: {'✅' if a['notificado'] else '⏳'}")

    except Exception as e:
        st.error(f"Erro ao buscar alertas: {e}")


# ============================================================
# TELA 5 — MEUS PONTOS
# ============================================================
def tela_pontos_usuario():
    st.title("📍 Meus Pontos Monitorados")

    if not st.session_state.token:
        st.warning("Faça login para gerenciar seus pontos.")
        return

    st.info("Em breve: cadastro de novos pontos e gestão de notificações.")

    pontos = buscar_pontos()
    if pontos:
        st.markdown("### Pontos disponíveis")
        for p in pontos:
            with st.container(border=True):
                col1, col2, col3 = st.columns(3)
                col1.markdown(f"**{p['nome']}**")
                col2.markdown(f"📍 {p['municipio']}/{p['estado']}")
                col3.markdown(f"🌱 {p['cultura']}")


# ============================================================
# ROTEADOR
# ============================================================
pagina = st.session_state.pagina

if pagina == "mapa":
    tela_mapa()
elif pagina == "recomendacao":
    tela_recomendacao()
elif pagina == "painel":
    tela_painel()
elif pagina == "alertas":
    tela_alertas_usuario()
elif pagina == "pontos_usuario":
    tela_pontos_usuario()