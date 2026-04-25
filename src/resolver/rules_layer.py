"""
Camada 2 — Regras + Banco de Dados.

Resolve perguntas de compatibilidade ("serve no Gol 2018?") usando
a tabela de compatibilidade, sem chamar nenhuma IA.

Resolve ~25% das perguntas (custo: R$0).
"""

import re
import logging
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from src.database.models import Product, ProductCompatibility

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Padrões comuns de perguntas de compatibilidade
# ---------------------------------------------------------------------------

COMPATIBILITY_PATTERNS = [
    r"(?:serve|cabe|encaixa|funciona|compat[íi]vel|adapta)\s+(?:n[oa]|para|no\s+meu|em)\s+(.+)",
    r"(?:tenho|meu|possuo)\s+(?:um|uma)?\s*(.+?)[\.,\?]?\s*(?:serve|funciona|encaixa|cabe)",
    r"(?:para|pro|pra)\s+(.+?)[\s,]*(?:serve|funciona|\?)",
]

# Marcas conhecidas para extração
KNOWN_BRANDS = [
    "volkswagen", "vw", "gol", "chevrolet", "gm", "fiat", "ford",
    "hyundai", "honda", "toyota", "renault", "nissan", "jeep",
    "peugeot", "citroen", "mitsubishi", "kia", "bmw", "mercedes",
    "audi", "volvo", "chery", "jac", "lifan", "caoa",
]

BRAND_ALIASES = {
    "vw": "volkswagen", "gm": "chevrolet",
}


def _extract_vehicle_info(text: str) -> dict | None:
    """
    Tenta extrair marca, modelo e ano de um texto de pergunta.

    Ex: "Serve no Gol G6 2018?" -> {brand: "volkswagen", model: "gol", year: 2018}
    """
    text_lower = text.lower().strip()

    # Tentar match com padrões de compatibilidade
    vehicle_part = None
    for pattern in COMPATIBILITY_PATTERNS:
        match = re.search(pattern, text_lower)
        if match:
            vehicle_part = match.group(1).strip()
            break

    if not vehicle_part:
        return None

    # Extrair ano (4 dígitos entre 1990 e 2030)
    year_match = re.search(r"\b(19\d{2}|20[0-3]\d)\b", vehicle_part)
    year = int(year_match.group(1)) if year_match else None

    # Extrair marca
    brand = None
    for b in KNOWN_BRANDS:
        if b in vehicle_part:
            brand = BRAND_ALIASES.get(b, b)
            break

    # O que sobra (tirando marca e ano) é o modelo
    model_part = vehicle_part
    if year_match:
        model_part = model_part.replace(year_match.group(0), "")
    if brand:
        # Remover a marca original (não o alias)
        for b in KNOWN_BRANDS:
            if b in model_part:
                model_part = model_part.replace(b, "")
                break
    model = model_part.strip(" ,.-/")

    if not model and not brand:
        return None

    return {"brand": brand, "model": model or None, "year": year}


async def try_rules(
    question_text: str,
    product: Product,
    db: AsyncSession,
) -> str | None:
    """
    Tenta resolver a pergunta usando regras + banco de compatibilidade.

    Returns:
        Texto da resposta ou None se não conseguir resolver
    """
    vehicle = _extract_vehicle_info(question_text)

    if not vehicle:
        return None

    logger.info(f"Veículo extraído: {vehicle}")

    # Montar query de compatibilidade
    filters = [ProductCompatibility.product_id == product.id]

    if vehicle.get("brand"):
        filters.append(
            ProductCompatibility.brand.ilike(f"%{vehicle['brand']}%")
        )
    if vehicle.get("model"):
        filters.append(
            ProductCompatibility.model.ilike(f"%{vehicle['model']}%")
        )

    result = await db.execute(
        select(ProductCompatibility).where(and_(*filters))
    )
    compatibilities = result.scalars().all()

    if not compatibilities:
        # Sem dados de compatibilidade — não podemos afirmar nada
        # Deixar para a camada de IA
        return None

    # Verificar se o ano está no range
    year = vehicle.get("year")
    if year:
        matching = [
            c for c in compatibilities
            if c.year_from <= year <= c.year_to
        ]
    else:
        matching = compatibilities

    if matching:
        c = matching[0]
        year_range = f"{c.year_from} a {c.year_to}"
        resp = (
            f"Olá! Sim, este produto é compatível com "
            f"{c.brand.title()} {c.model.title()} {year_range}."
        )
        if c.engine:
            resp += f" Motor {c.engine}."
        if c.notes:
            resp += f" {c.notes}"
        resp += " Qualquer dúvida estamos à disposição!"
        return resp
    else:
        # Existe no banco mas o ano não bate
        c = compatibilities[0]
        return (
            f"Olá! Infelizmente este produto é compatível com "
            f"{c.brand.title()} {c.model.title()} apenas nos anos "
            f"{c.year_from} a {c.year_to}. "
            f"Se precisar de ajuda para encontrar a peça certa, estamos à disposição!"
        )
