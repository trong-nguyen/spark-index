"""Check the entry points documented for a fresh checkout."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LayoutTests(unittest.TestCase):
    def test_local_links_and_module_commands(self):
        for path in [ROOT/"README.md", ROOT/"AGENTS.md", *(ROOT/"docs").glob("*.md")]:
            text = path.read_text(encoding="utf8")
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if "://" not in link:
                    self.assertTrue((path.parent/link.split("#")[0]).exists(), (path, link))
            for module in re.findall(r"-m (spark_index[\w.]+)", text):
                target = ROOT.joinpath(*module.rstrip(".").split(".")).with_suffix(".py")
                self.assertTrue(target.is_file(), (path, module))
