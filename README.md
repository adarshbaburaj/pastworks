# pastworks

**Stop letting your AI agent rebuild what open source already built.**

`pastworks` is an MCP server that gives AI coding agents (Claude Code, Cursor, and anything else that speaks [MCP](https://modelcontextprotocol.io)) a reflex: before generating a project from scratch, search GitHub for an existing open-source project that already does it — then reuse, fork, or extend it instead.

Generating a rate limiter, a kanban board, or an auth flow from zero can burn tens of thousands of tokens producing a worse version of something with 10k stars and years of bug fixes. This server makes "check first" a one-tool-call habit.

## How it works

```
User:  "build me a rate limiter for Express"

Agent: search_prior_art("express rate limiter middleware")
        → express-rate-limit  ★3.1k  MIT   pushed last week
        → rate-limiter-flexible ★3.4k ISC  pushed yesterday

Agent: get_readme("express-rate-limit/express-rate-limit")

Agent: "express-rate-limit does exactly this — install it instead of
        writing ~400 lines from scratch? Saves ~15k tokens."
```

The server deliberately does **no ranking magic of its own**. It returns rich candidate metadata (stars, license, recency, topics) and lets the calling LLM — which understands the user's actual intent — judge fit. Zero infrastructure, zero index to maintain.

## Tools

| Tool | What it does |
|---|---|
| `search_prior_art(query, language?, min_stars?, max_results?)` | Search GitHub for repos matching what the user wants to build |
| `get_readme(repo, max_chars?)` | Fetch a candidate's README so the agent can judge real fit |

## Install

Requires Python 3.10+.

**Claude Code:**

```bash
claude mcp add pastworks -- uvx pastworks-mcp
```

**Any MCP client (`mcp.json` / `claude_desktop_config.json`):**

```json
{
  "mcpServers": {
    "pastworks": {
      "command": "uvx",
      "args": ["pastworks-mcp"]
    }
  }
}
```

**From source:**

```bash
git clone https://github.com/adarshbaburaj/pastworks
cd pastworks && pip install -e .
pastworks-mcp
```

### GitHub token (optional but recommended)

Unauthenticated GitHub search is limited to 10 requests/min. Set `GITHUB_TOKEN` (a plain personal access token, no scopes needed) in the server's environment to raise it to 30/min:

```json
"pastworks": {
  "command": "uvx",
  "args": ["pastworks-mcp"],
  "env": { "GITHUB_TOKEN": "ghp_..." }
}
```

## Make it automatic

MCP tools are only called when the agent decides to. To make checking prior art a hard habit in Claude Code, add a line to your `CLAUDE.md`:

```markdown
Before building any non-trivial project or utility from scratch,
call the pastworks `search_prior_art` tool and offer reuse options.
```

## Roadmap

- [ ] Search npm / PyPI / crates.io registries, not just GitHub repos
- [ ] Search awesome-lists and starter-template collections
- [ ] Token-savings estimate in results
- [ ] Optional embeddings index of the ~10k most-reused repos for semantic matching

## License

MIT
