# Guia de Deploy — Decorauto ML Bot

Passo a passo completo para colocar o bot no ar.

## Passo 1: Criar conta de desenvolvedor no Mercado Livre

1. Acesse [developers.mercadolivre.com.br](https://developers.mercadolivre.com.br/)
2. Faça login com a conta da Decorauto
3. Vá em **Minhas Aplicações** → **Criar nova aplicação**
4. Preencha:
   - **Nome**: Decorauto ML Bot
   - **Descrição curta**: Automação de respostas a perguntas
   - **URL do site**: https://seu-dominio.com (ou http://localhost:8000 para testes)
   - **URI de Redirect**: https://seu-dominio.com/auth/callback
5. Após criar, anote:
   - **App ID** (número)
   - **Client Secret** (chave longa)
6. Em **Notificações**, ative:
   - **Tópico**: `questions`
   - **URL de callback**: `https://seu-dominio.com/webhooks/notifications`

## Passo 2: Obter API Key da Anthropic (Claude)

1. Acesse [console.anthropic.com](https://console.anthropic.com/)
2. Crie uma conta (se ainda não tem)
3. Vá em **API Keys** → **Create Key**
4. Copie a chave (começa com `sk-ant-...`)
5. Adicione créditos (US$5 é suficiente para meses de uso no volume atual)

## Passo 3: Configurar o servidor

### Opção A: VPS (recomendado para começar)

Servidores baratos que funcionam bem:
- **DigitalOcean**: Droplet de $6/mês (1GB RAM)
- **Hetzner**: VPS de €4/mês
- **Oracle Cloud**: sempre gratuito (tier free)

Requisitos mínimos: 1 vCPU, 1GB RAM, Ubuntu 22.04

### Instalar Docker no servidor

```bash
# Conectar ao servidor
ssh root@seu-servidor

# Instalar Docker
curl -fsSL https://get.docker.com | sh

# Instalar Docker Compose
apt install docker-compose-plugin
```

### Clonar e configurar

```bash
# Clonar repositório (ou enviar via scp)
git clone <seu-repo> /opt/decorauto-ml-bot
cd /opt/decorauto-ml-bot

# Configurar variáveis
cp .env.example .env
nano .env
# Preencher: ML_APP_ID, ML_CLIENT_SECRET, ANTHROPIC_API_KEY, etc.
```

### Subir a aplicação

```bash
docker compose up -d
```

### Verificar se está rodando

```bash
# Health check
curl http://localhost:8000/health
# Deve retornar: {"status":"ok","service":"decorauto-ml-bot"}
```

### Opção B: Railway / Render (deploy automático)

Se preferir não gerenciar servidor:
1. Crie conta no [Railway](https://railway.app) ou [Render](https://render.com)
2. Conecte seu repositório Git
3. Adicione as variáveis de ambiente
4. Deploy automático a cada push

## Passo 4: Autorizar no Mercado Livre

1. Abra no navegador: `https://seu-dominio.com/auth/login`
2. Copie a URL retornada e abra em uma nova aba
3. Autorize o app na tela do Mercado Livre
4. Você será redirecionado para o callback com a mensagem "authenticated"

## Passo 5: Popular dados de compatibilidade

### Opção 1: Dados de exemplo
```bash
docker compose exec app python -m src.database.seed
```

### Opção 2: Importar CSV com seus dados reais
1. Preencha o arquivo `data/compatibilidade_template.csv` com os dados dos seus produtos
2. Execute:
```bash
docker compose exec app python -m src.database.seed --csv /app/data/seu_arquivo.csv
```

## Passo 6: Configurar HTTPS (obrigatório para webhooks do ML)

O Mercado Livre exige HTTPS para os webhooks. Use o Caddy (mais simples que nginx):

```bash
# Instalar Caddy
apt install -y caddy

# Configurar
cat > /etc/caddy/Caddyfile << 'EOF'
seu-dominio.com {
    reverse_proxy localhost:8000
}
EOF

# Reiniciar
systemctl restart caddy
```

O Caddy cuida automaticamente do certificado SSL.

## Passo 7: Testar!

1. Abra o painel: `https://seu-dominio.com/`
2. Peça para alguém fazer uma pergunta em um dos seus anúncios
3. A pergunta deve aparecer no painel em alguns segundos
4. Revise o rascunho e clique em "Aprovar"

## Manutenção

### Ver logs
```bash
docker compose logs -f app
```

### Reiniciar
```bash
docker compose restart app
```

### Atualizar código
```bash
git pull
docker compose up -d --build
```

### Backup do banco
```bash
docker compose exec postgres pg_dump -U decorauto decorauto_ml_bot > backup_$(date +%Y%m%d).sql
```
