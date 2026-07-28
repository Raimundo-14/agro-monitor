# api/main.py
# Ponto de entrada da FastAPI — define todas as rotas.

import os
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from dotenv import load_dotenv

load_dotenv()

from auth import (
    CadastroRequest, LoginRequest, TokenResponse, UsuarioResponse,
    criar_usuario, autenticar_usuario,
    criar_token, verificar_token,
    get_connection,
)
from recomendacao import RecomendacaoRequest, gerar_recomendacao

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------
# App
# ------------------------------------------------------------
app = FastAPI(
    title="AgroMonitor API",
    description="Motor de recomendação agronômica — SmartSolos + ClimAPI + AGROFIT",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — permite o Streamlit chamar a API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # em produção, trocar pelo domínio do Streamlit
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------
# Healthcheck
# ------------------------------------------------------------
@app.get("/health", tags=["Sistema"])
def health():
    """Verifica se a API e o banco estão funcionando."""
    try:
        conn = get_connection()
        conn.close()
        return {"status": "ok", "banco": "conectado"}
    except Exception:
        raise HTTPException(status_code=503, detail="Banco indisponível")


# ------------------------------------------------------------
# Autenticação
# ------------------------------------------------------------
@app.post("/auth/cadastro", response_model=UsuarioResponse, tags=["Autenticação"])
def cadastro(dados: CadastroRequest):
    """Cadastra um novo usuário no sistema."""
    return criar_usuario(dados)


@app.post("/auth/login", response_model=TokenResponse, tags=["Autenticação"])
def login(dados: LoginRequest):
    """Autentica o usuário e retorna um token JWT."""
    usuario = autenticar_usuario(dados)
    token   = criar_token(usuario["id"], usuario["email"], usuario["perfil"])
    return TokenResponse(
        access_token=token,
        usuario_id=  usuario["id"],
        nome=        usuario["nome"],
        perfil=      usuario["perfil"],
    )


@app.get("/auth/me", response_model=UsuarioResponse, tags=["Autenticação"])
def me(payload: dict = Depends(verificar_token)):
    """Retorna os dados do usuário autenticado."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT id, nome, email, perfil, whatsapp, telegram_id, criado_em
        FROM usuarios WHERE id = %s
    """, (int(payload["sub"]),))
    usuario = cur.fetchone()
    cur.close()
    conn.close()
    if not usuario:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return dict(usuario)


# ------------------------------------------------------------
# Pontos monitorados
# ------------------------------------------------------------
@app.get("/pontos", tags=["Pontos"])
def listar_pontos(payload: dict = Depends(verificar_token)):
    """Lista todos os pontos monitorados ativos."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT id, nome, municipio, estado, cultura, lat, lon, ativo, criado_em
        FROM pontos_monitorados
        WHERE ativo = TRUE
        ORDER BY estado, municipio
    """)
    pontos = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(pontos), "pontos": pontos}


@app.get("/pontos/publico", tags=["Pontos"])
def listar_pontos_publico():
    """Lista pontos sem autenticação — para o mapa público do dashboard."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT p.id, p.nome, p.municipio, p.estado, p.cultura, p.lat, p.lon,
               uc.temp_max, uc.precipitacao_mm, uc.umidade_pct, uc.classe_solo
        FROM pontos_monitorados p
        LEFT JOIN ultima_coleta uc ON uc.ponto_id = p.id
        WHERE p.ativo = TRUE
        ORDER BY p.estado, p.municipio
    """)
    pontos = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(pontos), "pontos": pontos}


# ------------------------------------------------------------
# Alertas
# ------------------------------------------------------------
@app.get("/alertas/me", tags=["Alertas"])
def meus_alertas(payload: dict = Depends(verificar_token)):
    """Retorna os alertas dos pontos que o usuário acompanha."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT a.id, a.ponto_id, a.cultura, a.tipo,
               a.severidade, a.mensagem, a.gerado_em, a.notificado
        FROM alertas a
        JOIN usuarios_pontos up ON up.ponto_id = a.ponto_id
        WHERE up.usuario_id = %s
        ORDER BY a.gerado_em DESC
        LIMIT 50
    """, (int(payload["sub"]),))
    alertas = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(alertas), "alertas": alertas}


@app.get("/alertas/publico", tags=["Alertas"])
def alertas_publico():
    """Alertas recentes sem autenticação — para o painel público."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute("""
        SELECT id, ponto_id, cultura, tipo, severidade, mensagem, gerado_em
        FROM alertas
        ORDER BY gerado_em DESC
        LIMIT 20
    """)
    alertas = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(alertas), "alertas": alertas}


# ------------------------------------------------------------
# Recomendação
# ------------------------------------------------------------
@app.post("/recomendar", tags=["Recomendação"])
def recomendar(
    req: RecomendacaoRequest,
    payload: dict = Depends(verificar_token)
):
    """
    Gera recomendação agronômica para um ponto e cultura.
    Combina solo + clima + defensivos registrados no AGROFIT.
    """
    return gerar_recomendacao(req)


# ------------------------------------------------------------
# Municípios e culturas — para popular os selects do dashboard
# ------------------------------------------------------------
@app.get("/municipios", tags=["Dados"])
def listar_municipios(estado: str | None = None):
    """Lista municípios, com filtro opcional por estado."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    if estado:
        cur.execute("""
            SELECT id, nome, estado, lat, lon, regiao
            FROM municipios WHERE estado = %s AND ativo = TRUE
            ORDER BY nome
        """, (estado.upper(),))
    else:
        cur.execute("""
            SELECT id, nome, estado, lat, lon, regiao
            FROM municipios WHERE ativo = TRUE
            ORDER BY estado, nome
        """)
    municipios = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(municipios), "municipios": municipios}


@app.get("/culturas", tags=["Dados"])
def listar_culturas(tipo: str | None = None):
    """Lista culturas disponíveis, com filtro opcional por tipo."""
    conn = get_connection()
    cur  = conn.cursor(cursor_factory=RealDictCursor)
    if tipo:
        cur.execute("""
            SELECT id, nome, label, tipo FROM culturas
            WHERE tipo = %s AND ativo = TRUE ORDER BY label
        """, (tipo,))
    else:
        cur.execute("""
            SELECT id, nome, label, tipo FROM culturas
            WHERE ativo = TRUE ORDER BY tipo, label
        """)
    culturas = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return {"total": len(culturas), "culturas": culturas}