"""
Modelos do banco de dados — Decorauto ML Bot.

Tabelas:
- questions: perguntas recebidas do Mercado Livre
- responses: respostas geradas (rascunho + final)
- response_cache: cache semântico de perguntas/respostas aprovadas
- product_compatibility: tabela de compatibilidade peça × veículo
- products: dados de produtos/anúncios
"""

from datetime import datetime
from enum import Enum as PyEnum

from sqlalchemy import (
    Column, Integer, BigInteger, String, Text, Float,
    DateTime, ForeignKey, Enum, Boolean, Index, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import relationship

from src.database.connection import Base


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class QuestionStatus(str, PyEnum):
    PENDING = "pending"           # Aguardando processamento
    DRAFT_READY = "draft_ready"   # Rascunho gerado, aguardando aprovação
    APPROVED = "approved"         # Aprovado pelo operador
    SENT = "sent"                 # Resposta enviada ao ML
    REJECTED = "rejected"         # Rejeitado pelo operador
    EXPIRED = "expired"           # Expirou sem resposta


class ResolutionLayer(str, PyEnum):
    CACHE = "cache"       # Camada 1: cache semântico
    RULES = "rules"       # Camada 2: regras + BD
    AI = "ai"             # Camada 3: Claude Haiku


# ---------------------------------------------------------------------------
# Products (dados do anúncio)
# ---------------------------------------------------------------------------

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ml_item_id = Column(String(20), unique=True, nullable=False, index=True)
    title = Column(String(256), nullable=False)
    description = Column(Text, default="")
    category_id = Column(String(20), default="")
    price = Column(Float, default=0)
    attributes_json = Column(Text, default="{}")  # ficha técnica como JSON
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    compatibilities = relationship("ProductCompatibility", back_populates="product")
    questions = relationship("Question", back_populates="product")


# ---------------------------------------------------------------------------
# Product Compatibility (peça × veículo)
# ---------------------------------------------------------------------------

class ProductCompatibility(Base):
    __tablename__ = "product_compatibility"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    brand = Column(String(64), nullable=False)         # Ex: Volkswagen
    model = Column(String(64), nullable=False)          # Ex: Gol
    year_from = Column(Integer, nullable=False)          # Ex: 2014
    year_to = Column(Integer, nullable=False)            # Ex: 2020
    engine = Column(String(32), default="")              # Ex: 1.0, 1.6
    variant = Column(String(64), default="")             # Ex: G6, Trendline
    notes = Column(Text, default="")

    product = relationship("Product", back_populates="compatibilities")

    __table_args__ = (
        Index("ix_compat_brand_model", "brand", "model"),
        Index("ix_compat_product", "product_id"),
    )


# ---------------------------------------------------------------------------
# Questions (perguntas do ML)
# ---------------------------------------------------------------------------

class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ml_question_id = Column(BigInteger, unique=True, nullable=False, index=True)
    ml_item_id = Column(String(20), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    buyer_id = Column(BigInteger, nullable=False)
    text = Column(Text, nullable=False)
    status = Column(
        Enum(QuestionStatus),
        default=QuestionStatus.PENDING,
        nullable=False,
        index=True
    )
    resolution_layer = Column(Enum(ResolutionLayer), nullable=True)
    similarity_score = Column(Float, nullable=True)     # Score do cache, se aplicável
    received_at = Column(DateTime, default=datetime.utcnow)
    answered_at = Column(DateTime, nullable=True)

    product = relationship("Product", back_populates="questions")
    response = relationship("Response", back_populates="question", uselist=False)


# ---------------------------------------------------------------------------
# Responses (respostas geradas)
# ---------------------------------------------------------------------------

class Response(Base):
    __tablename__ = "responses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    question_id = Column(Integer, ForeignKey("questions.id"), unique=True, nullable=False)
    draft_text = Column(Text, nullable=False)            # Rascunho gerado pela IA/cache/regra
    final_text = Column(Text, nullable=True)             # Texto final (após edição do operador)
    resolution_layer = Column(Enum(ResolutionLayer), nullable=False)
    confidence = Column(Float, default=0.0)              # 0-1, confiança da IA
    approved_by = Column(String(64), nullable=True)      # Nome/ID do operador
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    question = relationship("Question", back_populates="response")


# ---------------------------------------------------------------------------
# Response Cache (cache semântico)
# ---------------------------------------------------------------------------

class ResponseCache(Base):
    __tablename__ = "response_cache"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ml_item_id = Column(String(20), nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    answer_text = Column(Text, nullable=False)
    embedding = Column(ARRAY(Float), nullable=False)     # Vetor do embedding
    times_used = Column(Integer, default=0)               # Quantas vezes foi reutilizado
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_cache_item_active", "ml_item_id", "active"),
    )
