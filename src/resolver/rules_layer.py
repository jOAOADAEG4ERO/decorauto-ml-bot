"""
Camada 2 — Regras FAQ.

Resolve perguntas genéricas e recorrentes que não dependem do produto
específico: garantia, nota fiscal, prazo de entrega, formas de pagamento, etc.

Para produtos artesanais/customizáveis, as perguntas sobre viabilidade
de customização, materiais e produtos semelhantes vão para a Camada 3 (IA),
que analisa o contexto do anúncio.

Resolve ~20-25% das perguntas (custo: R$0).
"""

import re
import logging
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Product

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Regras FAQ — perguntas genéricas com respostas padrão
# ---------------------------------------------------------------------------

FAQ_RULES = [
    {
        "patterns": [
            r"nota\s+fiscal",
            r"emite\s+nota",
            r"nfe",
            r"nf[\s\-]?e",
        ],
        "answer": (
            "Olá! Sim, emitimos nota fiscal em todas as vendas. "
            "Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.98,
    },
    {
        "patterns": [
            r"garantia",
            r"defeito",
            r"veio\s+(?:com\s+)?problema",
            r"troca[r]?\s+(?:se|caso)",
        ],
        "answer": (
            "Olá! Nossos produtos possuem garantia contra defeitos de fabricação "
            "conforme descrito no anúncio. Caso receba com algum problema, "
            "entre em contato que resolvemos. Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.95,
    },
    {
        "patterns": [
            r"prazo\s+(?:de\s+)?(?:entrega|envio)",
            r"quanto\s+(?:tempo|dias?).*(?:chega|entrega|envio|demora)",
            r"demora\s+(?:muito|quanto).*(?:chega|entrega)",
            r"quando\s+(?:chega|recebo|envia)",
        ],
        "answer": (
            "Olá! O prazo de entrega é calculado automaticamente pelo Mercado Livre "
            "conforme seu CEP. Após a confirmação do pagamento, despachamos o mais "
            "rápido possível. Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.95,
    },
    {
        "patterns": [
            r"frete\s+gr[áa]tis",
            r"valor\s+(?:do\s+)?frete",
            r"quanto\s+(?:custa|fica|sai).*frete",
            r"frete\s+(?:quanto|custa|fica)",
        ],
        "answer": (
            "Olá! O valor do frete é calculado automaticamente pelo Mercado Livre "
            "conforme seu endereço. Basta inserir seu CEP na página do anúncio "
            "para ver o custo e o prazo. Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.95,
    },
    {
        "patterns": [
            r"parcela[r]?",
            r"forma.*pagamento",
            r"paga.*cart[aã]o",
            r"aceita.*(?:pix|boleto|cart[aã]o)",
            r"(?:pix|boleto|cart[aã]o).*aceita",
            r"quantas\s+vezes",
        ],
        "answer": (
            "Olá! Aceitamos todas as formas de pagamento disponíveis no Mercado Livre: "
            "cartão de crédito (com parcelamento), boleto, Pix e saldo em conta. "
            "Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.95,
    },
    {
        "patterns": [
            r"pronta\s+entrega",
            r"tem\s+(?:em\s+)?estoque",
            r"(?:disponível|disponivel)\s+(?:para|pra)",
            r"tem\s+(?:pronto|disponível|disponivel)",
        ],
        "answer": (
            "Olá! A disponibilidade está indicada no anúncio. Se o anúncio está ativo, "
            "temos disponível ou produzimos sob encomenda. Pode comprar que entraremos em "
            "contato caso precise de algum detalhe. Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.90,
    },
    {
        "patterns": [
            r"(?:desconto|descontinho)",
            r"menor\s+(?:pre[çc]o|valor)",
            r"(?:pre[çc]o|valor)\s+(?:menor|melhor)",
            r"faz\s+(?:por\s+)?(?:menos|quanto)",
            r"negocia[r]?",
        ],
        "answer": (
            "Olá! Nossos preços já estão no melhor valor possível para a qualidade "
            "que oferecemos. Para compras em maior quantidade, podemos avaliar "
            "condições especiais. Qualquer dúvida estamos à disposição!"
        ),
        "confidence": 0.90,
    },
]


def try_rules_sync(question_text: str) -> tuple[str | None, float]:
    """
    Tenta resolver a pergunta usando regras FAQ.

    Returns:
        (resposta, confiança) ou (None, 0.0)
    """
    text_lower = question_text.lower().strip()

    for rule in FAQ_RULES:
        for pattern in rule["patterns"]:
            if re.search(pattern, text_lower):
                logger.info(f"FAQ match: {pattern!r}")
                return rule["answer"], rule["confidence"]

    return None, 0.0


async def try_rules(
    question_text: str,
    product: Product,
    db: AsyncSession,
) -> str | None:
    """
    Tenta resolver a pergunta usando regras FAQ.
    Mantém a assinatura async para compatibilidade com o pipeline.

    Returns:
        Texto da resposta ou None se não conseguir resolver
    """
    answer, _ = try_rules_sync(question_text)
    return answer
