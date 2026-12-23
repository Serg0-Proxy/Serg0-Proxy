"""Gera stats/stats.svg: um card único com linguagens e números do perfil."""
import json, os, sys, urllib.request
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

USER = "Serg0-Proxy"
OUT = Path(__file__).resolve().parent.parent / "stats" / "stats.svg"
W, H = 800, 196
MAX_ITEMS = 8

QUERY = """query($login:String!,$cursor:String){user(login:$login){
 pullRequests{totalCount} issues{totalCount}
 repositoriesContributedTo(contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
 repositories(first:100,after:$cursor,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
  pageInfo{hasNextPage endCursor}
  totalCount nodes{name stargazerCount languages(first:100){edges{size node{name color}}}}}}}"""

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
            if repo["name"].lower() == USER.lower():
                continue  # o código deste perfil não é portfólio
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
        "repos": u["repositories"]["totalCount"],
        "langs": sorted(((n, s, c) for n, (s, c) in langs.items()), key=lambda x: -x[1]),
    }

def percents(sizes):
    """Percentuais com uma casa que sempre somam 100,0 (método dos maiores restos)."""
    total = sum(sizes)
    exact = [1000 * s / total for s in sizes]
    tenths = [int(v) for v in exact]
    order = sorted(range(len(sizes)), key=lambda i: tenths[i] - exact[i])
    for i in order[:1000 - sum(tenths)]:
        tenths[i] += 1
    return [t / 10 for t in tenths]

def group(langs):
    """Até 8 itens; o excedente vira "Outras" para nada sumir da conta."""
    if len(langs) <= MAX_ITEMS:
        return langs
    rest = sum(s for _, s, _ in langs[MAX_ITEMS - 1:])
    return langs[:MAX_ITEMS - 1] + [("Outras", rest, "#888888")]

def text(x, y, value, cls="s", anchor="start"):
    return f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{escape(str(value))}</text>'

def footer(d):
    """Números em texto discreto; zeros não aparecem."""
    items = [f'{d["commits"]} commits', f'{d["repos"]} repositórios públicos']
    optional = [("estrelas", "stars"), ("PRs", "prs"), ("issues", "issues"),
                ("contribuições a outros projetos no último ano", "contributed")]
    items += [f"{d[key]} {label}" for label, key in optional if d[key] > 0]
    return [" · ".join(items[i:i + 3]) for i in range(0, len(items), 3)]

def render(d):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Tecnologias e números do GitHub">',
           "<style>text{font-family:'Segoe UI',Ubuntu,Arial,sans-serif}.h{font-size:18px;font-weight:600;fill:#70a5fd}"
           ".s{font-size:13px;font-weight:600;fill:#38bdae}.f{font-size:12px;fill:#8b93b8}</style>",
           f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="6" fill="#1a1b27" stroke="#e4e2e2"/>',
           text(24, 36, "Tecnologias", "h")]
    items = group(d["langs"])
    sizes = [s for _, s, _ in items]
    x = 24.0
    for _, size, color in items:
        w = (W - 48) * size / sum(sizes)
        out.append(f'<rect x="{x:.2f}" y="54" width="{w:.2f}" height="10" fill="{escape(color)}"/>')
        x += w
    for i, ((name, _, color), pct) in enumerate(zip(items, percents(sizes))):
        cx, cy = 24 + (i % 4) * 192, 94 + (i // 4) * 28
        out += [f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{escape(color)}"/>',
                text(cx + 15, cy, f"{'Jupyter' if name == 'Jupyter Notebook' else name[:12]} {pct:.1f}%")]
    for i, line in enumerate(footer(d)):
        out.append(text(24, 160 + i * 20, line, "f"))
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
