# api/auth.py
# Autenticação — cadastro, login e verificação de tokens JWT.
# Usa bcrypt para hash de senhas e JWT para sessões.

import os
import logging
from datetime import datetime, timedelta, timezone

import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr, field_validator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------
# Configurações JWT
# ------------------------------------------------------------
JWT_SECRET    = os.getenv("JWT_SECRET", "dev-secret-troque-em-producao")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_H  = 24   # token válido por 24 horas

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ------------------------------------------------------------
# Conexão com o banco
# ------------------------------------------------------------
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
# Schemas Pydantic — validação de entrada com segurança
# ------------------------------------------------------------
class CadastroRequest(BaseModel):
    nome:      str
    email:     EmailStr
    senha:     str
    whatsapp:  str | None = None

    @field_validator("nome")
    @classmethod
    def nome_valido(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Nome deve ter pelo menos 2 caracteres")
        if len(v) > 100:
            raise ValueError("Nome deve ter no máximo 100 caracteres")
        return v

    @field_validator("senha")
    @classmethod
    def senha_valida(cls, v):
        if len(v) < 8:
            raise ValueError("Senha deve ter pelo menos 8 caracteres")
        if len(v) > 72:
            raise ValueError("Senha deve ter no máximo 72 caracteres")
        return v

    @field_validator("whatsapp")
    @classmethod
    def whatsapp_valido(cls, v):
        if v is None:
            return v
        digitos = "".join(filter(str.isdigit, v))
        if not (10 <= len(digitos) <= 13):
            raise ValueError("WhatsApp inválido — use apenas números com DDD e DDI")
        return digitos


class LoginRequest(BaseModel):
    email: EmailStr
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    usuario_id:   int
    nome:         str
    perfil:       str


class UsuarioResponse(BaseModel):
    id:          int
    nome:        str
    email:       str
    perfil:      str
    whatsapp:    str | None
    telegram_id: str | None
    criado_em:   datetime


# ------------------------------------------------------------
# Funções de senha
# ------------------------------------------------------------
def hash_senha(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    return bcrypt.checkpw(senha.encode(), hash_armazenado.encode())


# ------------------------------------------------------------
# Funções JWT
# ------------------------------------------------------------
def criar_token(usuario_id: int, email: str, perfil: str) -> str:
    payload = {
        "sub":    str(usuario_id),
        "email":  email,
        "perfil": perfil,
        "exp":    datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_H),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verificar_token(token: str = Depends(oauth2_scheme)) -> dict:
    """
    Dependência do FastAPI — verifica o JWT em cada rota protegida.
    Retorna o payload decodificado ou lança 401.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido ou expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        usuario_id = payload.get("sub")
        if usuario_id is None:
            raise credentials_exception
        return payload
    except JWTError:
        raise credentials_exception


# ------------------------------------------------------------
# Operações de banco
# ------------------------------------------------------------
def criar_usuario(dados: CadastroRequest) -> dict:
    """
    Cadastra um novo usuário.
    Lança 409 se o e-mail já existir.
    """
    conn = None
    try:
        conn = get_connection()
        cur  = conn.cursor(cursor_factory=RealDictCursor)

        # Verifica duplicata
        cur.execute(
            "SELECT id FROM usuarios WHERE email = %s",
            (dados.email,)
        )
        if cur.fetchone():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="E-mail já cadastrado"
            )

        senha_hash = hash_senha(dados.senha)

        cur.execute("""
            INSERT INTO usuarios (nome, email, senha_hash, whatsapp)
            VALUES (%s, %s, %s, %s)
            RETURNING id, nome, email, perfil, whatsapp, telegram_id, criado_em
        """, (dados.nome, dados.email, senha_hash, dados.whatsapp))

        usuario = dict(cur.fetchone())
        conn.commit()
        cur.close()
        logger.info(f"Usuário cadastrado: {dados.email}")
        return usuario

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao cadastrar usuário: {e}")
        if conn:
            conn.rollback()
        raise HTTPException(status_code=500, detail="Erro interno ao cadastrar")
    finally:
        if conn:
            conn.close()


def autenticar_usuario(dados: LoginRequest) -> dict:
    """
    Verifica e-mail e senha.
    Lança 401 se inválido.
    """
    conn = None
    try:
        conn = get_connection()
        cur  = conn.cursor(cursor_factory=RealDictCursor)

        cur.execute("""
            SELECT id, nome, email, senha_hash, perfil, ativo
            FROM usuarios
            WHERE email = %s
        """, (dados.email,))

        usuario = cur.fetchone()

        if not usuario or not verificar_senha(dados.senha, usuario["senha_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="E-mail ou senha incorretos"
            )

        if not usuario["ativo"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Conta desativada"
            )

        # Atualiza último login
        cur.execute(
            "UPDATE usuarios SET ultimo_login = NOW() WHERE id = %s",
            (usuario["id"],)
        )
        conn.commit()
        cur.close()

        logger.info(f"Login: {dados.email}")
        return dict(usuario)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao autenticar: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao autenticar")
    finally:
        if conn:
            conn.close()