"""
Testes da Camada 3 — Claude Haiku.

Testa o system prompt e a formatação das respostas
para o contexto de produtos artesanais/customizáveis.
"""

import pytest
from src.resolver.ai_layer import SYSTEM_PROMPT


class TestSystemPrompt:
    """Valida que o system prompt contém as regras essenciais."""

    def test_limite_caracteres_mencionado(self):
        assert "300" in SYSTEM_PROMPT

    def test_proibe_emoji(self):
        assert "emoji" in SYSTEM_PROMPT.lower()

    def test_proibe_mencionar_ia(self):
        assert "IA" in SYSTEM_PROMPT

    def test_menciona_nota_fiscal(self):
        assert "nota fiscal" in SYSTEM_PROMPT.lower()

    def test_menciona_garantia(self):
        assert "garantia" in SYSTEM_PROMPT.lower()

    def test_tom_acolhedor(self):
        assert "disposição" in SYSTEM_PROMPT.lower()

    def test_menciona_customizacao(self):
        assert "customiz" in SYSTEM_PROMPT.lower()

    def test_menciona_artesanal(self):
        assert "artesana" in SYSTEM_PROMPT.lower()

    def test_menciona_personalizar(self):
        assert "personaliz" in SYSTEM_PROMPT.lower()

    def test_menciona_sob_encomenda(self):
        assert "sob encomenda" in SYSTEM_PROMPT.lower()
