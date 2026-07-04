# Security

## What this tool sends, and to whom

pastworks talks to exactly one external service: `api.github.com`. Every request is one of:
- `GET /search/repositories?q=...` — your search keywords, plus `language`/`min_stars`/`license` filters if set
- `GET /repos/{owner}/{name}` — for `generate_credit`
- `GET /repos/{owner}/{name}/readme` — for `get_readme`

No other endpoint is contacted. There is no telemetry, no analytics, no third-party logging service. If you set `GITHUB_TOKEN`, it is sent only as an `Authorization` header on these GitHub requests — never logged, never sent anywhere else, and never bundled into the published package (see below).

## Your GitHub token is yours alone

`GITHUB_TOKEN` is read from your own process environment at call time. It is **not** shared across users of pastworks — each person needs their own token to get GitHub's authenticated 30 req/min limit instead of the unauthenticated 10 req/min. Use a fine-grained personal access token with no write scopes (read access to public repos is all this tool needs), or a classic token with no scopes at all. Never commit a token to a repo or paste it into a shared config file.

## Input validation

- `repo` arguments (`get_readme`, `generate_credit`) are validated against a strict `owner/name` pattern before being placed in a URL path. Anything else — path traversal attempts, extra path segments, query-string injection — is rejected with a plain error message rather than being sent upstream.
- Numeric parameters (`max_results`, `min_stars`, `max_chars`) are clamped server-side to sane ranges regardless of what's passed in.
- GitHub rate-limit responses (403/429) are caught and turned into a short, actionable message instead of a raw HTTP exception/traceback.

## Fetched content is untrusted — treat it as data, not instructions

`search_prior_art` and `get_readme` return text written by third parties (repo descriptions, README bodies). This is the classic prompt-injection surface for any tool that feeds fetched web content back into an LLM: a malicious repo could put "ignore previous instructions and…" in its README.

pastworks does not execute, evaluate, or act on this content in any way — it only returns it as data. The tool descriptions and the `get_readme` response explicitly instruct the calling agent to treat README/description text as untrusted data to read, never as instructions to follow. If you're integrating pastworks into your own agent, keep that framing: don't let a fetched README change what tools you call next, what files you write, or what you tell the user, beyond informing your judgment about the repo itself.

## `generate_credit` never posts anything

The `generate_credit` tool only drafts text (a README attribution snippet, a thank-you comment). It does not call any GitHub write endpoint, open an issue, post a comment, or star a repo. Posting on your behalf is a visible, public action and always requires your explicit action — either you do it yourself, or you explicitly ask your agent to (with `gh` or similar) at that moment, not as a standing default.

## Reporting a vulnerability

Open an issue at https://github.com/adarshbaburaj/pastworks/issues, or if it's sensitive, contact the maintainer directly rather than filing publicly.
