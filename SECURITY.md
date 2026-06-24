# Security Notes

## PUBLISH_TOKEN

`PUBLISH_TOKEN` is the only secret in this service. Keep it secret.

- **Never commit it.** `.env` is in `.gitignore`. Only `.env.example` (with the placeholder
  `changeme`) is committed.
- **Rotate it** if you suspect it was exposed: update the env var in Render/Railway/Fly and
  restart the service. The old token is immediately invalid.
- **Use a strong value** — generate with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
  The 32-byte URL-safe token gives 256 bits of entropy, which is plenty.
- The token is passed as an `Authorization: Bearer` header on the REST endpoint, and as an
  explicit `publish_token` argument to the MCP `publish_market_context` tool. Neither path
  logs the token value.
- For private ChatGPT connector testing, the same MCP write tool can be used with the token
  argument. Do not submit a public ChatGPT app while using token-as-argument auth; upgrade
  to OAuth first.

## Read endpoint is public by design

`GET /api/market-context/latest` requires no authentication. This is intentional — the
Cockpit UI and the MCP `get_latest_market_context` tool both read from it without credentials.

**Consequence**: everything you publish becomes publicly readable. Do NOT include:
- Personal financial positions or P&L
- Client names or account details
- Non-public information (UPSI / material non-public information)
- Any personally identifying information

The schema enforces "describe context, never recommend a trade" at the validator level,
but you are responsible for the content you publish.

## Sensitive data in context JSON

The `sources` array contains URLs and titles. These are public by definition (they point
at publicly available research). The `summary`, `notes`, and `key_levels_context` fields
are free text — apply the same "publicly readable" rule above.

## Optional: Anthropic IP allowlist

If you want to restrict the `/mcp` endpoint to Claude only, you can allowlist Anthropic's
egress IP ranges at your reverse proxy or cloud firewall. Anthropic publishes their IP
ranges at:

  https://docs.anthropic.com/en/api/ip-addresses

Example nginx rule:
```nginx
location /mcp {
    allow 160.79.104.0/23;
    # ... add other Anthropic ranges from the docs above
    deny all;
    proxy_pass http://app:8000;
}
```

This is optional hardening — the `publish_market_context` tool is already token-gated,
and `get_latest_market_context` is intentionally public.

## Upgrading auth: OAuth instead of token-as-argument

This upgrade is recommended before sharing the ChatGPT connector beyond private testing.

The current `publish_market_context` MCP tool takes `publish_token` as a plain argument.
This is a pragmatic MVP choice — it's simple to wire into Claude without an OAuth flow.

For a production-grade setup, replace this with MCP's built-in OAuth support:

1. Register an OAuth 2.0 application with your identity provider (Auth0, Clerk, etc.)
2. Configure FastMCP with `auth=OAuthProvider(...)` (see FastMCP docs)
3. Remove the `publish_token` argument from the tool — the identity comes from the
   OAuth access token on the request, not from a tool argument
4. The Claude connector will handle the OAuth flow transparently

This eliminates the risk of the token appearing in tool-call logs or Claude's context
window, and gives you per-user identity rather than a shared secret.

## Transport security

Always deploy behind HTTPS. Render, Railway, and Fly.io all terminate TLS for you
automatically. Never expose the service on plain HTTP in production — the
`Authorization: Bearer` token would be transmitted in cleartext.
