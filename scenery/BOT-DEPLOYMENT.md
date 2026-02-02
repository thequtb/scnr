# Scenery Bot Deployment Guide

The Scenery Telegram bot is now containerized and runs as part of the VyzorPhoenix pod.

## Architecture

```
vyzor-phoenix-dev pod
├── postgres (database)
├── app (Phoenix web app)
├── scenery (FastAPI service on :8000)
└── scenery-bot (Telegram bot) ← NEW!
```

## Configuration

### 1. Secrets Setup

Bot credentials are stored in Kubernetes secrets:

```bash
# Secrets are in k8s/secrets.yaml (gitignored)
# Template: k8s/secrets.yaml.example
```

Required secrets:
- `OPENAI_API_KEY` - OpenAI API key for embeddings and chat
- `TELEGRAM_BOT_TOKEN` - Bot token from @BotFather

### 2. Environment Variables

The bot container gets:
- `DB_URL` - PostgreSQL connection (shares with Phoenix)
- `OPENAI_API_KEY` - From secrets
- `TELEGRAM_BOT_TOKEN` - From secrets

## Deployment

### Quick Deploy

```bash
# Deploy everything (includes bot)
./scripts/deploy-all.sh dev
```

The script will:
1. Build the scenery image
2. Apply secrets from `k8s/secrets.yaml`
3. Deploy the pod with all containers including bot

### Manual Deployment

```bash
# 1. Build scenery image
podman build -t localhost/vyzor-scenery:dev -f scenery/Containerfile scenery/

# 2. Apply secrets
podman play kube k8s/secrets.yaml

# 3. Deploy pod
podman play kube --replace k8s/vyzor-phoenix-dev.yaml
```

## Verification

### Check Bot Status

```bash
# Check if bot container is running
podman ps | grep scenery-bot

# View bot logs
podman logs -f vyzor-phoenix-dev-scenery-bot

# Check health
podman pod ps | grep vyzor-phoenix-dev
```

### Expected Log Output

When running correctly, you should see:
```
INFO - Connecting to MCP server...
INFO - MCP server connected!
INFO - Initializing agent...
INFO - Agent ready!
INFO - Starting Telegram bot...
Scenery Telegram bot is running! Press Ctrl+C to stop.
```

## Troubleshooting

### Bot Not Starting

1. **Check secrets are applied:**
   ```bash
   podman secret ls | grep vyzor-phoenix-secrets
   ```

2. **Verify token is set:**
   ```bash
   podman logs vyzor-phoenix-dev-scenery-bot | grep -i token
   ```
   
   If you see "TELEGRAM_BOT_TOKEN not set", the secret isn't being read correctly.

3. **Check bot token validity:**
   Test your token with curl:
   ```bash
   curl https://api.telegram.org/bot<YOUR_TOKEN>/getMe
   ```

### Bot Crashes or Restarts

```bash
# View recent logs
podman logs --tail 100 vyzor-phoenix-dev-scenery-bot

# Common issues:
# - Invalid bot token → Check k8s/secrets.yaml
# - MCP server connection failed → Check database connectivity
# - OpenAI API error → Verify OPENAI_API_KEY
```

### Database Connection Issues

The bot shares the database with Phoenix:
```bash
# Test database connectivity from bot container
podman exec vyzor-phoenix-dev-scenery-bot \
  python -c "from scenery.config import get_settings; print(get_settings().db_url)"
```

### Update Bot Token

1. Edit `k8s/secrets.yaml`
2. Re-apply secrets:
   ```bash
   podman play kube --replace k8s/secrets.yaml
   ```
3. Restart pod:
   ```bash
   podman pod restart vyzor-phoenix-dev
   ```

## Resource Limits

The bot container has:
- **Memory:** 256Mi (half of API service)
- **CPU:** 250m (quarter core)

To adjust, edit `k8s/vyzor-phoenix-dev.yaml`:
```yaml
- name: scenery-bot
  resources:
    limits:
      memory: "512Mi"  # increase if needed
      cpu: "500m"
```

## Bot Commands

Once running, users can interact via Telegram:

- `/start` - Start conversation
- `/clear` - Reset conversation
- `/cart` - View selections
- `/help` - Show help
- Text messages - Natural conversation
- Voice messages - Auto-transcribed

## Development

### Local Testing (without container)

```bash
cd scenery

# Load environment
source .env  # or export variables manually

# Run bot
uv run scenery-bot
```

### Viewing Bot Activity

```bash
# Follow bot logs in real-time
podman logs -f vyzor-phoenix-dev-scenery-bot

# Filter for specific events
podman logs vyzor-phoenix-dev-scenery-bot | grep "chat"
podman logs vyzor-phoenix-dev-scenery-bot | grep "ERROR"
```

### Rebuild and Redeploy

```bash
# Rebuild scenery image (includes bot)
podman build -t localhost/vyzor-scenery:dev -f scenery/Containerfile scenery/

# Restart just the bot container
podman restart vyzor-phoenix-dev-scenery-bot
```

## Security Notes

- Bot token and API keys are stored in secrets (not in git)
- Bot runs as non-root user `app` (UID 1000)
- Shares network namespace with other containers in pod
- No external ports exposed (bot polls Telegram API)

## Integration with Phoenix

The bot uses the same database as Phoenix:
- Reads products from `products` table
- Creates orders in `orders` and `order_items` tables
- Uses vector embeddings from `products.embedding`

Phoenix can track bot-created orders by checking the order source or metadata.
