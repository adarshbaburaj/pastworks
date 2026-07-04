"""Live smoke tests — hit the real GitHub API and spin up the actual MCP
server over stdio. Skipped by default (see pyproject.toml addopts); run
explicitly with:  pytest tests/test_live_smoke.py -m live -v
"""

import shutil

import pytest

from pastworks import core

pytestmark = pytest.mark.live


@pytest.mark.asyncio
async def test_live_search_returns_real_candidates():
    result = await core.search("express rate limiter middleware", max_results=3)
    assert result["total_matches"] > 0
    assert len(result["candidates"]) > 0
    assert result["candidates"][0]["fit_score"] > 0


@pytest.mark.asyncio
async def test_live_get_readme_returns_text():
    text = await core.get_readme("expressjs/express", max_chars=500)
    assert len(text) > 0
    assert "express" in text.lower()


@pytest.mark.asyncio
async def test_live_generate_credit_drafts_without_posting():
    result = await core.generate_credit("expressjs/express", project_name="MyAPI")
    assert "MyAPI" in result["thank_you_comment"]
    assert "expressjs/express" in result["repo_url"]


@pytest.mark.asyncio
async def test_live_mcp_stdio_handshake_registers_all_tools():
    pastworks_bin = shutil.which("pastworks-mcp")
    if not pastworks_bin:
        pytest.skip("pastworks-mcp not on PATH — install with `pip install -e .` first")

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=pastworks_bin)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {t.name for t in tools.tools}
            assert names == {
                "search_prior_art",
                "search_prior_art_batch",
                "get_readme",
                "generate_credit",
            }
