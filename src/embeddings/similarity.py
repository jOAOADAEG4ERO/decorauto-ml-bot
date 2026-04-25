"""
Motor de embeddings para o cache semântico.

Usa sentence-transformers (modelo local, sem custo de API) para gerar
vetores de texto e calcular similaridade entre perguntas.
"""

import numpy as np
import logging
from functools import lru_cache
from sentence_transformers import SentenceTransformer

from src.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache()
def _get_model() -> SentenceTransformer:
    """Carrega o modelo de embedding uma única vez."""
    model_name = get_settings().embedding_model
    logger.info(f"Carregando modelo de embeddings: {model_name}")
    return SentenceTransformer(model_name)


def generate_embedding(text: str) -> list[float]:
    """Gera o vetor de embedding para um texto."""
    model = _get_model()
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tolist()


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Calcula similaridade coseno entre dois vetores."""
    a = np.array(vec_a)
    b = np.array(vec_b)
    dot = np.dot(a, b)
    norm = np.linalg.norm(a) * np.linalg.norm(b)
    if norm == 0:
        return 0.0
    return float(dot / norm)


def find_most_similar(
    query_embedding: list[float],
    candidates: list[tuple[int, list[float]]],  # [(id, embedding), ...]
    threshold: float | None = None,
) -> tuple[int | None, float]:
    """
    Encontra o candidato mais similar ao query.

    Args:
        query_embedding: vetor da pergunta nova
        candidates: lista de (id, embedding) do cache
        threshold: limiar mínimo de similaridade

    Returns:
        (id_do_mais_similar, score) ou (None, 0.0) se nenhum passar do limiar
    """
    if threshold is None:
        threshold = get_settings().similarity_threshold

    best_id = None
    best_score = 0.0

    for cand_id, cand_emb in candidates:
        score = cosine_similarity(query_embedding, cand_emb)
        if score > best_score:
            best_score = score
            best_id = cand_id

    if best_score >= threshold:
        return best_id, best_score

    return None, best_score
