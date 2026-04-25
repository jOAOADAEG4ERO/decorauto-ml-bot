"""
Testes da Camada 2 — Regras + Extração de Veículo.

Testa se o parser reconhece os padrões mais comuns de perguntas
de compatibilidade que compradores fazem no Mercado Livre.
"""

import pytest
from src.resolver.rules_layer import _extract_vehicle_info


# ---------------------------------------------------------------------------
# Testes de extração de veículo
# ---------------------------------------------------------------------------

class TestExtractVehicle:
    """Testa extração de marca, modelo e ano de perguntas reais."""

    def test_serve_no_gol_2018(self):
        result = _extract_vehicle_info("Serve no Gol 2018?")
        assert result is not None
        assert result["model"] is not None
        assert "gol" in result["model"].lower()
        assert result["year"] == 2018

    def test_compativel_com_civic(self):
        result = _extract_vehicle_info("É compatível com Honda Civic 2020?")
        assert result is not None
        assert result["brand"] == "honda"
        assert result["year"] == 2020

    def test_funciona_no_onix(self):
        result = _extract_vehicle_info("Funciona no Chevrolet Onix 2019?")
        assert result is not None
        assert result["brand"] == "chevrolet"
        assert result["year"] == 2019

    def test_tenho_um_gol(self):
        result = _extract_vehicle_info("Tenho um Gol 2017, serve?")
        assert result is not None
        assert "gol" in result["model"].lower()
        assert result["year"] == 2017

    def test_para_fiat_argo(self):
        result = _extract_vehicle_info("Para Fiat Argo 2021 funciona?")
        assert result is not None
        assert result["brand"] == "fiat"

    def test_cabe_no_fox(self):
        result = _extract_vehicle_info("Cabe no Fox 2015?")
        assert result is not None
        assert result["year"] == 2015

    def test_vw_alias(self):
        result = _extract_vehicle_info("Serve no VW Gol 2019?")
        assert result is not None
        assert result["brand"] == "volkswagen"

    def test_gm_alias(self):
        result = _extract_vehicle_info("Funciona no GM Onix 2018?")
        assert result is not None
        assert result["brand"] == "chevrolet"

    def test_sem_ano(self):
        result = _extract_vehicle_info("Serve no Gol?")
        assert result is not None
        assert result["year"] is None

    def test_pergunta_nao_compatibilidade(self):
        """Perguntas que NÃO são de compatibilidade devem retornar None."""
        result = _extract_vehicle_info("Qual a garantia?")
        assert result is None

    def test_nota_fiscal(self):
        result = _extract_vehicle_info("Vem com nota fiscal?")
        assert result is None

    def test_prazo_entrega(self):
        result = _extract_vehicle_info("Quanto tempo demora pra chegar?")
        assert result is None

    def test_encaixa_no_palio(self):
        result = _extract_vehicle_info("Encaixa no Fiat Palio 2014?")
        assert result is not None
        assert result["brand"] == "fiat"
        assert result["year"] == 2014

    def test_meu_carro(self):
        result = _extract_vehicle_info("Meu carro é um Hyundai HB20 2021, serve?")
        assert result is not None
        assert result["brand"] == "hyundai"
        assert result["year"] == 2021

    def test_pra_toyota_corolla(self):
        result = _extract_vehicle_info("Pra Toyota Corolla 2022 serve?")
        assert result is not None
        assert result["brand"] == "toyota"
        assert result["year"] == 2022


# ---------------------------------------------------------------------------
# Testes de formato de resposta
# ---------------------------------------------------------------------------

class TestResponseFormat:
    """Verifica que respostas geradas pela camada de regras seguem o padrão."""

    def test_resposta_positiva_tem_saudacao(self):
        """Respostas devem começar com 'Olá!'"""
        # Testaremos isso via mock quando integrarmos
        pass

    def test_resposta_dentro_limite(self):
        """Respostas devem ter no máximo 2000 caracteres."""
        # Testaremos isso via mock quando integrarmos
        pass
