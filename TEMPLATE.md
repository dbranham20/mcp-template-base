# Deploy and Host SERVICE MCP on Railway

SERVICE MCP lets Claude answer questions about WHAT YOUR DATA IS. It is a self-hosted, read-only MCP server
that works with SERVICE through its official API. Independent project, not affiliated with or endorsed by
SERVICE.

## About Hosting SERVICE MCP

The template runs one small Python service with a public domain and a volume for sign-in data.

**Before you start:** you need ACCOUNT, API KEY OR DEVELOPER APP. SERVICE bills or limits API requests as
follows: COST AND LIMITS. Railway hosting is billed separately.

**Setup**

1. Deploy the template. `SETUP_SECRET` is generated for you.
2. HOW TO GET THE SERVICE CREDENTIALS.
3. In the service's Variables, add `SERVICE_API_BASE` and `SERVICE_API_KEY`, then deploy the change.
4. In Claude, add a custom connector with the URL `https://YOUR-DOMAIN/mcp`. Your domain is under
   Settings -> Networking.
5. Click Connect and enter your `SETUP_SECRET` (found in Variables).

## Common Use Cases

- QUESTION A USER WOULD ASK
- QUESTION A USER WOULD ASK
- QUESTION A USER WOULD ASK

## Dependencies for SERVICE MCP Hosting

- A SERVICE account and API access
- Claude, or another MCP client that runs on your computer and supports OAuth

### Deployment Dependencies

- [SERVICE developer portal](https://example.com)
- [Source code and full setup guide](https://github.com/OWNER/REPO)

### Implementation Details

- Read-only: no tool changes anything
- OAuth for the connector; each new connection needs your setup code
- Readings are cached to limit API requests
- Sign-in data stays on your volume; tool results go to your MCP client and its AI provider

### Why Deploy SERVICE MCP on Railway?

Railway gives your server a public HTTPS domain, a persistent volume and generated secrets in one deploy, so
you can run your own private connector without managing a machine.
