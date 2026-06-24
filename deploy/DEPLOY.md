# Deploying NIFTY Market Context to Render

Render is the recommended platform for this project — it has a free-tier web service,
first-class Docker support, and a persistent disk you can attach in the UI with no CLI
required. A full deploy takes about 10 minutes.

---

## Why Render?

| | Render | Railway | Fly.io |
|---|---|---|---|
| Persistent disk | Yes (paid, $0.25/GB/mo) | No native disk — need external DB | Yes (volumes) |
| Docker support | Native | Native | Native |
| Free tier | Yes (spins down after 15 min idle) | $5 credit/mo | 3 shared VMs free |
| CLI required | No | No | Yes |
| Verdict | **Least friction** | Fine but no disk | More powerful, more setup |

For persistent storage on the **free tier**: use [Upstash Redis](https://upstash.com) (free
256 MB) + set `REDIS_URL` — then no disk attachment is needed at all.

---

## Option A — Persistent Disk (paid, ~$0.25/GB/mo)

### 1. Push your code to GitHub

```bash
# In the project root
git remote add origin https://github.com/<you>/nifty-market-context.git
git push -u origin master
```

### 2. Create a Render Web Service

1. Go to https://dashboard.render.com → **New +** → **Web Service**
2. Connect your GitHub repo (`nifty-market-context`)
3. Fill in:
   - **Name**: `nifty-market-context` (or whatever you like)
   - **Region**: Singapore (closest to India) or Frankfurt
   - **Branch**: `master`
   - **Runtime**: **Docker** (Render auto-detects `Dockerfile`)
   - **Instance type**: Free (or Starter $7/mo for no spin-down)
4. Click **Advanced** → expand **Environment Variables**, add:

   | Key | Value |
   |---|---|
   | `PUBLISH_TOKEN` | *(generate one — see below)* |
   | `DATA_DIR` | `/data` |
   | `PORT` | `10000` ← Render uses 10000 by default; our CMD reads `$PORT` |

5. Click **Create Web Service** — first build takes ~3 minutes.

### 3. Attach a Persistent Disk

1. On your service page → **Disks** tab → **Add Disk**
2. Fill in:
   - **Name**: `market-context-data`
   - **Mount Path**: `/data`
   - **Size**: 1 GB (minimum, more than enough)
3. Click **Save** — Render redeploys automatically.

Your `DATA_DIR=/data` now points at a volume that survives redeploys.

### 4. Get your public URL

Render shows it at the top of the service page:
```
https://nifty-market-context.onrender.com
```

Your MCP endpoint:
```
https://nifty-market-context.onrender.com/mcp
```

---

## Option B — Upstash Redis (free tier, no disk needed)

Use this on Render's **free web service** tier to avoid the disk cost.

1. Sign up at https://upstash.com → **Create Database** → choose **Redis**
   - Region: `ap-south-1` (Mumbai) for lowest latency
   - Type: Regional
2. Copy the **Redis URL** (looks like `rediss://default:xxx@xxx.upstash.io:6379`)
3. In Render, add env var:

   | Key | Value |
   |---|---|
   | `REDIS_URL` | `rediss://default:xxx@xxx.upstash.io:6379` |
   | `PUBLISH_TOKEN` | *(generate one)* |
   | `PORT` | `10000` |

   Leave `DATA_DIR` unset — the app falls back to Redis automatically when `REDIS_URL` is set.

4. In `Dockerfile`, `redis` is already installed. No other changes needed.

---

## Generating a strong PUBLISH_TOKEN

Run this locally — do NOT use "changeme" in production:

```bash
# Python
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Or PowerShell
[Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Max 256 }))
```

Copy the output and paste it as `PUBLISH_TOKEN` in Render's environment variables panel.
Store the same value in your local `.env` for connector testing.

---

## Verifying the deployed app

### Health check
```bash
curl https://nifty-market-context.onrender.com/health
# {"status":"ok"}
```

### Publish via REST
```bash
# Save example payload to file first
python -c "import json; from app.schema import example_payload; \
  open('payload.json','w').write(json.dumps(example_payload()))"

curl -X POST https://nifty-market-context.onrender.com/api/market-context/update \
  -H "Authorization: Bearer <YOUR_PUBLISH_TOKEN>" \
  -H "Content-Type: application/json" \
  --data-binary "@payload.json"
# {"status":"published","generated_at_ist":"..."}
```

### Read via REST
```bash
curl https://nifty-market-context.onrender.com/api/market-context/latest
```

### MCP Inspector against deployed endpoint
```bash
npx -y @modelcontextprotocol/inspector https://nifty-market-context.onrender.com/mcp
```
Select transport **Streamable HTTP** when prompted.

### Cockpit
Open in browser: `https://nifty-market-context.onrender.com/`

---

## Wiring the MCP endpoint into Claude or ChatGPT

In Claude's MCP connector settings (claude.ai → Settings → Integrations → Add MCP Server):

```
Name:      NIFTY Market Context
URL:       https://nifty-market-context.onrender.com/mcp
Transport: Streamable HTTP
```

Claude can then call `get_latest_market_context` directly, and call
`publish_market_context` (with your approval) to update the live context.

For ChatGPT, use the same `/mcp` endpoint as a private MCP connector in developer mode.
See `deploy/CHATGPT_CONNECTOR.md` for the exact setup flow and scheduled-task prompt.

---

## Render free-tier caveat

Free web services **spin down after 15 minutes of inactivity** and take ~30 seconds to
wake on the next request. For a personal tool this is acceptable. Upgrade to the
**Starter** plan ($7/mo) to keep it always-on.
