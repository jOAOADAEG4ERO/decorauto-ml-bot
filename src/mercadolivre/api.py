"""
Cliente da API do Mercado Livre.

Operações:
- Buscar detalhes de um anúncio (item)
- Buscar pergunta por ID
- Listar perguntas não respondidas
- Enviar resposta a uma pergunta
"""

import httpx
import logging
from typing import Optional

from src.mercadolivre.auth import get_access_token
from src.config import get_settings

logger = logging.getLogger(__name__)

ML_API_BASE = "https://api.mercadolibre.com"


async def _headers() -> dict:
    token = await get_access_token()
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


async def get_item(item_id: str) -> dict:
    """Busca detalhes de um anúncio (título, descrição, atributos)."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{ML_API_BASE}/items/{item_id}",
            headers=await _headers(),
            params={"include_attributes": "all"}
        )
        resp.raise_for_status()
        return resp.json()


async def get_item_description(item_id: str) -> str:
    """Busca a descrição completa do anúncio."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{ML_API_BASE}/items/{item_id}/description",
            headers=await _headers()
        )
        if resp.status_code == 404:
            return ""
        resp.raise_for_status()
        return resp.json().get("plain_text", "")


async def get_question(question_id: int) -> dict:
    """Busca uma pergunta específica por ID."""
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{ML_API_BASE}/questions/{question_id}",
            headers=await _headers()
        )
        resp.raise_for_status()
        return resp.json()


async def list_unanswered_questions(seller_id: Optional[str] = None) -> list[dict]:
    """Lista todas as perguntas não respondidas do vendedor."""
    sid = seller_id or get_settings().ml_seller_id
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{ML_API_BASE}/questions/search",
            headers=await _headers(),
            params={"seller_id": sid, "status": "UNANSWERED", "sort_types": "DATE_CREATED", "api_version": "4"}
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("questions", [])


async def answer_question(question_id: int, answer_text: str) -> dict:
    """Envia uma resposta a uma pergunta do ML."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{ML_API_BASE}/answers",
            headers=await _headers(),
            json={"question_id": question_id, "text": answer_text}
        )
        resp.raise_for_status()
        logger.info(f"Resposta enviada para pergunta {question_id}")
        return resp.json()
