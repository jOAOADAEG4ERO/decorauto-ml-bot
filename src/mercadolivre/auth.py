"""
Autenticação OAuth2 com a API do Mercado Livre.

Fluxo:
1. Redirecionar usuário para ML para autorizar o app
2. ML retorna um code via callback
3. Trocar code por access_token + refresh_token
4. Renovar automaticamente quando expirar
5. Persistir tokens no banco para sobreviver a restarts
"""

import time
import logging
import httpx
from dataclasses import dataclass

from src.config import get_settings

logger = logging.getLogger(__name__)

ML_AUTH_URL = "https://auth.mercadolivre.com.br/authorization"
ML_TOKEN_URL = "https://api.mercadolibre.com/oauth/token"


@dataclass
class TokenStore:
    """Cache de tokens em memória (sincronizado com o banco)."""
    access_token: str = ""
    refresh_token: str = ""
    expires_at: float = 0.0


_token_store = TokenStore()


def get_auth_url() -> str:
    """Retorna URL para o usuário autorizar o app no ML."""
    settings = get_settings()
    return (
        f"{ML_AUTH_URL}"
        f"?response_type=code"
        f"&client_id={settings.ml_app_id}"
        f"&redirect_uri={settings.ml_redirect_uri}"
    )


async def _persist_tokens():
    """Salva tokens no banco para sobreviver a restarts do container."""
    try:
        from src.database.token_store import save_tokens
        await save_tokens(
            _token_store.access_token,
            _token_store.refresh_token,
            _token_store.expires_at,
        )
    except Exception as e:
        logger.warning(f"Não foi possível persistir tokens: {e}")


async def load_saved_tokens():
    """Carrega tokens do banco (chamado no startup do app)."""
    try:
        from src.database.token_store import load_tokens
        saved = await load_tokens()
        if saved:
            _token_store.access_token = saved["access_token"]
            _token_store.refresh_token = saved["refresh_token"]
            _token_store.expires_at = saved["expires_at"]
            logger.info("Tokens OAuth restaurados do banco")
            return True
    except Exception as e:
        logger.warning(f"Não foi possível carregar tokens salvos: {e}")
    return False


async def exchange_code(code: str) -> dict:
    """Troca o authorization code por tokens."""
    settings = get_settings()
    async with httpx.AsyncClient() as client:
        resp = await client.post(ML_TOKEN_URL, json={
            "grant_type": "authorization_code",
            "client_id": settings.ml_app_id,
            "client_secret": settings.ml_client_secret,
            "code": code,
            "redirect_uri": settings.ml_redirect_uri,
        })
        resp.raise_for_status()
        data = resp.json()

    _token_store.access_token = data["access_token"]
    _token_store.refresh_token = data["refresh_token"]
    _token_store.expires_at = time.time() + data.get("expires_in", 21600)

    await _persist_tokens()
    return data


async def refresh_access_token() -> str:
    """Renova o access_token usando o refresh_token."""
    settings = get_settings()
    async with httpx.AsyncClient() as client:
        resp = await client.post(ML_TOKEN_URL, json={
            "grant_type": "refresh_token",
            "client_id": settings.ml_app_id,
            "client_secret": settings.ml_client_secret,
            "refresh_token": _token_store.refresh_token,
        })
        resp.raise_for_status()
        data = resp.json()

    _token_store.access_token = data["access_token"]
    _token_store.refresh_token = data["refresh_token"]
    _token_store.expires_at = time.time() + data.get("expires_in", 21600)

    await _persist_tokens()
    logger.info("Token OAuth renovado com sucesso")
    return _token_store.access_token


async def get_access_token() -> str:
    """Retorna token válido, renovando se necessário."""
    if not _token_store.access_token:
        await load_saved_tokens()

    if time.time() >= _token_store.expires_at - 300:  # 5 min de margem
        if _token_store.refresh_token:
            return await refresh_access_token()
        raise RuntimeError(
            "Token expirado e sem refresh_token. "
            "Acesse /auth/login para reautenticar."
        )
    return _token_store.access_token
