"""
Pipeline de resolução — orquestra as 3 camadas.

Ordem:
1. Cache Semântico (custo zero, ~60% das perguntas)
2. Regras + BD de Compatibilidade (custo zero, ~25%)
3. Claude Haiku (custo baixo, ~15%)

Cada camada tenta resolver. Se conseguir, para. Se não, passa para a próxima.
"""

import logging
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import (
    Question, Product, Response, QuestionStatus, ResolutionLayer
)
from src.resolver.cache_layer import try_cache
from src.resolver.rules_layer import try_rules
from src.resolver.ai_layer import generate_response

logger = logging.getLogger(__name__)


async def resolve_question(
    question: Question,
    product: Product,
    db: AsyncSession,
) -> Response:
    """
    Resolve uma pergunta passando pelas 3 camadas em ordem.

    Retorna o Response criado (status: DRAFT_READY para aprovação do operador).
    """
    draft_text = None
    layer = None
    confidence = 0.0
    similarity_score = None

    # -----------------------------------------------------------------------
    # Camada 1: Cache Semântico
    # -----------------------------------------------------------------------
    logger.info(f"[Camada 1] Tentando cache para pergunta {question.ml_question_id}")
    cached_answer, score = await try_cache(question.text, question.ml_item_id, db)

    if cached_answer:
        draft_text = cached_answer
        layer = ResolutionLayer.CACHE
        confidence = score
        similarity_score = score
        logger.info(f"[Camada 1] RESOLVIDO via cache (score: {score:.3f})")

    # -----------------------------------------------------------------------
    # Camada 2: Regras + Banco de Dados
    # -----------------------------------------------------------------------
    if draft_text is None:
        logger.info(f"[Camada 2] Tentando regras para pergunta {question.ml_question_id}")
        rules_answer = await try_rules(question.text, product, db)

        if rules_answer:
            draft_text = rules_answer
            layer = ResolutionLayer.RULES
            confidence = 0.95  # Alta confiança (dados do banco)
            logger.info(f"[Camada 2] RESOLVIDO via regras")

    # -----------------------------------------------------------------------
    # Camada 3: Claude Haiku
    # -----------------------------------------------------------------------
    if draft_text is None:
        logger.info(f"[Camada 3] Gerando resposta com IA para pergunta {question.ml_question_id}")
        ai_answer, ai_confidence = await generate_response(question.text, product)
        draft_text = ai_answer
        layer = ResolutionLayer.AI
        confidence = ai_confidence
        logger.info(f"[Camada 3] RESOLVIDO via IA (confiança: {ai_confidence:.2f})")

    # -----------------------------------------------------------------------
    # Salvar resultado
    # -----------------------------------------------------------------------
    response = Response(
        question_id=question.id,
        draft_text=draft_text,
        resolution_layer=layer,
        confidence=confidence,
    )
    db.add(response)

    question.status = QuestionStatus.DRAFT_READY
    question.resolution_layer = layer
    question.similarity_score = similarity_score

    logger.info(
        f"Pergunta {question.ml_question_id} resolvida: "
        f"camada={layer.value}, confiança={confidence:.2f}"
    )

    return response
