# Standards for this repository

This is a read-only MCP server deployed on Railway and used from Claude. It holds credentials for a
personal account, so **security rules here are requirements, not suggestions.** If a request conflicts
with them, stop and say so instead of working around them.

## Before you say a change is done

Run all of these and fix every failure. Don't silence a check to make it pass.

```
pip install -r requirements-dev.txt
ruff check .          # lint + Bandit security rules
ruff format --check . # formatting (run `ruff format .` to fix)
mypy                  # strict type check
python -m pytest      # tests; fails below 90% coverage
pip-audit -r requirements-dev.txt
```

CI also runs Semgrep and gitleaks. A change is done only when CI is green.

## Never

- Weaken, skip, delete or loosen a test in `tests/test_oauth.py`, `tests/test_tools.py` or
  `tests/test_limits.py`, or lower the coverage threshold. If one fails, the code is wrong.
- Add `# noqa`, `# type: ignore`, `# nosemgrep` or `# gitleaks:allow` without a comment on the same line
  saying why it is safe. Never use them to hide a security finding.
- Add a tool that changes anything: no writes, deletes, sends, purchases, commands, or calls that wake or
  move a device. Tools read data and nothing else.
- Remove or bypass the setup-code check in `auth.py`, or make any route other than `/health`,
  `/connect` and the OAuth endpoints reachable without a token.
- Allow new OAuth redirect addresses in `oauth.redirect_allowed`.
- Store tokens or secrets in plain text. OAuth tokens are stored only as SHA-256 hashes.
- Put secrets, API keys, tokens, full URLs with query strings, or raw response bodies in log lines, error
  messages, tool results or exceptions.
- Commit secrets, `.env` files or anything under `.data/`. Use Railway variables; document new ones in
  `.env.example` with an empty value.
- Use `eval`, `exec`, `pickle`, `subprocess` with `shell=True`, `yaml.load` without `SafeLoader`, or
  `verify=False` on requests.
- Remove `limits.BodyLimit` or raise its limit: every route but `/mcp` takes only a small form or JSON body.
- Turn on access logs or INFO logging for uvicorn or the MCP library: request paths carry one-time codes.
- Add a dependency without a reason. Prefer the standard library and what's already in `requirements.txt`.

## Always

### Tools (`server.py`)
- `async def`, decorated with `@mcp.tool(annotations=READ_ONLY)`. `tests/test_tools.py` enforces this.
- Blocking work (HTTP, files) goes through `await to_thread.run_sync(...)` so it can't stall other requests.
- A docstring that tells the model what the tool returns, what each argument means and its format, and
  when to use it. Mention anything sensitive (for example, "only call when location is asked for").
- Return a small `dict`: convert units, drop empty fields with `fmt.strip_nulls` / `fmt.shrink`, and cap
  list sizes and date ranges.
- Validate every argument before it reaches the service. Anything put in a URL path goes through
  `client.safe_id` or an equally strict pattern.

### Talking to the service (`client.py`)
- Every request: a timeout, GET only, HTTPS only, credentials in headers (never in the URL).
- Catch `requests.RequestException` and raise `ServiceError` with a fixed, safe message.
- Map HTTP errors to a short explanation plus the status code. Never include the response body.
- Cache reads (`SERVICE_CACHE_SECONDS`) so a model can't run up rate limits or bills.
- Raise `ServiceError` for anything the user should see; its message must be safe to show.

### Settings (`config.py`)
- Read every setting from an environment variable. A missing setting disables a feature with a clear
  message; it must not crash the server or open anything up.
- Add each new variable to `.env.example` and to the README's variables table.

### Tests
- Every new tool and client method gets tests: normal result, bad input, service error, and a check that
  no secret appears in the output.
- Tests never touch the network. Use the fakes in `tests/conftest.py`.
- Every bug fix gets a test that would have caught it.

### Code style
- Python 3.12+, full type hints (mypy strict), small functions, plain names.
- Comments explain why, not what. Module docstrings say what the module is for.
- Keep the flat layout: one module per concern, no frameworks beyond what's here.

## Security-sensitive files

`auth.py`, `oauth.py`, `storage.py`, `limits.py`, `config.py`, `server.py` (the app setup, not the tool
bodies), `tests/test_oauth.py`, `tests/test_tools.py`, `tests/test_limits.py`, `tests/conftest.py`, `pyproject.toml`, `requirements*.txt`,
`railway.json`, `.github/` and this file.

Change these only when the task requires it, keep the change minimal, and say in the pull request which
of them changed and why. CI flags them on every pull request so the owner reviews them by hand.

## Adapting this template to a new service

1. Rename the `SERVICE_*` settings in `config.py` and `.env.example` if a clearer name helps.
2. Replace `ApiClient._headers` and `ApiClient.item` in `client.py` with the real API's auth and endpoints.
3. Replace the example tools in `server.py`. Keep `server_status`; it's how the owner checks a deploy.
4. Replace the fake responses in `tests/conftest.py` with realistic, made-up ones, and update the tests.
5. If the service needs its own sign-in (OAuth with the provider), add it as a step after the setup-code
   check in `auth.py`, never instead of it, and add tests for every failure path. Bind the server to the
   first account that signs in, change owner only when the user explicitly asks, end old connections when it
   changes, and save a rotated refresh token before using it. A redirect from the connect page to the
   provider must be allowed by the page's `form-action` policy.
6. Rewrite the README for the person deploying: what the server does, its tools, variables, cost, where
   their data goes and troubleshooting.
7. Pin every runtime package you add to an exact version in `requirements.txt`, including what it depends on.
8. If it will be published, fill in `TEMPLATE.md` and follow `PUBLISHING.md`.
9. Don't call a server finished until it has been deployed, connected from Claude through a real browser and
   has answered a question with real data. Say which of these is still untested.
