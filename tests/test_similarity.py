"""
Testes do motor de embeddings e cache semântico.

Verifica que perguntas similares têm score alto
e perguntas diferentes têm score baixo.
"""

import pytest
from src.embeddings.similarity import (
    generate_embedding,
    cosine_similarity,
    find_most_similar,
)


class TestEmbeddings:
    """Testa geração e comparação de embeddings."""

    def test_embedding_retorna_lista(self):
        emb = generate_embedding("teste")
        assert isinstance(emb, list)
        assert len(emb) > 0

    def test_embedding_dimensao_consistente(self):
        emb1 = generate_embedding("teste 1")
        emb2 = generate_embedding("teste 2")
        assert len(emb1) == len(emb2)

    def test_mesma_pergunta_score_alto(self):
        emb1 = generate_embedding("serve no gol 2018?")
        emb2 = generate_embedding("serve no gol 2018?")
        score = cosine_similarity(emb1, emb2)
        assert score > 0.99

    def test_perguntas_similares_score_alto(self):
        emb1 = generate_embedding("serve no gol 2018?")
        emb2 = generate_embedding("funciona no gol g6 2018?")
        score = cosine_similarity(emb1, emb2)
        assert score > 0.7

    def test_perguntas_diferentes_score_baixo(self):
        emb1 = generate_embedding("serve no gol 2018?")
        emb2 = generate_embedding("qual a garantia do produto?")
        score = cosine_similarity(emb1, emb2)
        assert score < 0.6

    def test_compatibilidade_vs_frete(self):
        emb1 = generate_embedding("cabe no civic 2020?")
        emb2 = generate_embedding("quanto tempo demora a entrega?")
        score = cosine_similarity(emb1, emb2)
        assert score < 0.5


class TestFindMostSimilar:
    """Testa busca do candidato mais similar."""

    def test_encontra_mais_similar(self):
        query = generate_embedding("serve no gol 2019?")
        candidates = [
            (1, generate_embedding("qual a garantia?")),
            (2, generate_embedding("serve no gol 2018?")),
            (3, generate_embedding("quanto custa o frete?")),
        ]
        best_id, score = find_most_similar(query, candidates, threshold=0.7)
        assert best_id == 2
        assert score > 0.7

    def test_retorna_none_se_abaixo_do_limiar(self):
        query = generate_embedding("serve no gol 2019?")
        candidates = [
            (1, generate_embedding("qual a garantia?")),
            (2, generate_embedding("quanto custa o frete?")),
        ]
        best_id, score = find_most_similar(query, candidates, threshold=0.95)
        assert best_id is None

    def test_lista_vazia(self):
        query = generate_embedding("teste")
        best_id, score = find_most_similar(query, [], threshold=0.5)
        assert best_id is None
        assert score == 0.0
