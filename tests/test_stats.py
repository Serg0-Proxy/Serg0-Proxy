import re, sys, tempfile, unittest
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import stats

DATA = {"stars": 0, "commits": 55, "prs": 0, "issues": 0, "contributed": 0, "followers": 2, "reviews": 0,
        "langs": [("Python", 6904, "#3572A5"), ("Jinja", 1648, "#a52a22"),
                  ("CSS", 872, "#663399"), ("JavaScript", 576, "#f1e05a")]}

class Test(unittest.TestCase):
    def test_cards_com_a_mesma_altura(self):
        root = ElementTree.fromstring(stats.render(DATA))
        cards = root.findall("{http://www.w3.org/2000/svg}rect[@rx]")
        self.assertEqual(len(cards), 2)
        self.assertEqual(len({(c.get("y"), c.get("height")) for c in cards}), 1)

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

if __name__ == "__main__":
    unittest.main()
