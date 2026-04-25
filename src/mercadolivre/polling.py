"""
Polling de perguntas — backup aos webhooks.

O Mercado Livre recomenda webhooks, mas eles podem falhar (timeout, rede, etc.).
Este módulo roda a cada 60 segundos buscando perguntas não respondidas que
não foram capturadas pelo webhook.

Garante que NENHUMA pergunta fique sem resposta.
"""

import asyncio
import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.connection import AsyncSessionLocal
from src.database.models import Question, QuestionStatus, Product
from src.mercadolivre import api
from src.resolver.pipeline import resolve_question
from src.config import get_settings

logger = logging.getLogger(__name__)

# Intervalo entre polls (segundos)
POLL_INTERVAL = 60


async def poll_unanswered_questions():
    """
    Busca perguntas não respondidas na API do ML e processa
    as que ainda não estão no nosso banco.
    """
    try:
        questions = await api.list_unanswered_questions()
        new_count = 0

        for q_data in questions:
            question_id = q_data.get("id")
            item_id = q_data.get("item_id", "")
            text = q_data.get("text", "")
            buyer_id = q_data.get("from", {}).get("id", 0)

            async with AsyncSessionLocal() as db:
                # Verificar se já temos essa pergunta
                result = await db.execute(
                    select(Question).where(Question.ml_question_id == question_id)
                )
                existing = result.scalar_one_or_none()

                if existing:
                    continue  # Já processada

                # Nova pergunta encontrada via polling!
                logger.info(f"[Polling] Nova pergunta detectada: {question_id}")

                # Buscar/criar produto
                result = await db.execute(
                    select(Product).where(Product.ml_item_id == item_id)
                )
                product = result.scalar_one_or_none()

                if not product:
                    item_data = await api.get_item(item_id)
                    description = await api.get_item_description(item_id)
                    product = Product(
                        ml_item_id=item_id,
                        title=item_data.get("title", ""),
                        description=description,
                        category_id=item_data.get("category_id", ""),
                        price=item_data.get("price", 0),
                        attributes_json=str(item_data.get("attributes", [])),
                    )
                    db.add(product)
                    await db.flush()

                # Criar pergunta
                question = Question(
                    ml_question_id=question_id,
                    ml_item_id=item_id,
                    product_id=product.id,
                    buyer_id=buyer_id,
                    text=text,
                    status=QuestionStatus.PENDING,
                )
                db.add(question)
                await db.flush()

                # Resolver via pipeline
                await resolve_question(question, product, db)
                await db.commit()
                new_count += 1

        if new_count > 0:
            logger.info(f"[Polling] {new_count} nova(s) pergunta(s) processada(s)")

    except Exception as e:
        logger.error(f"[Polling] Erro ao buscar perguntas: {e}", exc_info=True)


async def start_polling():
    """Loop infinito de polling — roda como background task do FastAPI."""
    logger.info(f"[Polling] Iniciado — verificando a cada {POLL_INTERVAL}s")

    while True:
        await poll_unanswered_questions()
        await asyncio.sleep(POLL_INTERVAL)
