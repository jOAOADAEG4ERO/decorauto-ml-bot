"""
Script de seed — popular banco com dados iniciais.

Uso:
    python -m src.database.seed                    # Dados de exemplo
    python -m src.database.seed --csv dados.csv    # Importar de CSV

Formato do CSV de compatibilidade:
    ml_item_id,titulo_produto,marca,modelo,ano_de,ano_ate,motor,variante,notas
    MLB3456789012,Filtro de Óleo,Volkswagen,Gol,2014,2020,1.0,G6,
    MLB3456789012,Filtro de Óleo,Volkswagen,Fox,2010,2022,1.0,,
"""

import asyncio
import csv
import sys
import logging
from pathlib import Path

from sqlalchemy import select

from src.database.connection import AsyncSessionLocal, init_db
from src.database.models import Product, ProductCompatibility

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Dados de exemplo
# ---------------------------------------------------------------------------

SAMPLE_PRODUCTS = [
    {
        "ml_item_id": "MLB3456789012",
        "title": "Filtro De Óleo Motor - Tecfil",
        "description": "Filtro de óleo Tecfil para motores VW/GM. Alta filtragem e durabilidade.",
        "price": 32.90,
        "compatibilities": [
            {"brand": "Volkswagen", "model": "Gol", "year_from": 2008, "year_to": 2023, "engine": "1.0", "variant": "G5/G6/G7"},
            {"brand": "Volkswagen", "model": "Fox", "year_from": 2004, "year_to": 2021, "engine": "1.0"},
            {"brand": "Volkswagen", "model": "Voyage", "year_from": 2008, "year_to": 2023, "engine": "1.0/1.6"},
            {"brand": "Volkswagen", "model": "Up", "year_from": 2014, "year_to": 2023, "engine": "1.0"},
            {"brand": "Chevrolet", "model": "Onix", "year_from": 2012, "year_to": 2019, "engine": "1.0/1.4"},
            {"brand": "Chevrolet", "model": "Prisma", "year_from": 2013, "year_to": 2019, "engine": "1.0/1.4"},
        ]
    },
    {
        "ml_item_id": "MLB3456789013",
        "title": "Pastilha De Freio Dianteira - Cobreq",
        "description": "Pastilha de freio dianteira Cobreq. Sistema Teves. Jogo com 4 peças.",
        "price": 89.90,
        "compatibilities": [
            {"brand": "Volkswagen", "model": "Gol", "year_from": 2014, "year_to": 2023, "engine": "1.0/1.6", "variant": "G6/G7"},
            {"brand": "Volkswagen", "model": "Saveiro", "year_from": 2014, "year_to": 2023, "engine": "1.6"},
            {"brand": "Volkswagen", "model": "Voyage", "year_from": 2014, "year_to": 2023, "engine": "1.0/1.6"},
            {"brand": "Fiat", "model": "Argo", "year_from": 2017, "year_to": 2023, "engine": "1.0/1.3"},
            {"brand": "Fiat", "model": "Cronos", "year_from": 2018, "year_to": 2023, "engine": "1.3"},
        ]
    },
    {
        "ml_item_id": "MLB3456789014",
        "title": "Amortecedor Traseiro - Cofap",
        "description": "Amortecedor traseiro Cofap Turbogas. Unitário.",
        "price": 189.90,
        "compatibilities": [
            {"brand": "Fiat", "model": "Palio", "year_from": 2012, "year_to": 2017, "engine": "1.0/1.4/1.6"},
            {"brand": "Fiat", "model": "Grand Siena", "year_from": 2012, "year_to": 2021, "engine": "1.4/1.6"},
            {"brand": "Fiat", "model": "Siena", "year_from": 2008, "year_to": 2012, "engine": "1.0/1.4"},
        ]
    },
    {
        "ml_item_id": "MLB3456789015",
        "title": "Kit Correia Dentada + Tensor - Gates",
        "description": "Kit completo de correia dentada Gates com tensor. Motor EA111.",
        "price": 249.90,
        "compatibilities": [
            {"brand": "Volkswagen", "model": "Gol", "year_from": 2008, "year_to": 2016, "engine": "1.0 8v", "variant": "G5/G6", "notes": "Motor EA111"},
            {"brand": "Volkswagen", "model": "Fox", "year_from": 2004, "year_to": 2014, "engine": "1.0 8v", "notes": "Motor EA111"},
            {"brand": "Volkswagen", "model": "Polo", "year_from": 2002, "year_to": 2014, "engine": "1.6 8v", "notes": "Motor EA111"},
        ]
    },
]


async def seed_sample_data():
    """Popular o banco com dados de exemplo."""
    await init_db()

    async with AsyncSessionLocal() as session:
        for prod_data in SAMPLE_PRODUCTS:
            # Verificar se já existe
            result = await session.execute(
                select(Product).where(Product.ml_item_id == prod_data["ml_item_id"])
            )
            if result.scalar_one_or_none():
                logger.info(f"Produto {prod_data['ml_item_id']} já existe, pulando")
                continue

            product = Product(
                ml_item_id=prod_data["ml_item_id"],
                title=prod_data["title"],
                description=prod_data["description"],
                price=prod_data["price"],
            )
            session.add(product)
            await session.flush()

            for compat in prod_data["compatibilities"]:
                session.add(ProductCompatibility(
                    product_id=product.id,
                    brand=compat["brand"],
                    model=compat["model"],
                    year_from=compat["year_from"],
                    year_to=compat["year_to"],
                    engine=compat.get("engine", ""),
                    variant=compat.get("variant", ""),
                    notes=compat.get("notes", ""),
                ))

            logger.info(f"Produto {prod_data['ml_item_id']} criado com {len(prod_data['compatibilities'])} compatibilidades")

        await session.commit()
        logger.info("Seed concluído!")


async def seed_from_csv(csv_path: str):
    """
    Importar dados de compatibilidade a partir de CSV.

    Formato esperado:
    ml_item_id,titulo_produto,marca,modelo,ano_de,ano_ate,motor,variante,notas
    """
    await init_db()
    path = Path(csv_path)

    if not path.exists():
        logger.error(f"Arquivo não encontrado: {csv_path}")
        return

    async with AsyncSessionLocal() as session:
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            products_cache = {}  # ml_item_id -> Product
            count = 0

            for row in reader:
                ml_item_id = row["ml_item_id"].strip()

                # Buscar ou criar produto
                if ml_item_id not in products_cache:
                    result = await session.execute(
                        select(Product).where(Product.ml_item_id == ml_item_id)
                    )
                    product = result.scalar_one_or_none()

                    if not product:
                        product = Product(
                            ml_item_id=ml_item_id,
                            title=row.get("titulo_produto", "").strip(),
                            price=0,
                        )
                        session.add(product)
                        await session.flush()

                    products_cache[ml_item_id] = product

                product = products_cache[ml_item_id]

                # Criar compatibilidade
                session.add(ProductCompatibility(
                    product_id=product.id,
                    brand=row.get("marca", "").strip(),
                    model=row.get("modelo", "").strip(),
                    year_from=int(row.get("ano_de", 2020)),
                    year_to=int(row.get("ano_ate", 2024)),
                    engine=row.get("motor", "").strip(),
                    variant=row.get("variante", "").strip(),
                    notes=row.get("notas", "").strip(),
                ))
                count += 1

        await session.commit()
        logger.info(f"Importadas {count} compatibilidades de {csv_path}")


if __name__ == "__main__":
    if "--csv" in sys.argv:
        idx = sys.argv.index("--csv")
        csv_path = sys.argv[idx + 1]
        asyncio.run(seed_from_csv(csv_path))
    else:
        asyncio.run(seed_sample_data())
