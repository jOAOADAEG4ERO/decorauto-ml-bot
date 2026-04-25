"""
API do Painel do Operador.

Rotas para:
- Listar perguntas pendentes de aprovação
- Ver detalhes de uma pergunta + rascunho
- Aprovar resposta (envia ao ML e adiciona ao cache)
- Editar e aprovar resposta
- Rejeitar resposta
- Dashboard de métricas
"""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.connection import get_db
from src.database.models import (
    Question, Response, QuestionStatus, ResolutionLayer, ResponseCache
)
from src.mercadolivre import api as ml_api
from src.resolver.cache_layer import add_to_cache

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/panel", tags=["panel"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class QuestionListItem(BaseModel):
    id: int
    ml_question_id: int
    ml_item_id: str
    text: str
    status: str
    resolution_layer: Optional[str] = None
    confidence: Optional[float] = None
    draft_text: Optional[str] = None
    received_at: datetime

    model_config = {"from_attributes": True}


class ApproveRequest(BaseModel):
    final_text: Optional[str] = None  # Se None, usa o draft_text
    operator_name: str = "operador"


class DashboardMetrics(BaseModel):
    total_today: int
    pending: int
    sent: int
    cache_hits: int
    rules_hits: int
    ai_hits: int
    avg_confidence: float
    cache_size: int


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------

@router.get("/questions", response_model=list[QuestionListItem])
async def list_pending_questions(
    status: Optional[str] = Query(default="draft_ready"),
    limit: int = Query(default=50, le=200),
    db: AsyncSession = Depends(get_db),
):
    """Lista perguntas pendentes de aprovação."""
    query = (
        select(Question)
        .options(selectinload(Question.response))
        .order_by(Question.received_at.desc())
        .limit(limit)
    )

    if status:
        query = query.where(Question.status == status)

    result = await db.execute(query)
    questions = result.scalars().all()

    return [
        QuestionListItem(
            id=q.id,
            ml_question_id=q.ml_question_id,
            ml_item_id=q.ml_item_id,
            text=q.text,
            status=q.status.value,
            resolution_layer=q.resolution_layer.value if q.resolution_layer else None,
            confidence=q.response.confidence if q.response else None,
            draft_text=q.response.draft_text if q.response else None,
            received_at=q.received_at,
        )
        for q in questions
    ]


@router.post("/questions/{question_id}/approve")
async def approve_response(
    question_id: int,
    body: ApproveRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Aprova uma resposta (opcionalmente com edição) e envia ao Mercado Livre.
    Também adiciona ao cache semântico para futuras perguntas similares.
    """
    result = await db.execute(
        select(Question)
        .options(selectinload(Question.response))
        .where(Question.id == question_id)
    )
    question = result.scalar_one_or_none()

    if not question:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada")

    if question.status not in (QuestionStatus.DRAFT_READY, QuestionStatus.PENDING):
        raise HTTPException(status_code=400, detail=f"Pergunta em status inválido: {question.status}")

    response = question.response
    if not response:
        raise HTTPException(status_code=400, detail="Sem rascunho de resposta")

    # Usar texto editado ou o rascunho original
    final_text = body.final_text or response.draft_text

    # Validar limite de caracteres do ML
    if len(final_text) > 2000:
        raise HTTPException(status_code=400, detail="Resposta excede 2000 caracteres")

    # 1. Enviar ao Mercado Livre
    try:
        await ml_api.answer_question(question.ml_question_id, final_text)
    except Exception as e:
        logger.error(f"Erro ao enviar resposta ao ML: {e}")
        raise HTTPException(status_code=502, detail=f"Erro ao enviar ao ML: {str(e)}")

    # 2. Atualizar banco
    response.final_text = final_text
    response.approved_by = body.operator_name
    response.approved_at = datetime.utcnow()
    question.status = QuestionStatus.SENT
    question.answered_at = datetime.utcnow()

    # 3. Adicionar ao cache semântico (para futuras perguntas similares)
    await add_to_cache(question.text, final_text, question.ml_item_id, db)

    logger.info(f"Resposta aprovada e enviada para pergunta {question.ml_question_id}")
    return {"status": "sent", "question_id": question.ml_question_id}


@router.post("/questions/{question_id}/reject")
async def reject_response(
    question_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Rejeita o rascunho — operador responderá manualmente no ML."""
    result = await db.execute(
        select(Question).where(Question.id == question_id)
    )
    question = result.scalar_one_or_none()

    if not question:
        raise HTTPException(status_code=404, detail="Pergunta não encontrada")

    question.status = QuestionStatus.REJECTED
    return {"status": "rejected", "question_id": question.ml_question_id}


@router.get("/dashboard", response_model=DashboardMetrics)
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    """Métricas do dia para o dashboard do operador."""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    # Total hoje
    total_result = await db.execute(
        select(func.count(Question.id)).where(Question.received_at >= today)
    )
    total_today = total_result.scalar() or 0

    # Pendentes
    pending_result = await db.execute(
        select(func.count(Question.id)).where(
            Question.status.in_([QuestionStatus.PENDING, QuestionStatus.DRAFT_READY])
        )
    )
    pending = pending_result.scalar() or 0

    # Enviados hoje
    sent_result = await db.execute(
        select(func.count(Question.id)).where(
            and_(Question.status == QuestionStatus.SENT, Question.answered_at >= today)
        )
    )
    sent = sent_result.scalar() or 0

    # Hits por camada (hoje)
    for layer, name in [(ResolutionLayer.CACHE, "cache"), (ResolutionLayer.RULES, "rules"), (ResolutionLayer.AI, "ai")]:
        pass  # Computed below

    cache_hits_r = await db.execute(
        select(func.count(Question.id)).where(
            and_(Question.resolution_layer == ResolutionLayer.CACHE, Question.received_at >= today)
        )
    )
    rules_hits_r = await db.execute(
        select(func.count(Question.id)).where(
            and_(Question.resolution_layer == ResolutionLayer.RULES, Question.received_at >= today)
        )
    )
    ai_hits_r = await db.execute(
        select(func.count(Question.id)).where(
            and_(Question.resolution_layer == ResolutionLayer.AI, Question.received_at >= today)
        )
    )

    # Confiança média
    avg_result = await db.execute(
        select(func.avg(Response.confidence)).where(Response.created_at >= today)
    )

    # Tamanho do cache
    cache_size_r = await db.execute(
        select(func.count(ResponseCache.id)).where(ResponseCache.active == True)
    )

    return DashboardMetrics(
        total_today=total_today,
        pending=pending,
        sent=sent,
        cache_hits=cache_hits_r.scalar() or 0,
        rules_hits=rules_hits_r.scalar() or 0,
        ai_hits=ai_hits_r.scalar() or 0,
        avg_confidence=round(avg_result.scalar() or 0, 2),
        cache_size=cache_size_r.scalar() or 0,
    )
