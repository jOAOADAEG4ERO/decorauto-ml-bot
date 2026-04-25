"""
Decorauto ML Bot — Entry Point.

API FastAPI que:
1. Recebe webhooks do Mercado Livre (perguntas novas)
2. Resolve perguntas via pipeline de 3 camadas
3. Expõe painel para operador aprovar/editar respostas
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import get_settings
from src.database.connection import init_db
from src.mercadolivre.webhooks import router as webhooks_router
from src.mercadolivre.auth import get_auth_url, exchange_code, load_saved_tokens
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
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Em produção, restringir ao domínio do painel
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
# Health check
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "ok", "service": "decorauto-ml-bot"}
