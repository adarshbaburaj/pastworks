"""Standalone CLI for pastworks — lets the /pastworks skill (or a human) run a
search without going through MCP."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

import httpx

from pastworks import core


def _print_candidates(candidates: list[dict], as_json: bool) -> None:
    if as_json:
        print(json.dumps(candidates, indent=2))
        return
    if not candidates:
        print("No candidates found.")
        return
    for i, c in enumerate(candidates, 1):
        archived = " [ARCHIVED]" if c["archived"] else ""
        print(f"{i}. {c['full_name']}  (score {c['fit_score']})  "
              f"★{c['stars']}  {c['license'] or 'no license'}  "
              f"pushed {c['last_pushed'][:10] if c['last_pushed'] else '?'}{archived}")
        if c.get("description"):
            print(f"   {c['description']}")
        print(f"   {c['url']}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="pastworks",
        description="Search GitHub for existing open-source projects before building from scratch.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    search_p = sub.add_parser("search", help="Search for one query")
    search_p.add_argument("query", nargs="+", help="What to build, as keywords")
    search_p.add_argument("--language", default=None)
    search_p.add_argument("--min-stars", type=int, default=20)
    search_p.add_argument("--max-results", type=int, default=8)
    search_p.add_argument(
        "--license", dest="preferred_license", default=None,
        choices=["permissive", "copyleft", "commercial-friendly"],
    )
    search_p.add_argument("--json", action="store_true")

    batch_p = sub.add_parser("batch", help="Search several phrasings and merge results")
    batch_p.add_argument("queries", nargs="+", help="Alternate phrasings, one per arg")
    batch_p.add_argument("--language", default=None)
    batch_p.add_argument("--min-stars", type=int, default=20)
    batch_p.add_argument("--max-results", type=int, default=8)
    batch_p.add_argument(
        "--license", dest="preferred_license", default=None,
        choices=["permissive", "copyleft", "commercial-friendly"],
    )
    batch_p.add_argument("--json", action="store_true")

    readme_p = sub.add_parser("readme", help="Fetch a repo's README")
    readme_p.add_argument("repo", help='"owner/name"')
    readme_p.add_argument("--max-chars", type=int, default=6000)

    credit_p = sub.add_parser("credit", help="Draft a thank-you/attribution for a repo you reused")
    credit_p.add_argument("repo", help='"owner/name"')
    credit_p.add_argument("--project-name", default=None, help="Name of your new project")
    credit_p.add_argument("--reason", default=None, help="What specifically you reused/were inspired by")

    args = parser.parse_args(argv)

    try:
        if args.command == "search":
            query = " ".join(args.query)
            result = asyncio.run(core.search(
                query, args.language, args.min_stars, args.max_results, args.preferred_license
            ))
            if result.get("note"):
                print(f"Note: {result['note']}", file=sys.stderr)
            if result.get("suggested_alternate_queries"):
                print(f"No matches. Try: {', '.join(result['suggested_alternate_queries'])}", file=sys.stderr)
            _print_candidates(result["candidates"], args.json)
        elif args.command == "batch":
            result = asyncio.run(core.search_batch(
                args.queries, args.language, args.min_stars, args.max_results, args.preferred_license
            ))
            _print_candidates(result["candidates"], args.json)
        elif args.command == "readme":
            text = asyncio.run(core.get_readme(args.repo, args.max_chars))
            print(text)
            deps = core.extract_dependencies(text)
            if deps:
                print(f"\n[likely dependencies: {', '.join(deps)}]", file=sys.stderr)
        elif args.command == "credit":
            result = asyncio.run(core.generate_credit(args.repo, args.project_name, args.reason))
            print("Attribution snippet (paste into your README):\n")
            print(result["attribution_snippet"])
            print("\nDraft thank-you comment (post it yourself, e.g. in a Discussion):\n")
            print(result["thank_you_comment"])
            print(f"\nRepo: {result['repo_url']}")
            print(f"Discussions: {result['discussions_url']}")
            print("\nNote: this only drafts text. Nothing is posted automatically —")
            print("review it and post/star it yourself if you'd like to.")
    except core.PastworksError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except httpx.HTTPStatusError as e:
        print(f"Error: GitHub API error ({e.response.status_code}): {e.response.text[:200]}", file=sys.stderr)
        sys.exit(1)
    except httpx.RequestError as e:
        print(f"Error: network error reaching GitHub: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
