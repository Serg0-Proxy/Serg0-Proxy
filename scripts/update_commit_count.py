#!/usr/bin/env python3
"""Count unique commits authored by the authenticated GitHub user.

Scans every branch of every repository visible to the token, then deduplicates
commit SHAs so the same commit copied into forks is counted only once.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

API = "https://api.github.com"
TOKEN = os.environ.get("COMMITS_TOKEN")
USERNAME = os.environ.get("GITHUB_USERNAME", "Serg0-Proxy")
OUTPUT = Path("stats/total-commits.svg")

if not TOKEN:
    sys.exit("COMMITS_TOKEN is not set. Add it as a repository Actions secret.")

def api_get(path, params=None):
    url = API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "profile-commit-counter",
        },
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8")), response.headers
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0":
                reset = int(exc.headers.get("X-RateLimit-Reset", time.time() + 60))
                time.sleep(max(1, reset - int(time.time()) + 2))
                continue
            raise RuntimeError(f"GitHub API {exc.code} em {url}: {body}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Não foi possível consultar {url}")

def get_all_pages(path, params=None):
    page = 1
    while True:
        query = dict(params or {})
        query.update({"per_page": 100, "page": page})
        data, _ = api_get(path, query)
        if not data:
            break
        yield from data
        if len(data) < 100:
            break
        page += 1

def main():
    repositories = list(get_all_pages(
        "/user/repos",
        {"visibility": "all", "affiliation": "owner,collaborator,organization_member", "sort": "full_name"},
    ))
    print(f"Repositórios acessíveis ao token: {len(repositories)}")

    unique_shas = set()
    checked_branches = 0
    for repo in repositories:
        full_name = repo["full_name"]
        branches = list(get_all_pages(f"/repos/{full_name}/branches"))
        tags = list(get_all_pages(f"/repos/{full_name}/tags"))
        refs = [("branch", item["name"]) for item in branches]
        refs += [("tag", item["name"]) for item in tags]
        for ref_type, ref_name in refs:
            checked_branches += 1
            commits = get_all_pages(
                f"/repos/{full_name}/commits",
                {"sha": ref_name, "author": USERNAME},
            )
            for commit in commits:
                unique_shas.add(commit["sha"])
        print(f"{full_name}: {len(branches)} branches + {len(tags)} tags verificadas; total único até agora: {len(unique_shas)}")

    count = len(unique_shas)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    label = "TOTAL DE COMMITS"
    value = f"{count:,}".replace(",", ".")
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" role="img" aria-labelledby="title desc">
  <title id="title">Total de commits de {escape(USERNAME)}</title>
  <desc id="desc">{escape(value)} commits únicos em repositórios públicos e privados acessíveis ao token, em todas as branches.</desc>
  <rect x="1" y="1" width="493" height="193" rx="12" fill="#1a1b27" stroke="#414868"/>
  <text x="28" y="48" fill="#a9b1d6" font-family="Segoe UI,Arial,sans-serif" font-size="15" letter-spacing="1.5">{label}</text>
  <text x="28" y="119" fill="#7aa2f7" font-family="Segoe UI,Arial,sans-serif" font-size="56" font-weight="700">{escape(value)}</text>
  <text x="28" y="157" fill="#9ece6a" font-family="Segoe UI,Arial,sans-serif" font-size="13">Públicos + privados · todas as branches · histórico completo</text>
  <text x="28" y="179" fill="#565f89" font-family="Segoe UI,Arial,sans-serif" font-size="10">Atualizado automaticamente pelo GitHub Actions</text>
</svg>
'''
    OUTPUT.write_text(svg, encoding="utf-8")
    print(f"Concluído: {count} commits únicos em {len(repositories)} repositórios e {checked_branches} referências (branches/tags).")

if __name__ == "__main__":
    main()
