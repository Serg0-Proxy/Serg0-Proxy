import re, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import stats

DATA = {"stars": 0, "commits": 90, "prs": 0, "issues": 0, "contributed": 0, "repos": 6,
        "langs": [("Python", 3593, "#3572A5"), ("Jinja", 482, "#a52a22"), ("JavaScript", 369, "#f1e05a"),
                  ("CSS", 277, "#663399"), ("Jupyter Notebook", 85, "#DA5B0B"), ("SQL", 72, "#e38c00")]}

class Test(unittest.TestCase):
    def test_card_unico_e_conteudo_dentro_dele(self):
        full = {**DATA, "stars": 9, "prs": 9, "issues": 9, "contributed": 9}
        root = ElementTree.fromstring(stats.render(full))
        self.assertEqual(len(root.findall("{http://www.w3.org/2000/svg}rect[@rx]")), 1)
        for el in root.iter("{http://www.w3.org/2000/svg}text"):
            self.assertLess(float(el.get("y")), stats.H)

    def test_dados_ruins_nao_sobrescrevem(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stats.svg"
            path.write_text("anterior")
            with self.assertRaises(RuntimeError):
                stats.write({**DATA, "langs": []}, path)
            self.assertEqual(path.read_text(), "anterior")

    def test_readme_usa_uma_unica_imagem_de_estatisticas(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r'src="\./stats/([^"]+)"', readme), ["stats.svg"])
        self.assertTrue((ROOT / "stats" / "stats.svg").exists())

    def test_zeros_e_nota_nao_aparecem(self):
        svg = stats.render(DATA)
        self.assertNotIn("estrelas", svg)
        self.assertIn("último ano", stats.render({**DATA, "contributed": 1}))

    def test_nenhuma_linguagem_some_e_soma_100(self):
        langs = [(f"L{i}", 10 + i, "#000000") for i in range(12)]
        items = stats.group(langs)
        self.assertEqual(len(items), stats.MAX_ITEMS)
        self.assertEqual(sum(s for _, s, _ in items), sum(s for _, s, _ in langs))
        self.assertAlmostEqual(sum(stats.percents([1, 1, 1])), 100.0)

    def test_repositorio_do_perfil_fora_das_linguagens(self):
        def repo(name, lang):
            return {"name": name, "stargazerCount": 0,
                    "languages": {"edges": [{"size": 1, "node": {"name": lang, "color": None}}]}}
        zero = {"totalCount": 0}
        user = {"pullRequests": zero, "issues": zero, "repositoriesContributedTo": zero,
                "repositories": {"totalCount": 2, "pageInfo": {"hasNextPage": False},
                                 "nodes": [repo(stats.USER, "Perfil"), repo("outro", "SQL")]}}
        def fake(path, body=None):
            return {"data": {"user": user}} if body else {"total_count": 1}
        with mock.patch.object(stats, "api", fake):
            self.assertEqual([n for n, _, _ in stats.fetch()["langs"]], ["SQL"])

    def test_sem_cache_do_python_no_git(self):
        files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        self.assertNotIn("__pycache__", files)

    def test_arquivos_essenciais_nao_foram_apagados(self):
        for name in (".github/workflows/update-stats.yml", ".githooks/pre-commit",
                     "scripts/stats.py", "stats/stats.svg", "README.md"):
            self.assertTrue((ROOT / name).is_file(), f"arquivo apagado: {name}")

if __name__ == "__main__":
    unittest.main()
