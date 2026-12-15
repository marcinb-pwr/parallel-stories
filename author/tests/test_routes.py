"""Walk the published links as a reader, then try damaging a copy."""
import re
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import navigation
from story import ROOT, Story, anchors

LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\n]+)\)")
INDEX = ROOT / "README.md"
MAP = ROOT / "STORIES.md"


def resolve(page, href):
    path, _, anchor = href.partition("#")
    return ((page.parent / path).resolve() if path else page), anchor


def starts(section):
    text = INDEX.read_text(encoding="utf-8").split("## " + section + "\n", 1)[1]
    for line in text.split("\n## ", 1)[0].splitlines():
        if line.startswith("| ["):
            label, href = LINK.search(line).groups()
            yield label, resolve(INDEX, href)


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {}
        cls.diaries = defaultdict(list)
        cls.days = sorted((ROOT / "week-01").glob("*.md"))
        for page in cls.days:
            text = page.read_text(encoding="utf-8")
            sections = re.split(r"^## (.+)$", text, flags=re.M)
            for title, body in zip(sections[1::2], sections[2::2]):
                name = title.split()[0]
                anchor = title.lower().replace(":", "").replace(" ", "-")
                item = (page, anchor)
                cls.diaries[name].append(item)
                nav = re.search(r"<sub>(.+?)</sub>", body).group(1)
                cls.entries[item] = [(label, resolve(page, href)) for label, href in LINK.findall(nav)]

    def follow(self, item, prefix):
        matches = [destination for label, destination in self.entries[item] if label.startswith(prefix)]
        self.assertEqual(len(matches), 1, (item, prefix, matches))
        return matches[0]

    def test_local_targets(self):
        headings = {}
        for page in ROOT.rglob("*.md"):
            titles = list(anchors(page))
            self.assertEqual(len(titles), len(set(titles)), str(page))
            headings[page] = titles
        for page in headings:
            for _, href in LINK.findall(page.read_text(encoding="utf-8")):
                if href.startswith("https://"):
                    continue
                target, anchor = resolve(page, href)
                self.assertTrue(target.is_file() and target.is_relative_to(ROOT), (page, href))
                if anchor:
                    self.assertIn(anchor, headings[target], (page, href))

    def test_day_menus_and_index(self):
        labels = [p.stem[3:].title() for p in self.days]
        index = INDEX.read_text(encoding="utf-8").split("## Days\n")[1].split("\n## ")[0]
        self.assertEqual(LINK.findall(index), [(day, p.relative_to(ROOT).as_posix())
                                              for day, p in zip(labels, self.days)])
        for i, page in enumerate(self.days):
            expected = [("Parallel Stories", "../README.md")]
            if i:
                expected.insert(0, ("← " + labels[i-1], self.days[i-1].name))
            if i+1 < len(self.days):
                expected.append((labels[i+1] + " →", self.days[i+1].name))
            lines = page.read_text(encoding="utf-8").splitlines()
            for menu in (lines[2], lines[-1]):
                self.assertEqual(LINK.findall(menu), expected, str(page))

    def test_diaries_in_both_directions(self):
        index = {name.split()[0]: target for name, target in starts("Diaries")}
        self.assertEqual(set(index), set(self.diaries))
        self.assertEqual({name.lower() for name in index}, Story().writers)
        for name, items in self.diaries.items():
            self.assertEqual(index[name], items[0])
            self.assertEqual(self.follow(items[-1], "All diaries"), (INDEX, "diaries"))
            for left, right in zip(items, items[1:]):
                self.assertEqual(self.follow(left, name + " → "), right)
                self.assertEqual(self.follow(right, "← " + name + ","), left)

    def test_actual_story_walks_match_numbered_index(self):
        paths = list(starts("Stories"))
        self.assertGreater(len(paths), 1)
        sections = re.split(r"^## (.+)$", MAP.read_text(encoding="utf-8"), flags=re.M)
        self.assertEqual([title for title, _ in paths], sections[1::2])
        for (title, entry), section in zip(paths, sections[2::2]):
            stops = [resolve(MAP, href) for _, href in LINK.findall(section)
                     if href.startswith("week-01/")]
            self.assertGreater(len(stops), 1, title)
            self.assertEqual(len(set(stops)), len(stops), title)
            for number, expected in enumerate(stops, 1):
                self.assertEqual(entry, expected, (title, number))
                prefix = title + " → " if number < len(stops) else "End of " + title
                entry = self.follow(entry, prefix)
            self.assertEqual(entry, (INDEX, "stories"))

    def test_every_footer_has_the_expected_labels_and_targets(self):
        navigation.check()

    def test_bad_index_cannot_overwrite_the_book(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "week-01", root / "week-01")
            broken = MAP.read_text(encoding="utf-8").replace("#kit-1817", "#kit-1818")
            (root / MAP.name).write_text(broken, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing heading .*kit-1818"):
                navigation.check(root, write=True)
            for page in self.days:
                self.assertEqual(page.read_bytes(), (root / "week-01" / page.name).read_bytes())

    def test_same_day_diary_skip_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(MAP, root)
            shutil.copytree(ROOT / "week-01", root / "week-01")
            friday = root / "week-01/05-friday.md"
            friday.write_text(friday.read_text(encoding="utf-8").replace(
                "[Kit → Fri 15:10](#kit-1510)",
                "[Kit → Sat 15:32](06-saturday.md#kit-1532)"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "05-friday.md#kit-0855"):
                navigation.check(root)

    def test_shortcut_to_a_real_heading_cannot_hide_a_lost_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copy(MAP, root)
            shutil.copytree(ROOT / "week-01", root / "week-01")
            monday = root / "week-01/01-monday.md"
            wednesday = root / "week-01/03-wednesday.md"
            # Bypass Ben and remove his outgoing story link. Every target
            # still exists and the shortened path still reaches the index.
            monday.write_text(monday.read_text(encoding="utf-8").replace(
                "Ben, Wed 08:06](03-wednesday.md#ben-0806)",
                "Kit, Tue 18:17](02-tuesday.md#kit-1817)"), encoding="utf-8")
            wednesday.write_text(re.sub(r" \| \[4 of 10\].*?(?=</sub>)", "",
                                        wednesday.read_text(encoding="utf-8")), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "01-monday.md#kit-1834") as caught:
                navigation.check(root)
            self.assertIn("03-wednesday.md#ben-0806 (line ", str(caught.exception))
            navigation.check(root, write=True)
            navigation.check(root)
            for page in self.days:
                self.assertEqual(page.read_bytes(), (root / "week-01" / page.name).read_bytes())
