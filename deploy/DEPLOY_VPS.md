# Deploy on Oracle A1 Flex (Always Free) — no Docker

Your A1 Flex has 4 ARM64 cores and 24 GB RAM. The app uses ~100 MB at idle.
This guide runs uvicorn directly under systemd — no Docker, no overhead.

Assumes Ubuntu 22.04 (default Oracle image). Takes about 20 minutes.

---

## 1. SSH into your VPS

```bash
ssh ubuntu@<YOUR_VPS_IP>
```

---

## 2. Install system deps (one-time)

```bash
sudo apt update && sudo apt install -y nginx certbot python3-certbot-nginx git
```

---

## 3. Install uv (Python version manager + package installer)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env        # add uv to PATH for this session
```

To make it permanent:
```bash
echo 'source $HOME/.local/bin/env' >> ~/.bashrc
```

---

## 4. Clone your repo

```bash
git clone https://github.com/arpit-iima-codes/nifty-market-context.git
cd nifty-market-context
```

---

## 5. Create the .env file

```bash
cp .env.example .env
nano .env
```

Set these values:
```
PUBLISH_TOKEN=<generate a strong token — see below>
DATA_DIR=/home/ubuntu/nifty-market-context/data
PORT=8000
```

**Generate a strong token:**
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```
Copy the output and paste it as PUBLISH_TOKEN. Save this value — you'll need it
when Claude calls publish_market_context.

---

## 6. Install Python 3.11 + project dependencies

```bash
uv python install 3.11
uv sync
```

uv creates a `.venv` inside the project and installs everything listed in
pyproject.toml. This takes about 60 seconds on first run.

---

## 7. Create the data directory

```bash
mkdir -p data
```

---

## 8. Test the app manually first

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open a second terminal and check:
```bash
curl http://127.0.0.1:8000/health
# {"status":"ok"}
```

Press Ctrl+C to stop — we'll use systemd next.

---

## 9. Create a systemd service

This keeps the app running permanently and restarts it automatically after crashes or reboots.

```bash
sudo nano /etc/systemd/system/nifty-market-context.service
```

Paste this (replace `/home/ubuntu` if your username is different):
```ini
[Unit]
Description=NIFTY Market Context API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/nifty-market-context
EnvironmentFile=/home/ubuntu/nifty-market-context/.env
ExecStart=/home/ubuntu/.local/bin/uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable nifty-market-context
sudo systemctl start nifty-market-context
sudo systemctl status nifty-market-context   # should show "active (running)"
```

---

## 10. Point a domain at your VPS

You need a domain name to get a free TLS certificate.

**If you have a domain:**
Add an A record pointing to your VPS IP:
```
your-domain.com   A   <YOUR_VPS_IP>
```

**If you don't have a domain (free option):**
Use [nip.io](https://nip.io) — it's a wildcard DNS service.
Your domain becomes: `<YOUR_VPS_IP>.nip.io`
Example: if your IP is `129.153.45.67` → your domain is `129.153.45.67.nip.io`

---

## 11. Configure nginx

```bash
sudo nano /etc/nginx/sites-available/nifty-market-context
```

Paste (replace `your-domain.com` with your actual domain or nip.io address):
```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable it:
```bash
sudo ln -s /etc/nginx/sites-available/nifty-market-context /etc/nginx/sites-enabled/
sudo nginx -t          # should say "test is successful"
sudo systemctl reload nginx
```

---

## 12. Get a free TLS certificate

```bash
sudo certbot --nginx -d your-domain.com
```

Follow the prompts — enter your email, agree to terms. Certbot:
- Gets a Let's Encrypt certificate (free, valid 90 days, auto-renewed)
- Edits your nginx config to add HTTPS
- Sets up a cron job to auto-renew

After this your app is live at `https://your-domain.com`.

---

## 13. Open Oracle firewall ports

Oracle VPS has TWO firewalls — the cloud console one AND the OS-level one.
Both need to allow ports 80 and 443.

**Oracle Cloud Console:**
Go to your instance → VCN → Security Lists → Ingress Rules → Add:
- Port 80 (HTTP) from `0.0.0.0/0`
- Port 443 (HTTPS) from `0.0.0.0/0`

**OS firewall (Ubuntu):**
```bash
sudo iptables -I INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 443 -j ACCEPT
sudo iptables-save | sudo tee /etc/iptables/rules.v4
```

---

## 14. Verify the full stack

```bash
# Health
curl https://your-domain.com/health
# {"status":"ok"}

# Cockpit
# Open https://your-domain.com/ in your browser — should show "No context published yet."
```

---

## Your final URLs

| Endpoint | URL |
|---|---|
| Cockpit | `https://your-domain.com/` |
| REST read | `https://your-domain.com/api/market-context/latest` |
| REST publish | `https://your-domain.com/api/market-context/update` |
| **MCP (paste into Claude)** | `https://your-domain.com/mcp` |

---

## Updating the app after a code change

```bash
cd /home/ubuntu/nifty-market-context
git pull
uv sync                                          # only needed if pyproject.toml changed
sudo systemctl restart nifty-market-context
sudo systemctl status nifty-market-context
```

---

## Useful commands

```bash
# View live logs
sudo journalctl -u nifty-market-context -f

# Restart the app
sudo systemctl restart nifty-market-context

# Check nginx errors
sudo nginx -t
sudo tail -f /var/log/nginx/error.log

# Check what's listening on port 8000
ss -tlnp | grep 8000
```

---

## Resource usage (for reference)

| Component | RAM |
|---|---|
| nginx | ~5 MB |
| uvicorn + FastAPI app | ~100 MB |
| **Total** | **~105 MB** |

Your A1 Flex has 24 GB. You are using less than 0.5% of it.
