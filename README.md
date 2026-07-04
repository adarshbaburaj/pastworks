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

Results are ranked by a **fit score** — stars, recency, archived status, and license fit combined — not raw star count, so a maintained 3k-star repo can outrank a dead 10k-star one. If a query is too narrow, the search automatically broadens and tells you it did. The calling LLM still makes the final call: it understands the user's actual intent in a way a scoring formula can't. Zero infrastructure, zero index to maintain.

## Tools (MCP)

| Tool | What it does |
|---|---|
| `search_prior_art(query, language?, min_stars?, max_results?, preferred_license?)` | Search GitHub for repos matching what the user wants to build, ranked by fit score |
| `search_prior_art_batch(queries, ...)` | Same, but for several alternate phrasings at once (e.g. "kanban board" / "task board") — merged and deduped in one round-trip |
| `get_readme(repo, max_chars?, extract_dependencies?)` | Fetch a candidate's README, plus a best-effort list of infra/framework dependencies it mentions (redis, postgres, django, ...) |
| `generate_credit(repo, project_name?, reason?)` | Draft a thank-you comment and a README attribution snippet for a repo you reused/forked. **Never posts anything itself** — only drafts text; you (or your agent, with your confirmation) post it |

## CLI

The same search core ships as a standalone CLI, independent of MCP — used by the `/pastworks` Claude Code skill, or directly:

```bash
pastworks search kanban board react --language typescript --license permissive
pastworks batch "kanban board" "task board" "project board" --json
pastworks credit rcdexta/react-trello --project-name "MyBoardApp" --reason "the drag-and-drop column layout"
pastworks readme rcdexta/react-trello
```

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

This token is per-user, not shared. Setting your own token only raises *your* rate limit on *your* machine — it's read from your local environment, never bundled into the published package, so someone else running pastworks needs to set their own token to get the same boost.

## Give credit when you reuse something

If you end up reusing, forking, or drawing direct inspiration from a repo pastworks surfaced, use `generate_credit` (MCP tool) or `pastworks credit <owner/repo>` (CLI) to draft:
- a **README attribution snippet** you can paste into your own project's Credits section, and
- a short **thank-you comment** you can post yourself on the original repo's Discussions/Issues.

Nothing is posted automatically — it only drafts the text. Open source runs on this kind of courtesy; a two-line thank-you costs you nothing and means something to whoever built the thing you didn't have to.

## Make it automatic

**Option A — MCP tools:** MCP tools are only called when the agent decides to. To make checking prior art a hard habit in Claude Code, add a line to your `CLAUDE.md`:

```markdown
Before building any non-trivial project or utility from scratch,
call the pastworks `search_prior_art` tool and offer reuse options.
```

**Option B — `/pastworks` skill (recommended for Claude Code):** drop the CLI on your PATH (`pip install -e .` from source, or once published, `pip install pastworks-mcp`) and install the skill at `~/.claude/skills/pastworks/SKILL.md`. Then:

```
/pastworks kanban board react
/pastworks rate limiter | throttle middleware | request limiter --language python
/pastworks readme klaudiosinani/taskbook
```

The skill shells out to the CLI, judges the ranked candidates, and gives a direct reuse/fork/build-fresh recommendation rather than dumping raw search results.

## Ranking details

Each candidate gets a `fit_score = sqrt(stars) × recency_factor × archived_factor × license_factor`:
- **recency_factor**: 1.0 if pushed in the last 30 days, decaying to 0.35 for anything untouched 2+ years
- **archived_factor**: 0.15 if the repo is archived (heavily penalized, never fully excluded — an archived repo can still be worth forking)
- **license_factor**: 1.0 by default; if `preferred_license` is set, repos outside that bucket (permissive / copyleft / commercial-friendly) are downweighted to 0.4 rather than hard-filtered, so a great off-license match still surfaces with a visible penalty

## Roadmap

- [ ] Search npm / PyPI / crates.io registries, not just GitHub repos
- [ ] Search awesome-lists and starter-template collections
- [ ] Token-savings estimate in results
- [ ] Optional embeddings index of the ~10k most-reused repos for semantic matching
- [ ] Publish to PyPI so `uvx pastworks-mcp` and `pip install pastworks-mcp` work out of the box

## License

MIT
