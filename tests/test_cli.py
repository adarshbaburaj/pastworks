"""Offline tests for the pastworks CLI's error handling — validation and
rate-limit failures must exit cleanly with a message, never a raw traceback."""

import httpx
import pytest
import respx

from pastworks import cli, core

GITHUB_API = core.GITHUB_API


def test_cli_rejects_bad_repo_cleanly(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["readme", "../../etc/passwd"])
    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Error:" in captured.err
    assert "owner/name" in captured.err


def test_cli_credit_rejects_bad_repo_cleanly(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["credit", "not-valid"])
    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "Error:" in captured.err


@respx.mock
def test_cli_search_rate_limit_exits_cleanly(capsys):
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(403, headers={"x-ratelimit-remaining": "0"}, json={})
    )
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["search", "some", "query"])
    assert exc_info.value.code == 1
    captured = capsys.readouterr()
    assert "rate limit" in captured.err.lower()


@respx.mock
def test_cli_search_prints_candidates(capsys):
    respx.get(f"{GITHUB_API}/search/repositories").mock(
        return_value=httpx.Response(200, json={
            "total_count": 1,
            "items": [{
                "full_name": "owner/repo",
                "html_url": "https://github.com/owner/repo",
                "description": "desc",
                "stargazers_count": 500,
                "language": "Python",
                "license": {"spdx_id": "MIT"},
                "topics": [],
                "pushed_at": "2026-01-01T00:00:00Z",
                "archived": False,
                "open_issues_count": 1,
                "forks_count": 2,
            }],
        })
    )
    cli.main(["search", "some", "query"])
    captured = capsys.readouterr()
    assert "owner/repo" in captured.out
