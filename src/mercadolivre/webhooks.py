"""
Handler de webhooks (notificações) do Mercado Livre.

O ML envia notificações quando:
- Nova pergunta é feita em um anúncio (topic: "questions")
- Pedido atualizado, etc.

Nós ouvimos apenas "questions" e disparamos o pipeline de resolução.
"""

import logging
from fastapi import APIRouter, Request, BackgroundTasks

from src.database.connection import AsyncSessionLocal
from src.database.models import Question, QuestionStatus, Product
from src.mercadolivre import api
from src.resolver.pipeline import resolve_question

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/notifications")
async def receive_notification(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Endpoint que o Mercado Livre chama quando há uma nova notificação.

    Body esperado:
    {
        "resource": "/questions/12345",
        "user_id": 123,
        "topic": "questions",
        "application_id": 456,
        "attempts": 1,
        "sent": "2026-04-24T12:00:00.000-04:00",
        "received": "2026-04-24T12:00:00.000-04:00"
    }
    """
    body = await request.json()
    topic = body.get("topic", "")

    if topic != "questions":
        return {"status": "ignored", "topic": topic}

    resource = body.get("resource", "")
    question_id = int(resource.split("/")[-1])

    logger.info(f"Nova pergunta recebida: {question_id}")

    # Processar em background para responder rápido ao webhook (< 500ms)
    # IMPORTANTE: cria sessão própria, pois a sessão do request é fechada ao retornar
    background_tasks.add_task(_process_question, question_id)

    return {"status": "received", "question_id": question_id}


async def _process_question(question_id: int):
    """Processa uma pergunta: busca dados do ML, salva no banco, e resolve."""
    async with AsyncSessionLocal() as db:
        try:
            # 1. Buscar pergunta na API do ML
            q_data = await api.get_question(question_id)

            item_id = q_data.get("item_id", "")
            text = q_data.get("text", "")
            buyer_id = q_data.get("from", {}).get("id", 0)

            # 2. Buscar/criar produto no banco
            from sqlalchemy import select
            result = await db.execute(
                select(Product).where(Product.ml_item_id == item_id)
            )
            product = result.scalar_one_or_none()

            if not product:
                # Buscar dados do anúncio no ML e salvar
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

            # 3. Salvar a pergunta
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

            # 4. Resolver via pipeline de 3 camadas
            await resolve_question(question, product, db)

            await db.commit()
            logger.info(f"Pergunta {question_id} processada com sucesso")

        except Exception as e:
            logger.error(f"Erro ao processar pergunta {question_id}: {e}", exc_info=True)
            await db.rollback()
