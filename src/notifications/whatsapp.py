"""
Notificações via WhatsApp — avisa o operador quando um rascunho fica pronto.

Suporta múltiplos provedores via configuração:
- evolution: Evolution API (open source, self-hosted ou cloud)
- z-api: Z-API (serviço brasileiro)
- callmebot: CallMeBot (gratuito, sem setup de servidor)
- webhook: Webhook genérico (conecta a n8n, Make.com, Zapier, etc.)

Configuração via variáveis de ambiente:
  WHATSAPP_ENABLED=true
  WHATSAPP_PROVIDER=callmebot
  WHATSAPP_PHONE=5511999999999
  WHATSAPP_API_KEY=chave_do_provedor
  WHATSAPP_API_URL=https://api.callmebot.com  (opcional, depende do provedor)
"""

import logging
import httpx
from urllib.parse import quote

from src.config import get_settings

logger = logging.getLogger(__name__)


async def notify_draft_ready(
    question_text: str,
    draft_text: str,
    resolution_layer: str,
    ml_item_id: str,
    confidence: float,
):
    """
    Envia notificação WhatsApp ao operador informando que há um rascunho
    pronto para aprovação.
    """
    settings = get_settings()

    if not settings.whatsapp_enabled:
        return

    label_layer = {"cache": "Cache", "rules": "FAQ", "ai": "IA"}.get(resolution_layer, resolution_layer)
    conf_pct = int(confidence * 100)

    message = (
        f"*Decorauto Bot*\n"
        f"Nova pergunta pronta para aprovação!\n\n"
        f"Pergunta: {question_text[:150]}\n"
        f"Rascunho: {draft_text[:150]}\n"
        f"Camada: {label_layer} ({conf_pct}%)\n"
        f"Produto: {ml_item_id}\n\n"
        f"Acesse o painel para aprovar."
    )

    try:
        provider = settings.whatsapp_provider.lower()

        if provider == "callmebot":
            await _send_callmebot(settings, message)
        elif provider == "evolution":
            await _send_evolution(settings, message)
        elif provider == "z-api":
            await _send_zapi(settings, message)
        elif provider == "webhook":
            await _send_webhook(settings, message)
        else:
            logger.warning(f"Provedor WhatsApp desconhecido: {provider}")
            return

        logger.info(f"Notificação WhatsApp enviada ({provider})")

    except Exception as e:
        logger.error(f"Erro ao enviar WhatsApp: {e}", exc_info=True)


async def _send_callmebot(settings, message: str):
    """CallMeBot — gratuito, sem servidor próprio.
    Setup: envie 'I allow callmebot to send me messages' para +34 644 71 99 43 no WhatsApp.
    Pegue sua apikey em https://www.callmebot.com/blog/free-api-whatsapp-messages/
    """
    url = (
        f"https://api.callmebot.com/whatsapp.php"
        f"?phone={settings.whatsapp_phone}"
        f"&text={quote(message)}"
        f"&apikey={settings.whatsapp_api_key}"
    )
    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10)
        if resp.status_code != 200:
            logger.warning(f"CallMeBot retornou {resp.status_code}: {resp.text[:200]}")


async def _send_evolution(settings, message: str):
    """Evolution API — open source, popular no Brasil."""
    url = f"{settings.whatsapp_api_url}/message/sendText/{settings.whatsapp_instance}"
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            url,
            headers={"apikey": settings.whatsapp_api_key},
            json={
                "number": settings.whatsapp_phone,
                "text": message,
            },
            timeout=10,
        )
        resp.raise_for_status()


async def _send_zapi(settings, message: str):
    """Z-API — serviço brasileiro de WhatsApp."""
    url = f"https://api.z-api.io/instances/{settings.whatsapp_instance}/token/{settings.whatsapp_api_key}/send-text"
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            url,
            json={
                "phone": settings.whatsapp_phone,
                "message": message,
            },
            timeout=10,
        )
        resp.raise_for_status()


async def _send_webhook(settings, message: str):
    """Webhook genérico — conecta a n8n, Make.com, Zapier, etc."""
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            settings.whatsapp_api_url,
            json={
                "phone": settings.whatsapp_phone,
                "message": message,
                "source": "decorauto-ml-bot",
            },
            headers={"Authorization": f"Bearer {settings.whatsapp_api_key}"} if settings.whatsapp_api_key else {},
            timeout=10,
        )
        resp.raise_for_status()
