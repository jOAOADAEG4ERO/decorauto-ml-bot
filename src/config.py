"""
Configurações centralizadas do Decorauto ML Bot.
Carrega variáveis do .env e valida campos obrigatórios.
"""

from pydantic_settings import BaseSettings
from pydantic import Field, model_validator
from functools import lru_cache


class Settings(BaseSettings):
    # --- Mercado Livre ---
    ml_app_id: str = Field(..., description="App ID do Mercado Livre")
    ml_client_secret: str = Field(..., description="Client Secret do ML")
    ml_redirect_uri: str = Field(default="http://localhost:8000/auth/callback")
    ml_seller_id: str = Field(..., description="Seller ID da conta Decorauto")

    # --- Anthropic (Claude) ---
    anthropic_api_key: str = Field(..., description="API Key da Anthropic")

    # --- Banco de Dados ---
    database_url: str = Field(
        default="postgresql+asyncpg://decorauto:decorauto@localhost:5432/decorauto_ml_bot"
    )

    @model_validator(mode="after")
    def fix_database_url(self):
        """Converte URL do Render (postgres://) para SQLAlchemy async (postgresql+asyncpg://)."""
        if self.database_url.startswith("postgres://"):
            self.database_url = self.database_url.replace(
                "postgres://", "postgresql+asyncpg://", 1
            )
        elif self.database_url.startswith("postgresql://"):
            self.database_url = self.database_url.replace(
                "postgresql://", "postgresql+asyncpg://", 1
            )
        return self

    # --- Embeddings ---
    embedding_model: str = Field(default="all-MiniLM-L6-v2")
    similarity_threshold: float = Field(
        default=0.88,
        description="Limiar de similaridade para cache semântico (0-1)"
    )

    # --- App ---
    app_env: str = Field(default="development")
    app_port: int = Field(default=8000)
    log_level: str = Field(default="info")

    # --- Webhook ---
    webhook_secret: str = Field(default="")

    # --- WhatsApp Notifications ---
    whatsapp_enabled: bool = Field(default=False, description="Ativar notificações WhatsApp")
    whatsapp_provider: str = Field(
        default="callmebot",
        description="Provedor: callmebot, evolution, z-api, webhook"
    )
    whatsapp_phone: str = Field(default="", description="Número do operador (ex: 5511999999999)")
    whatsapp_api_key: str = Field(default="", description="API key do provedor WhatsApp")
    whatsapp_api_url: str = Field(default="", description="URL base da API (para evolution/webhook)")
    whatsapp_instance: str = Field(default="", description="ID da instância (evolution/z-api)")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache()
def get_settings() -> Settings:
    return Settings()
