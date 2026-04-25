# Decorauto ML Bot

Automação inteligente de respostas a perguntas do Mercado Livre para a loja Decorauto.

## Arquitetura

O sistema usa **3 camadas de resolução** para manter o custo fixo mesmo escalando de 20 para 200+ perguntas/dia:

| Camada | Método | % Resolvido | Custo |
|--------|--------|-------------|-------|
| 1 | Cache Semântico (embeddings) | ~60% | R$0 |
| 2 | Regras + BD de Compatibilidade | ~25% | R$0 |
| 3 | Claude Haiku (IA) | ~15% | ~R$120/mês |

## Setup Rápido

### 1. Pré-requisitos

- Docker e Docker Compose
- Conta de desenvolvedor no Mercado Livre ([criar aqui](https://developers.mercadolivre.com.br/))
- API Key da Anthropic ([criar aqui](https://console.anthropic.com/))

### 2. Configurar

```bash
cp .env.example .env
# Editar .env com suas credenciais
```

### 3. Rodar

```bash
docker compose up -d
```

A API estará disponível em `http://localhost:8000`.

### 4. Autorizar no Mercado Livre

Acessar `http://localhost:8000/auth/login` e seguir o fluxo OAuth2.

### 5. Configurar Webhook no ML

No painel de desenvolvedor do ML, cadastrar o webhook:
- URL: `https://seu-dominio.com/webhooks/notifications`
- Tópico: `questions`

## Endpoints Principais

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/health` | GET | Health check |
| `/auth/login` | GET | Iniciar autenticação ML |
| `/webhooks/notifications` | POST | Recebe notificações do ML |
| `/panel/questions` | GET | Lista perguntas pendentes |
| `/panel/questions/{id}/approve` | POST | Aprova e envia resposta |
| `/panel/questions/{id}/reject` | POST | Rejeita rascunho |
| `/panel/dashboard` | GET | Métricas do dia |

## Estrutura do Projeto

```
decorauto-ml-bot/
├── src/
│   ├── main.py                 # Entry point FastAPI
│   ├── config.py               # Configurações (.env)
│   ├── database/
│   │   ├── connection.py       # Conexão PostgreSQL async
│   │   └── models.py           # Modelos (questions, cache, etc.)
│   ├── mercadolivre/
│   │   ├── auth.py             # OAuth2
│   │   ├── api.py              # Cliente da API do ML
│   │   └── webhooks.py         # Handler de webhooks
│   ├── resolver/
│   │   ├── pipeline.py         # Orquestrador das 3 camadas
│   │   ├── cache_layer.py      # Camada 1: Cache semântico
│   │   ├── rules_layer.py      # Camada 2: Regras + BD
│   │   └── ai_layer.py         # Camada 3: Claude Haiku
│   ├── embeddings/
│   │   └── similarity.py       # Motor de embeddings local
│   └── panel/
│       └── routes.py           # API do painel do operador
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── .env.example
```
