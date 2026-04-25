"""
Camada 3 — Claude Haiku (IA).

Última camada de resolução. Só recebe perguntas que o cache e as regras
não conseguiram responder. Usa o modelo mais leve da Anthropic para
manter o custo baixo.

Resolve ~15% das perguntas (custo: ~R$120/mês para 200 perguntas/dia).
"""

import logging
import anthropic

from src.config import get_settings
from src.database.models import Product

logger = logging.getLogger(__name__)

# Modelo Haiku — mais rápido e barato
CLAUDE_MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """Você é o assistente de vendas da Decorauto, uma loja de autopeças no Mercado Livre.

REGRAS OBRIGATÓRIAS:
1. Responda de forma objetiva, educada e profissional.
2. Máximo 300 caracteres (limite do Mercado Livre).
3. Nunca invente informações sobre compatibilidade — se não tiver certeza, diga que vai verificar.
4. Nunca mencione preço de concorrentes ou outras lojas.
5. Não use emojis, links ou formatação (o ML não suporta).
6. Sempre termine com uma frase acolhedora como "Qualquer dúvida estamos à disposição!".
7. Nunca diga que é uma IA — responda como se fosse um atendente humano da loja.
8. Use linguagem natural brasileira, sem termos técnicos desnecessários.

SOBRE A LOJA:
- Todas as peças são novas (não remanufaturadas), salvo indicação no anúncio.
- Emitimos nota fiscal.
- Garantia conforme descrito no anúncio (geralmente 3 meses).
- Prazo de envio conforme calculado pelo Mercado Livre.
"""


async def generate_response(
    question_text: str,
    product: Product,
) -> tuple[str, float]:
    """
    Gera uma resposta usando Claude Haiku.

    Args:
        question_text: texto da pergunta do comprador
        product: dados do produto/anúncio

    Returns:
        (resposta_gerada, confiança 0-1)
    """
    settings = get_settings()
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    # Montar contexto do produto
    product_context = (
        f"PRODUTO: {product.title}\n"
        f"DESCRIÇÃO: {product.description[:500]}\n"
        f"PREÇO: R${product.price:.2f}\n"
        f"FICHA TÉCNICA: {product.attributes_json[:500]}\n"
    )

    user_message = (
        f"{product_context}\n"
        f"---\n"
        f"PERGUNTA DO COMPRADOR: {question_text}\n"
        f"---\n"
        f"Responda a pergunta acima de forma objetiva e dentro do limite de 300 caracteres."
    )

    try:
        response = await client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=200,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        answer = response.content[0].text.strip()

        # Truncar se exceder 300 chars (segurança)
        if len(answer) > 300:
            answer = answer[:297] + "..."

        # Estimar confiança baseado no stop_reason
        confidence = 0.85 if response.stop_reason == "end_turn" else 0.6

        logger.info(f"IA gerou resposta ({len(answer)} chars, confiança: {confidence})")
        return answer, confidence

    except Exception as e:
        logger.error(f"Erro ao chamar Claude API: {e}", exc_info=True)
        return (
            "Olá! Obrigado pela pergunta. Vou verificar e retorno em breve. "
            "Qualquer dúvida estamos à disposição!",
            0.3
        )
