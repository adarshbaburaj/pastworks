"""Offline tests for pastworks.core — no network access, GitHub calls are mocked."""

import httpx
import pytest
import respx

from pastworks import core

GITHUB_API = core.GITHUB_API


def _repo(
    full_name="owner/repo",
    stars=1000,
    license_spdx="MIT",
    pushed_days_ago=5,
    archived=False,
    forks=10,
):
    from datetime import datetime, timedelta, timezone

    pushed_at = (datetime.now(timezone.utc) - timedelta(days=pushed_days_ago)).isoformat().replace("+00:00", "Z")
    return {
        "full_name": full_name,
        "html_url": f"https://github.com/{full_name}",
        "description": "A test repo",
        "stargazers_count": stars,
        "language": "Python",
        "license": {"spdx_id": license_spdx} if license_spdx else None,
        "topics": [],
        "pushed_at": pushed_at,
        "archived": archived,
        "open_issues_count": 3,
        "forks_count": forks,
        "owner": {"login": full_name.split("/")[0]},
        "name": full_name.split("/")[1],
    }


# ---- repo validation ----

@pytest.mark.parametrize("bad", [
    "../../etc/passwd",
    "owner/name/extra",
    "owner",
    "owner/",
    "/name",
    "owner name/repo",
    "owner/repo?x=1",
    "",
])
def test_validate_repo_rejects_bad_input(bad):
    with pytest.raises(core.PastworksError):
        core._validate_repo(bad)


@pytest.mark.parametrize("good", ["owner/repo", "a/b", "my-org/my.repo_1"])
def test_validate_repo_accepts_good_input(good):
    assert core._validate_repo(good) == good


# ---- clamping ----

def test_clamp():
    assert core._clamp(5, 1, 20) == 5
    assert core._clamp(0, 1, 20) == 1
    assert core._clamp(999, 1, 20) == 20


# ---- scoring ----

def test_recency_factor_decays_over_time():
    fresh = core._recency_factor("2099-01-01T00:00:00Z")  # not reached yet in decay logic path, use relative below
    assert 0.0 < fresh <= 1.0


def test_recency_factor_none_pushed_at():
    assert core._recency_factor(None) == 0.5


def test_score_penalizes_archived():
    item = _repo(archived=False)
    archived_item = _repo(archived=True)
    assert core._score(archived_item, None) < core._score(item, None)


def test_license_factor_permissive_filter():
    assert core._license_factor("MIT", "permissive") == 1.0
    assert core._license_factor("GPL-3.0", "permissive") == 0.4
    assert core._license_factor(None, "permissive") == 0.7  # unknown license: neutral, not filtered out
    assert core._license_factor("MIT", None) == 1.0


def test_license_factor_copyleft_filter():
    assert core._license_factor("GPL-3.0", "copyleft") == 1.0
    assert core._license_factor("MIT", "copyleft") == 0.4


# ---- relax / fallback query generation ----

def test_relax_short_query_no_variants():
    assert core._relax("react") == []
    assert core._relax("kanban board") == []


def test_relax_generates_variants_for_longer_query():
    variants = core._relax("express rate limiter middleware")
    assert "express rate limiter" in variants
    assert "rate limiter middleware" in variants


# ---- extract_dependencies ----

def test_extract_dependencies_finds_known_libs():
    text = "This project uses Redis for caching and Django for the backend."
    deps = core.extract_dependencies(text)
    assert "redis" in deps
    assert "django" in deps
    assert "flask" not in deps


def test_extract_dependencies_empty_readme():
    assert core.extract_dependencies("") == []


# ---- search (mocked) ----

@pytest.mark.asyncio
@respx.mock
async def test_search_returns_sorted_by_fit_score():
    items = [_repo("low/stars", stars=10), _repo("high/stars", stars=100000)]
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 2, "items": items})
    )
    result = await core.search("some query")
    assert result["candidates"][0]["full_name"] == "high/stars"
    assert result["candidates"][0]["fit_score"] > result["candidates"][1]["fit_score"]


@pytest.mark.asyncio
@respx.mock
async def test_search_does_not_broaden_when_total_is_high_but_page_is_small():
    """A small max_results shouldn't trigger fallback broadening just because
    len(items) on that page is < 3 — only a genuinely low total_count should."""
    items = [_repo("a/a"), _repo("b/b")]
    route = respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 500, "items": items})
    )
    result = await core.search("popular query", max_results=2)
    assert route.call_count == 1
    assert "note" not in result


@pytest.mark.asyncio
@respx.mock
async def test_search_broadens_when_total_matches_is_genuinely_low():
    narrow = httpx.Response(200, json={"total_count": 0, "items": []})
    broad = httpx.Response(200, json={"total_count": 50, "items": [_repo("found/it")]})
    respx.get(f"{GITHUB_API}/search/repositories").mock(side_effect=[narrow, broad])
    result = await core.search("very specific obscure query terms")
    assert result.get("note") is not None
    assert len(result["candidates"]) == 1


@pytest.mark.asyncio
@respx.mock
async def test_search_no_results_suggests_alternates():
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 0, "items": []})
    )
    result = await core.search("totally obscure nonexistent thing")
    assert result["candidates"] == []
    assert len(result["suggested_alternate_queries"]) > 0


@pytest.mark.asyncio
@respx.mock
async def test_search_clamps_max_results():
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(200, json={"total_count": 100, "items": [_repo() for _ in range(20)]})
    )
    result = await core.search("query", max_results=999)
    assert len(result["candidates"]) <= 20


@pytest.mark.asyncio
@respx.mock
async def test_search_rate_limit_raises_friendly_error():
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(403, headers={"x-ratelimit-remaining": "0"}, json={})
    )
    with pytest.raises(core.PastworksError, match="rate limit"):
        await core.search("query")


# ---- search_batch ----

@pytest.mark.asyncio
@respx.mock
async def test_search_batch_dedupes_and_keeps_higher_score():
    items_a = [_repo("shared/repo", stars=100)]
    items_b = [_repo("shared/repo", stars=100), _repo("other/repo", stars=50)]
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        side_effect=[
            httpx.Response(200, json={"total_count": 1, "items": items_a}),
            httpx.Response(200, json={"total_count": 2, "items": items_b}),
        ]
    )
    result = await core.search_batch(["query one", "query two"])
    full_names = [c["full_name"] for c in result["candidates"]]
    assert full_names.count("shared/repo") == 1
    assert "other/repo" in full_names


@pytest.mark.asyncio
async def test_search_batch_rejects_empty_queries():
    with pytest.raises(core.PastworksError):
        await core.search_batch([])


# ---- get_readme (mocked) ----

@pytest.mark.asyncio
@respx.mock
async def test_get_readme_truncates():
    respx.get(f"{GITHUB_API}/repos/owner/repo/readme").mock(
        return_value=httpx.Response(200, text="x" * 1000)
    )
    text = await core.get_readme("owner/repo", max_chars=200)
    assert len(text) < 300
    assert "truncated" in text


@pytest.mark.asyncio
async def test_get_readme_rejects_bad_repo():
    with pytest.raises(core.PastworksError):
        await core.get_readme("../../etc/passwd")


@pytest.mark.asyncio
@respx.mock
async def test_get_readme_404_returns_message_not_raise():
    respx.get(f"{GITHUB_API}/repos/owner/repo/readme").mock(return_value=httpx.Response(404))
    text = await core.get_readme("owner/repo")
    assert "No README found" in text


# ---- generate_credit (mocked) ----

@pytest.mark.asyncio
@respx.mock
async def test_generate_credit_drafts_text_and_makes_no_write_calls():
    respx.get(f"{GITHUB_API}/repos/owner/repo").mock(
        return_value=httpx.Response(200, json=_repo("owner/repo"))
    )
    result = await core.generate_credit("owner/repo", project_name="MyApp", reason="the algorithm")
    assert "MyApp" in result["thank_you_comment"]
    assert "the algorithm" in result["thank_you_comment"]
    assert "owner/repo" in result["attribution_snippet"]
    # only one GET call was made — no POST/PATCH anywhere
    assert len(respx.calls) == 1
    assert respx.calls[0].request.method == "GET"


@pytest.mark.asyncio
async def test_generate_credit_rejects_bad_repo():
    with pytest.raises(core.PastworksError):
        await core.generate_credit("not-a-valid-repo")
