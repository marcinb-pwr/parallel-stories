"""Follow the reader's actual Markdown links without imposing a diary schedule."""
import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from story import ROOT, Story, anchors

LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\n]+)\)")
INDEX = ROOT / "README.md"


def resolve(page, href):
    path, _, anchor = href.partition("#")
    return ((page.parent / path).resolve() if path else page), anchor


def starts(section):
    text = INDEX.read_text(encoding="utf-8").split("## " + section + "\n", 1)[1]
    for line in text.lstrip().split("\n\n", 1)[0].splitlines():
        if line.startswith("| ["):
            label, href = LINK.search(line).groups()
            yield label, resolve(INDEX, href)


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {}
        cls.diaries = defaultdict(list)
        for page in sorted((ROOT / "week-01").glob("*.md")):
            text = page.read_text(encoding="utf-8")
            sections = re.split(r"^## (.+)$", text, flags=re.M)
            for title, body in zip(sections[1::2], sections[2::2]):
                name = title.split()[0]
                anchor = title.lower().replace(":", "").replace(" ", "-")
                item = (page, anchor)
                cls.diaries[name].append(item)
                nav = re.search(r"<sub>(.+?)</sub>", body).group(1)
                cls.entries[item] = {label: resolve(page, href) for label, href in LINK.findall(nav)}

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

    def test_diaries_in_both_directions(self):
        index = {name.split()[0]: target for name, target in starts("Diaries")}
        self.assertEqual(set(index), set(self.diaries))
        self.assertEqual({name.lower() for name in index}, Story().writers)
        for name, items in self.diaries.items():
            self.assertEqual(index[name], items[0])
            self.assertNotIn("← " + name, self.entries[items[0]])
            self.assertNotIn(name + " →", self.entries[items[-1]])
            for left, right in zip(items, items[1:]):
                self.assertEqual(self.entries[left][name + " →"], right)
                self.assertEqual(self.entries[right]["← " + name], left)

    def test_story_routes_reach_the_index(self):
        paths = dict(starts("Stories"))
        self.assertGreater(len(paths), 1)
        for title, entry in paths.items():
            seen = set()
            while entry != (INDEX, "stories"):
                self.assertNotIn(entry, seen, (title, entry))
                seen.add(entry)
                links = self.entries[entry]
                forward, end = title + " →", "End of " + title
                self.assertNotEqual(forward in links, end in links, (title, entry))
                entry = links[forward] if forward in links else links[end]
            self.assertGreater(len(seen), 1)
            linked = {item for item, links in self.entries.items()
                      if forward in links or end in links}
            self.assertEqual(seen, linked, title)
