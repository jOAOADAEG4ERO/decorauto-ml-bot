"""
Camada 1 — Cache Semântico.

Busca no banco respostas já aprovadas para perguntas similares
do mesmo produto. Se encontrar com score acima do limiar, retorna
a resposta cacheada sem custo de API.

Resolve ~60% das perguntas (custo: R$0).
"""

import logging
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import ResponseCache
from src.embeddings.similarity import generate_embedding, find_most_similar

logger = logging.getLogger(__name__)


async def try_cache(
    question_text: str,
    ml_item_id: str,
    db: AsyncSession,
) -> tuple[str | None, float]:
    """
    Tenta resolver a pergunta via cache semântico.

    Args:
        question_text: texto da pergunta
        ml_item_id: ID do anúncio (cache é por produto)
        db: sessão do banco

    Returns:
        (resposta_cacheada, similarity_score) ou (None, 0.0)
    """
    # 1. Gerar embedding da pergunta nova
    query_embedding = generate_embedding(question_text)

    # 2. Buscar todos os embeddings ativos do mesmo produto
    result = await db.execute(
        select(ResponseCache.id, ResponseCache.embedding, ResponseCache.answer_text)
        .where(ResponseCache.ml_item_id == ml_item_id)
        .where(ResponseCache.active == True)
    )
    rows = result.all()

    if not rows:
        logger.debug(f"Cache vazio para item {ml_item_id}")
        return None, 0.0

    # 3. Encontrar a mais similar
    candidates = [(row.id, row.embedding) for row in rows]
    best_id, score = find_most_similar(query_embedding, candidates)

    if best_id is None:
        logger.debug(f"Nenhum match no cache (melhor score: {score:.3f})")
        return None, score

    # 4. Buscar a resposta e atualizar contagem
    matched = next(r for r in rows if r.id == best_id)

    await db.execute(
        ResponseCache.__table__.update()
        .where(ResponseCache.id == best_id)
        .values(times_used=ResponseCache.times_used + 1, last_used_at=datetime.utcnow())
    )

    logger.info(f"Cache HIT para item {ml_item_id} (score: {score:.3f})")
    return matched.answer_text, score


async def add_to_cache(
    question_text: str,
    answer_text: str,
    ml_item_id: str,
    db: AsyncSession,
):
    """
    Adiciona uma resposta aprovada ao cache semântico.
    Chamado quando o operador aprova uma resposta.
    """
    embedding = generate_embedding(question_text)

    cache_entry = ResponseCache(
        ml_item_id=ml_item_id,
        question_text=question_text,
        answer_text=answer_text,
        embedding=embedding,
        active=True,
    )
    db.add(cache_entry)
    logger.info(f"Nova entrada adicionada ao cache para item {ml_item_id}")
