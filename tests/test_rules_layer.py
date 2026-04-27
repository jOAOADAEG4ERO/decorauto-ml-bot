"""
Testes da Camada 2 — Regras FAQ.

Testa se as regras FAQ reconhecem perguntas genéricas recorrentes
e retornam respostas padrão adequadas.
"""

import pytest
from src.resolver.rules_layer import try_rules_sync


class TestFAQRules:
    """Testa match de perguntas genéricas com regras FAQ."""

    def test_nota_fiscal(self):
        answer, conf = try_rules_sync("Vem com nota fiscal?")
        assert answer is not None
        assert "nota fiscal" in answer.lower()
        assert conf >= 0.95

    def test_emite_nota(self):
        answer, _ = try_rules_sync("Emite nota?")
        assert answer is not None

    def test_garantia(self):
        answer, conf = try_rules_sync("Qual a garantia desse produto?")
        assert answer is not None
        assert "garantia" in answer.lower()
        assert conf >= 0.90

    def test_defeito(self):
        answer, _ = try_rules_sync("E se vier com defeito?")
        assert answer is not None

    def test_prazo_entrega(self):
        answer, conf = try_rules_sync("Quanto tempo demora pra chegar?")
        assert answer is not None
        assert "prazo" in answer.lower() or "entrega" in answer.lower()
        assert conf >= 0.90

    def test_quando_chega(self):
        answer, _ = try_rules_sync("Quando chega em SP?")
        assert answer is not None

    def test_frete(self):
        answer, _ = try_rules_sync("Quanto custa o frete?")
        assert answer is not None
        assert "frete" in answer.lower()

    def test_frete_gratis(self):
        answer, _ = try_rules_sync("Tem frete grátis?")
        assert answer is not None

    def test_parcelamento(self):
        answer, _ = try_rules_sync("Parcela em quantas vezes?")
        assert answer is not None
        assert "pagamento" in answer.lower() or "parcel" in answer.lower()

    def test_aceita_pix(self):
        answer, _ = try_rules_sync("Aceita pix?")
        assert answer is not None

    def test_pronta_entrega(self):
        answer, _ = try_rules_sync("Tem pronta entrega?")
        assert answer is not None

    def test_estoque(self):
        answer, _ = try_rules_sync("Tem em estoque?")
        assert answer is not None

    def test_desconto(self):
        answer, _ = try_rules_sync("Faz por menos?")
        assert answer is not None

    def test_negocia(self):
        answer, _ = try_rules_sync("Negocia o valor?")
        assert answer is not None


class TestFAQNonMatch:
    """Perguntas que NÃO devem ser capturadas pelas regras FAQ
    (devem ir para a IA — Camada 3)."""

    def test_customizacao(self):
        answer, _ = try_rules_sync("Consigo fazer em azul marinho?")
        assert answer is None

    def test_produto_semelhante(self):
        answer, _ = try_rules_sync("Tem algo parecido para moto?")
        assert answer is None

    def test_material(self):
        answer, _ = try_rules_sync("Qual o material desse produto?")
        assert answer is None

    def test_resistencia(self):
        answer, _ = try_rules_sync("É resistente ao sol e chuva?")
        assert answer is None

    def test_tamanho(self):
        answer, _ = try_rules_sync("Tem em outro tamanho?")
        assert answer is None

    def test_personalizacao(self):
        answer, _ = try_rules_sync("Dá pra colocar o logo da minha empresa?")
        assert answer is None

    def test_encaixa_modelo(self):
        answer, _ = try_rules_sync("Encaixa no painel do HB20?")
        assert answer is None


class TestFAQResponseFormat:
    """Verifica formato das respostas FAQ."""

    def test_comeca_com_ola(self):
        answer, _ = try_rules_sync("Tem nota fiscal?")
        assert answer.startswith("Olá!")

    def test_termina_acolhedor(self):
        answer, _ = try_rules_sync("Qual a garantia?")
        assert "disposição" in answer.lower()

    def test_dentro_do_limite(self):
        for pergunta in [
            "Nota fiscal?", "Garantia?", "Frete?",
            "Parcela?", "Estoque?", "Desconto?",
        ]:
            answer, _ = try_rules_sync(pergunta)
            if answer:
                assert len(answer) <= 2000, f"Resposta para '{pergunta}' excede 2000 chars"
