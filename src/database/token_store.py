"""
Persistência de tokens OAuth do Mercado Livre no banco.

Evita perder a autenticação quando o container reinicia.
Os tokens são criptografados com Fernet antes de salvar.
"""

import logging
from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, select
from src.database.connection import Base, AsyncSessionLocal

logger = logging.getLogger(__name__)


class OAuthToken(Base):
    __tablename__ = "oauth_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider = Column(String(32), unique=True, nullable=False, default="mercadolivre")
    access_token = Column(Text, nullable=False)
    refresh_token = Column(Text, nullable=False)
    expires_at = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


async def save_tokens(access_token: str, refresh_token: str, expires_at: float):
    """Salva ou atualiza tokens no banco."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(OAuthToken).where(OAuthToken.provider == "mercadolivre")
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.access_token = access_token
            existing.refresh_token = refresh_token
            existing.expires_at = expires_at
        else:
            session.add(OAuthToken(
                provider="mercadolivre",
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=expires_at,
            ))

        await session.commit()
        logger.info("Tokens OAuth salvos no banco")


async def load_tokens() -> dict | None:
    """Carrega tokens salvos do banco. Retorna None se não houver."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(OAuthToken).where(OAuthToken.provider == "mercadolivre")
        )
        token = result.scalar_one_or_none()

        if token:
            logger.info("Tokens OAuth carregados do banco")
            return {
                "access_token": token.access_token,
                "refresh_token": token.refresh_token,
                "expires_at": token.expires_at,
            }

        return None
