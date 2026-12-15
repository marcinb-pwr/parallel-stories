"""Preserve the reviewed reading order while leaving the Polish prose to the writer."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import polish
from story import ROOT

BOOK = ROOT / "pl"
LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\n]+)\)")


def section(text, heading):
    return text.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]


class PolishTests(unittest.TestCase):
    def copy_week(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        shutil.copy(ROOT / "STORIES.md", root)
        shutil.copytree(ROOT / "week-01", root / "week-01")
        shutil.copytree(BOOK, root / "pl")
        return root

    def test_book_matches_reviewed_order(self):
        polish.check()

    def test_times_inside_fragments_and_crossed_out_text(self):
        def markings(page):
            text = page.read_text(encoding="utf-8")
            for body in re.split(r"^## .+$", text, flags=re.M)[1:]:
                body = body.split("<sub>", 1)[0]
                yield re.findall(r"^\*{1,2}(\d{1,2}:\d{2})\b", body, re.M), body.count("~~")
        for day, path in enumerate(sorted((ROOT / "week-01").glob("*.md")), 1):
            self.assertEqual(list(markings(path)), list(markings(BOOK / polish.day_file(day))), path.name)

    def test_front_page(self):
        index = (BOOK / "README.md").read_text(encoding="utf-8")
        entries, paths = polish.reading_order(ROOT)
        days = [(day, polish.day_file(i).as_posix())
                for i, (_, day, _) in enumerate(polish.DAYS, 1)]
        self.assertEqual(LINK.findall(section(index, "Dni")), days)
        self.assertEqual(LINK.findall(section(index, "Historie")),
                         [(name, path[0].ref) for name, path in paths.items()])
        diaries = {}
        for entry in entries.values():
            diaries.setdefault(entry.name, entry.ref)
        starts = [LINK.search(line).groups() for line in section(index, "Dzienniki").splitlines()
                  if line.startswith("| [")]
        self.assertEqual(len(starts), len(diaries))
        self.assertEqual({name.split()[0]: target for name, target in starts}, diaries)
        quote = re.search(r"^> (.+)$", index, re.M).group(1)
        monday = (BOOK / polish.day_file(1)).read_text(encoding="utf-8")
        self.assertIn(quote, section(monday, "Kit 17:05"))

    def test_cast_and_rules(self):
        def cast(path):
            text = path.read_text(encoding="utf-8")
            main = re.findall(r"^\| \[([^\]]+)\]\(#[^)]+\) \| (\d+) \|", text, re.M)
            profiles = re.findall(r"^### (.+)$", text, re.M)
            others = re.findall(r"^\| (\w+ \w+) \| ", text, re.M)
            return main, profiles, others
        self.assertEqual(cast(ROOT / "CHARACTERS.md"), cast(BOOK / "POSTACIE.md"))
        rules = (BOOK / "ZASADY.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"^## (\d+)\. ", rules, re.M), list("12345678"))

    def test_real_but_wrong_destination_and_safe_rebuild(self):
        root = self.copy_week()
        day = root / "pl" / polish.day_file(5)
        good = day.read_text(encoding="utf-8")
        bad = good.replace("[Kit → pt. 15:10](#kit-1510)",
                           "[Kit → sob. 15:32](06-sobota.md#kit-1532)")
        day.write_text(bad, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "05-piatek.md#kit-0855"):
            polish.check(root)
        self.assertEqual(day.read_text(encoding="utf-8"), bad)
        polish.check(root, write=True)
        self.assertEqual(day.read_text(encoding="utf-8"), good)
        polish.check(root)

    def test_repeated_hour_cannot_be_collapsed(self):
        root = self.copy_week()
        day = root / "pl" / polish.day_file(7)
        content = day.read_text(encoding="utf-8")
        bad = content.replace("## Dev 01:17 po raz drugi", "## Dev 01:17 po raz pierwszy")
        day.write_text(bad, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "dev-0117-po-raz-drugi wrong heading"):
            polish.check(root, write=True)
        self.assertEqual(day.read_text(encoding="utf-8"), bad)
