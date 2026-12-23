"""Gera stats/stats.svg: os dois cards em UMA imagem, logo com a mesma altura sempre."""
import json, os, sys, urllib.request
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

USER = "Serg0-Proxy"
OUT = Path(__file__).resolve().parent.parent / "stats" / "stats.svg"
W, H, CARD_Y, CARD_H = 800, 200, 1, 198

QUERY = """query($login:String!,$cursor:String){user(login:$login){
 followers{totalCount} pullRequests{totalCount} issues{totalCount}
 contributionsCollection{totalPullRequestReviewContributions}
 repositoriesContributedTo(contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
 repositories(first:100,after:$cursor,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
  pageInfo{hasNextPage endCursor}
  nodes{stargazerCount languages(first:100){edges{size node{name color}}}}}}}"""

def api(path, body=None):
    req = urllib.request.Request(
        "https://api.github.com/" + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Accept": "application/vnd.github+json", "User-Agent": USER})
    with urllib.request.urlopen(req, timeout=30) as r:  # erro HTTP interrompe o script
        data = json.load(r)
    if data.get("errors") or data.get("incomplete_results"):
        raise RuntimeError(f"Resposta incompleta da API: {data}")
    return data

def fetch():
    cursor, stars, langs = None, 0, {}
    while True:
        u = api("graphql", {"query": QUERY, "variables": {"login": USER, "cursor": cursor}})["data"]["user"]
        for repo in u["repositories"]["nodes"]:
            stars += repo["stargazerCount"]
            for e in repo["languages"]["edges"]:
                name = e["node"]["name"]
                size, _ = langs.get(name, (0, None))
                langs[name] = (size + e["size"], e["node"]["color"] or "#888888")
        page = u["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        cursor = page["endCursor"]
    return {
        "stars": stars,
        "commits": api(f"search/commits?q=author:{USER}&per_page=1")["total_count"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "reviews": u["contributionsCollection"]["totalPullRequestReviewContributions"],
        "langs": sorted(((n, s, c) for n, (s, c) in langs.items()), key=lambda x: -x[1]),
    }

def rank(d):
    """Mesma fórmula do github-readme-stats (com todos os commits)."""
    exp = lambda x: 1 - 2 ** -x
    log = lambda x: x / (1 + x)
    parts = [(2, exp(d["commits"] / 1000)), (3, exp(d["prs"] / 50)), (1, exp(d["issues"] / 25)),
             (1, exp(d["reviews"] / 2)), (4, log(d["stars"] / 50)), (1, log(d["followers"] / 10))]
    score = sum(w * v for w, v in parts) / sum(w for w, _ in parts)
    pct = (1 - score) * 100
    levels = [(1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+"), (62.5, "B"), (75, "B-"), (87.5, "C+")]
    return next((l for t, l in levels if pct <= t), "C"), score

def text(x, y, value, cls="s", anchor="start"):
    return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{escape(str(value))}</text>'

def card(x, width, title):
    return (f'<rect x="{x}" y="{CARD_Y}" width="{width}" height="{CARD_H}" rx="6" fill="#1a1b27" stroke="#e4e2e2"/>'
            + text(x + 24, 36, title, "h"))

def render(d):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Estatísticas do GitHub">',
           "<style>text{font-family:'Segoe UI',Ubuntu,Arial,sans-serif}.h{font-size:18px;font-weight:600;fill:#70a5fd}"
           ".s{font-size:13px;font-weight:600;fill:#38bdae}.r{font-size:24px;font-weight:800;fill:#38bdae}</style>",
           card(1, 468, "Estatísticas do GitHub de SergioC")]
    rows = [("Total de estrelas", "stars"), ("Total de commits", "commits"), ("Total de PRs", "prs"),
            ("Total de issues", "issues"), ("Contribuiu para (ano passado)", "contributed")]
    for i, (label, key) in enumerate(rows):
        y = 70 + i * 26
        out += [text(25, y, label + ":"), text(330, y, d[key], anchor="end")]
    letter, score = rank(d)
    out += ['<circle cx="405" cy="120" r="40" fill="none" stroke="#2c3552" stroke-width="6"/>',
            f'<circle cx="405" cy="120" r="40" fill="none" stroke="#70a5fd" stroke-width="6" pathLength="100" '
            f'stroke-dasharray="{score * 100:.2f} 100" transform="rotate(-90 405 120)"/>',
            text(405, 129, letter, "r", "middle"),
            card(479, 320, "Tecnologias")]
    total = sum(s for _, s, _ in d["langs"])
    top = d["langs"][:6]
    shown = sum(s for _, s, _ in top)
    x = 503.0
    for _, size, color in top:
        w = 272 * size / shown
        out.append(f'<rect x="{x:.2f}" y="56" width="{w:.2f}" height="8" fill="{escape(color)}"/>')
        x += w
    for i, (name, size, color) in enumerate(top):
        cx, cy = 503 + (i % 2) * 140, 92 + (i // 2) * 28
        out += [f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{escape(color)}"/>',
                text(cx + 15, cy, f"{name[:12]} {100 * size / total:.1f}%")]
    return "\n".join(out + ["</svg>", ""])

def write(d, path=OUT):
    """Só troca o arquivo se o novo card for válido; senão o anterior fica."""
    if not d["langs"] or d["commits"] <= 0:
        raise RuntimeError("Dados suspeitos (sem linguagens ou sem commits); nada foi alterado.")
    svg = render(d)
    ElementTree.fromstring(svg)
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(svg, encoding="utf-8")
    tmp.replace(path)

if __name__ == "__main__":
    write(fetch())
