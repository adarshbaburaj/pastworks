"""pastworks MCP server: search open source before building from scratch."""

import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("pastworks")

GITHUB_API = "https://api.github.com"


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "pastworks-mcp",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _format_repo(item: dict[str, Any]) -> dict[str, Any]:
    license_info = item.get("license") or {}
    return {
        "full_name": item["full_name"],
        "url": item["html_url"],
        "description": item.get("description"),
        "stars": item.get("stargazers_count", 0),
        "language": item.get("language"),
        "license": license_info.get("spdx_id"),
        "topics": item.get("topics", []),
        "last_pushed": item.get("pushed_at"),
        "archived": item.get("archived", False),
        "open_issues": item.get("open_issues_count", 0),
    }


@mcp.tool()
async def search_prior_art(
    query: str,
    language: str | None = None,
    min_stars: int = 20,
    max_results: int = 8,
) -> dict[str, Any]:
    """Search GitHub for existing open-source projects similar to what the user
    wants to build. CALL THIS BEFORE writing any non-trivial project, app, or
    library from scratch — reusing an existing repo can save the user thousands
    of tokens and hours of work.

    Args:
        query: What the user wants to build, as GitHub search keywords
            (e.g. "express rate limiter middleware", "kanban board react").
            Keep it short — 2-5 keywords works far better than a sentence.
        language: Optional primary language filter (e.g. "python", "typescript").
        min_stars: Ignore repos below this star count (default 20).
        max_results: How many candidates to return (default 8, max 20).

    Returns candidate repos with stars, license, activity and topics. YOU must
    then judge relevance: fetch READMEs of promising ones with get_readme, and
    tell the user whether to reuse, fork, or build fresh.
    """
    q = f"{query} stars:>={min_stars} archived:false"
    if language:
        q += f" language:{language}"
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GITHUB_API}/search/repositories",
            params={"q": q, "sort": "stars", "order": "desc",
                    "per_page": min(max_results, 20)},
            headers=_headers(),
        )
        resp.raise_for_status()
        data = resp.json()
    return {
        "total_matches": data.get("total_count", 0),
        "candidates": [_format_repo(item) for item in data.get("items", [])],
        "hint": (
            "Rank these by fit to the user's actual need, not stars alone. "
            "Check license compatibility and last_pushed recency. Use "
            "get_readme on the top 1-3 before recommending."
        ),
    }


@mcp.tool()
async def get_readme(repo: str, max_chars: int = 6000) -> str:
    """Fetch the README of a GitHub repo to judge whether it fits the user's
    need. Use after search_prior_art on the most promising candidates.

    Args:
        repo: Repo in "owner/name" form, e.g. "expressjs/express".
        max_chars: Truncate the README to this many characters (default 6000).
    """
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{GITHUB_API}/repos/{repo}/readme",
            headers={**_headers(), "Accept": "application/vnd.github.raw+json"},
        )
        if resp.status_code == 404:
            return f"No README found for {repo}."
        resp.raise_for_status()
    text = resp.text
    if len(text) > max_chars:
        text = text[:max_chars] + f"\n\n[... truncated at {max_chars} chars]"
    return text


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
