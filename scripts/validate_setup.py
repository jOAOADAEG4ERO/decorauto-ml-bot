"""
Script de validação — testa se tudo está configurado corretamente.

Uso:
    python scripts/validate_setup.py

Verifica:
1. Variáveis de ambiente
2. Conexão com banco de dados
3. Conexão com API do Mercado Livre
4. Conexão com API da Anthropic
5. Modelo de embeddings
"""

import asyncio
import sys
import os

# Adicionar raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def print_step(num, title):
    print(f"\n{'='*60}")
    print(f"  Passo {num}: {title}")
    print(f"{'='*60}")


def ok(msg):
    print(f"  ✓ {msg}")


def fail(msg):
    print(f"  ✗ {msg}")


def warn(msg):
    print(f"  ! {msg}")


async def main():
    print("\n" + "="*60)
    print("  DECORAUTO ML BOT — Validação de Setup")
    print("="*60)

    errors = []

    # -----------------------------------------------------------------
    # 1. Variáveis de ambiente
    # -----------------------------------------------------------------
    print_step(1, "Variáveis de ambiente")

    required_vars = {
        "ML_APP_ID": "App ID do Mercado Livre",
        "ML_CLIENT_SECRET": "Client Secret do Mercado Livre",
        "ML_SELLER_ID": "Seller ID da conta Decorauto",
        "ANTHROPIC_API_KEY": "API Key da Anthropic",
    }

    try:
        from src.config import get_settings
        settings = get_settings()

        for var, desc in required_vars.items():
            val = getattr(settings, var.lower(), None)
            if val and val not in ("seu_app_id", "seu_client_secret", "seu_seller_id", "sk-ant-..."):
                masked = val[:4] + "..." + val[-4:] if len(val) > 10 else "****"
                ok(f"{desc}: {masked}")
            else:
                fail(f"{desc}: NÃO CONFIGURADO")
                errors.append(f"Configure {var} no .env")

    except Exception as e:
        fail(f"Erro ao carregar configurações: {e}")
        errors.append("Verifique o arquivo .env")

    # -----------------------------------------------------------------
    # 2. Banco de dados
    # -----------------------------------------------------------------
    print_step(2, "Banco de dados")

    try:
        from src.database.connection import engine
        from sqlalchemy import text

        async with engine.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            ok(f"PostgreSQL conectado ({settings.database_url.split('@')[1] if '@' in settings.database_url else 'local'})")

            # Verificar se as tabelas existem
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'public'"
            ))
            count = result.scalar()
            if count > 0:
                ok(f"{count} tabelas encontradas")
            else:
                warn("Nenhuma tabela encontrada — execute o app para criar automaticamente")

    except Exception as e:
        fail(f"Erro de conexão com o banco: {e}")
        errors.append("Verifique se o PostgreSQL está rodando e o DATABASE_URL está correto")

    # -----------------------------------------------------------------
    # 3. API do Mercado Livre
    # -----------------------------------------------------------------
    print_step(3, "API do Mercado Livre")

    try:
        import httpx

        async with httpx.AsyncClient() as client:
            # Testar endpoint público (sem auth)
            resp = await client.get("https://api.mercadolibre.com/sites/MLB")
            if resp.status_code == 200:
                data = resp.json()
                ok(f"API ML acessível (site: {data.get('name', 'MLB')})")
            else:
                fail(f"API ML retornou status {resp.status_code}")
                errors.append("Verifique a conectividade com a internet")

            # Testar se o seller existe
            if hasattr(settings, 'ml_seller_id') and settings.ml_seller_id not in ("seu_seller_id", ""):
                resp = await client.get(f"https://api.mercadolibre.com/users/{settings.ml_seller_id}")
                if resp.status_code == 200:
                    user_data = resp.json()
                    ok(f"Seller encontrado: {user_data.get('nickname', 'N/A')}")
                else:
                    warn(f"Seller ID {settings.ml_seller_id} não encontrado (pode precisar de auth)")
            else:
                warn("ML_SELLER_ID não configurado — pule para após autenticação")

    except Exception as e:
        fail(f"Erro ao acessar API do ML: {e}")
        errors.append("Verifique a conexão com a internet")

    # -----------------------------------------------------------------
    # 4. API da Anthropic
    # -----------------------------------------------------------------
    print_step(4, "API da Anthropic (Claude)")

    try:
        import anthropic

        if settings.anthropic_api_key and settings.anthropic_api_key != "sk-ant-...":
            client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
            response = await client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=20,
                messages=[{"role": "user", "content": "Responda apenas: OK"}],
            )
            if response.content:
                ok(f"Claude Haiku respondeu: \"{response.content[0].text.strip()}\"")
                ok(f"Tokens usados: {response.usage.input_tokens} in / {response.usage.output_tokens} out")
            else:
                fail("Claude não retornou resposta")
        else:
            warn("ANTHROPIC_API_KEY não configurado")

    except anthropic.AuthenticationError:
        fail("API Key da Anthropic inválida")
        errors.append("Verifique sua ANTHROPIC_API_KEY")
    except Exception as e:
        fail(f"Erro ao chamar Claude: {e}")
        errors.append("Verifique a ANTHROPIC_API_KEY e sua conexão")

    # -----------------------------------------------------------------
    # 5. Modelo de embeddings
    # -----------------------------------------------------------------
    print_step(5, "Modelo de embeddings")

    try:
        from src.embeddings.similarity import generate_embedding

        emb = generate_embedding("teste de embedding")
        ok(f"Modelo carregado — vetor com {len(emb)} dimensões")

        # Teste rápido de similaridade
        from src.embeddings.similarity import cosine_similarity
        emb1 = generate_embedding("serve no gol 2018?")
        emb2 = generate_embedding("funciona no gol g6 2018?")
        emb3 = generate_embedding("qual a garantia?")

        sim_similar = cosine_similarity(emb1, emb2)
        sim_different = cosine_similarity(emb1, emb3)

        ok(f"Similaridade (perguntas parecidas): {sim_similar:.3f}")
        ok(f"Similaridade (perguntas diferentes): {sim_different:.3f}")

        if sim_similar > sim_different:
            ok("Cache semântico funcionando corretamente!")
        else:
            warn("Scores de similaridade inesperados — pode impactar o cache")

    except Exception as e:
        fail(f"Erro com embeddings: {e}")
        errors.append("Verifique a instalação do sentence-transformers")

    # -----------------------------------------------------------------
    # Resultado
    # -----------------------------------------------------------------
    print(f"\n{'='*60}")
    if errors:
        print(f"  RESULTADO: {len(errors)} problema(s) encontrado(s)")
        print(f"{'='*60}")
        for i, err in enumerate(errors, 1):
            print(f"  {i}. {err}")
    else:
        print("  RESULTADO: Tudo configurado corretamente!")
        print(f"{'='*60}")
        print("  Próximo passo: acesse http://localhost:8000/auth/login")
        print("  para autorizar o app no Mercado Livre.")

    print()


if __name__ == "__main__":
    asyncio.run(main())
