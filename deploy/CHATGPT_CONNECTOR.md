# ChatGPT MCP Connector Setup

This project already exposes a FastMCP Streamable HTTP endpoint at:

```text
https://your-domain.com/mcp
```

Use this guide after the app is deployed over HTTPS. Stop after the connector is created in ChatGPT, then test it from a new ChatGPT conversation.

## What This Enables

- ChatGPT can read the latest published NIFTY market context.
- ChatGPT can fetch the JSON schema before drafting a payload.
- ChatGPT can publish a generated payload to the Decision Cockpit.
- ChatGPT Tasks can run the workflow automatically if the task prompt explicitly approves automatic publishing.

## Repo-Side Checklist

1. Deploy this app to a public HTTPS URL.
2. Confirm health:

```bash
curl https://your-domain.com/health
```

Expected:

```json
{"status":"ok"}
```

3. Confirm the MCP endpoint is reachable:

```bash
npx -y @modelcontextprotocol/inspector https://your-domain.com/mcp
```

Use Streamable HTTP transport when prompted. The advertised tools should be:

- `get_latest_market_context`
- `get_market_context_schema`
- `publish_market_context`

4. Keep `PUBLISH_TOKEN` available. The current private-connector MVP still requires this token as the `publish_token` tool argument for writes.

## Current Auth Model

The read tools are public by design. The write tool is protected by `PUBLISH_TOKEN`.

For a private connector, this is enough to start testing. For a shared or public app, replace token-as-argument with OAuth 2.1 / MCP authorization so ChatGPT attaches an access token to MCP requests and the server validates it before writes.

Do not submit this as a public ChatGPT app while it still uses `publish_token` as a tool argument.

## Suggested ChatGPT Project Instructions

Create a ChatGPT Project named:

```text
NIFTY Context Publisher
```

Use these project instructions:

```text
You are my NIFTY Market Context drafting and publishing assistant.

Use the NIFTY Market Context connector when it is available.

Daily workflow:
1. Fetch the latest published market context.
2. Fetch the market context schema.
3. Generate a fresh NIFTY market-context payload that conforms to the schema.
4. Do not give trade recommendations. Describe market context only.
5. Use India time.
6. If publishing is requested or this chat was started by my pre-approved automatic publishing task, publish the payload with publish_market_context.

Automatic publishing is allowed only when the scheduled task prompt explicitly says it is approved. Otherwise, show me the final payload first and wait for the word Publish.
```

## Suggested ChatGPT Task Prompt

Use this for a weekday automatic publishing task:

```text
Every weekday at 8:45 AM IST, generate and publish today's NIFTY Market Context automatically.

This workflow is pre-approved for automatic publishing.

Use the NIFTY Market Context connector if available.

Steps:
1. Fetch the latest published market context.
2. Fetch the market context schema.
3. Generate today's context in the required schema.
4. Validate that the payload is schema-compatible.
5. Publish it using publish_market_context.
6. Send me a concise summary of what was published.

Do not ask for confirmation unless the connector is unavailable, the schema cannot be fetched, the payload is invalid, or the source data is too stale to create a reasonable context.
Do not give trade recommendations.
```

## Create The Connector In ChatGPT

When the deployed `/mcp` URL is ready:

1. Open ChatGPT.
2. Go to Settings -> Apps & Connectors -> Advanced settings.
3. Enable developer mode if your account or workspace allows it.
4. Go to Settings -> Connectors -> Create.
5. Fill in:

```text
Connector name: NIFTY Market Context
Description: Reads and publishes the live NIFTY market-context document for the Decision Cockpit.
Connector URL: https://your-domain.com/mcp
```

6. Click Create.

Stop here. After ChatGPT shows the connector and its tools, test from a new conversation or create the scheduled task.

## First Test Prompts

Use a new ChatGPT conversation and add the connector from the composer.

```text
Use the NIFTY Market Context connector to fetch the latest published context.
```

```text
Use the NIFTY Market Context connector to fetch the market context schema.
```

```text
Prepare a valid NIFTY market-context payload using the schema, but do not publish it.
```

For a write test:

```text
Publish this exact payload using publish_market_context. The publish_token is <YOUR_PUBLISH_TOKEN>.
```

After the write test, open:

```text
https://your-domain.com/
```

The Decision Cockpit should show the updated context.
