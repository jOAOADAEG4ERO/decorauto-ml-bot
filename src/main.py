"""
Decorauto ML Bot — Entry Point.

API FastAPI que:
1. Recebe webhooks do Mercado Livre (perguntas novas)
2. Resolve perguntas via pipeline de 3 camadas
3. Expõe painel para operador aprovar/editar respostas
"""

import asyncio
import time
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import get_settings
from src.database.connection import init_db
from src.database.token_store import OAuthToken  # noqa: F401 — registra model antes do create_all
from src.mercadolivre.webhooks import router as webhooks_router
from src.mercadolivre.auth import get_auth_url, exchange_code, load_saved_tokens, _token_store
from src.panel.routes import router as panel_router
from src.panel.serve_frontend import router as frontend_router
from src.mercadolivre.polling import start_polling

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=getattr(logging, get_settings().log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando Decorauto ML Bot...")
    await init_db()
    logger.info("Banco de dados inicializado")

    # Restaurar tokens OAuth salvos (sobrevive a restarts)
    if await load_saved_tokens():
        logger.info("Tokens OAuth restaurados — bot pronto para operar")
    else:
        logger.warning("Sem tokens OAuth — acesse /auth/login para autenticar")

    # Iniciar polling como backup aos webhooks
    polling_task = asyncio.create_task(start_polling())
    logger.info("Polling de backup iniciado")

    yield

    # Cancelar polling ao encerrar
    polling_task.cancel()
    logger.info("Encerrando Decorauto ML Bot")


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Decorauto ML Bot",
    description="Automação inteligente de respostas a perguntas do Mercado Livre",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas
app.include_router(webhooks_router)
app.include_router(panel_router)
app.include_router(frontend_router)


# ---------------------------------------------------------------------------
# Auth routes (setup inicial)
# ---------------------------------------------------------------------------

@app.get("/auth/login")
async def auth_login():
    """Redireciona para autorizar o app no Mercado Livre."""
    return {"auth_url": get_auth_url()}


@app.get("/auth/callback")
async def auth_callback(code: str):
    """Callback do OAuth2 — recebe o code e troca por tokens."""
    tokens = await exchange_code(code)
    return {"status": "authenticated", "expires_in": tokens.get("expires_in")}


# ---------------------------------------------------------------------------
# Health check + Diagnóstico
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "decorauto-ml-bot", "version": "2.0.0"}


@app.get("/diagnostico")
async def diagnostico():
    """Endpoint de diagnóstico — verifica OAuth, banco, e configuração."""
    settings = get_settings()
    now = time.time()

    has_token = bool(_token_store.access_token)
    token_expired = now >= _token_store.expires_at if has_token else None
    token_expires_in = int(_token_store.expires_at - now) if has_token else None

    # Verificar tokens no banco
    db_tokens = False
    try:
        from src.database.token_store import load_tokens
        saved = await load_tokens()
        db_tokens = saved is not None
    except Exception as e:
        db_tokens = f"erro: {str(e)[:100]}"

    return {
        "oauth": {
            "token_em_memoria": has_token,
            "token_expirado": token_expired,
            "expira_em_segundos": token_expires_in,
            "token_no_banco": db_tokens,
        },
        "config": {
            "ml_app_id": settings.ml_app_id,
            "ml_seller_id": settings.ml_seller_id,
            "redirect_uri": settings.ml_redirect_uri,
            "whatsapp_enabled": settings.whatsapp_enabled,
        },
        "dica": (
            "Se token_em_memoria=false, acesse /auth/login e siga o fluxo OAuth. "
            "Se token_expirado=true, o sistema tenta renovar automaticamente."
        ),
    }
