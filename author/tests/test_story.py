"""Run from the repository root with python3 -m unittest discover -s author/tests."""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from story import ROOT, Story, timestamp

END = timestamp("2029-10-28T23:59+01:00")


class StoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = Story()

    def test_roles_match_cast(self):
        profiles = ROOT / ".github" / "agents"
        cast = (ROOT / "CHARACTERS.md").read_text(encoding="utf-8")
        writers = {name.lower() for name in re.findall(r"^### (\w+) ", cast, re.M)}
        editors = {"rules-reviewer", "story-graph", "world-events"}
        self.assertEqual(self.story.writers, writers)
        self.assertEqual({p.name for p in profiles.glob("*.agent.md")},
                         {name + ".agent.md" for name in writers | editors})
        for name in writers | editors:
            text = (profiles / (name + ".agent.md")).read_text(encoding="utf-8")
            # Our YAML frontmatter intentionally uses one JSON literal per field.
            start, front, role = text.split("---", 2)
            self.assertEqual(start, "")
            data = dict(line.split(": ", 1) for line in front.strip().splitlines())
            self.assertEqual(json.loads(data["name"]), name)
            self.assertTrue(json.loads(data["description"]))
            self.assertTrue(0 < len(role.strip()) <= 30000)
            tools = json.loads(data["tools"])
            if name in writers:
                self.assertEqual(tools, ["edit"])
                self.assertIn("author/drafts/" + name + "/", role)
                self.assertIn("[silent]", role)
            elif name == "rules-reviewer":
                self.assertEqual(set(tools), {"read", "search"})

    def test_whole_graph_and_every_writer(self):
        self.story.check()
        end = timestamp("2029-10-28T23:59+01:00")
        for writer in self.story.writers:
            self.assertTrue(any(writer in e["views"] for _, e in self.story.through(end)))
            brief = self.story.brief(writer, end, prompt=True)
            self.assertIn("# " + self.story.labels[writer], brief)
            self.assertNotIn("author/spoilers-", brief)
            self.assertNotIn("week-01/", brief)
            self.assertNotIn("green lace", brief.lower())

    def test_same_text_different_intent(self):
        cutoff = timestamp("2029-10-22T07:46+02:00")
        nina = self.story.brief("nina", cutoff)
        ben = self.story.brief("ben", cutoff)
        self.assertIn("sleep at the flat", ben)
        self.assertNotIn("sleep at the flat", nina)
        self.assertNotIn("rent has gone up", ben)
        self.assertIn("rent has gone up", nina)
        self.assertNotIn("Station Hotel", ben)

    def test_private_accounts_do_not_pass_to_child(self):
        kit = self.story.brief("kit", timestamp("2029-10-22T21:00+02:00"))
        self.assertIn("wardrobe", kit)
        self.assertNotIn("asked for a week", kit)
        self.assertNotIn("pack", kit)
        self.assertNotIn("sofa", kit)

    def test_a_character_can_be_wrong_then_unsure_then_informed(self):
        at = timestamp("2029-10-22T20:00+02:00")
        self.assertIn(("ben", "staying-at", "room-26"), self.story.snapshot("world", at))
        self.assertIn(("ben", "staying-at", "flat-3b"), self.story.snapshot("ruth", at))
        self.assertNotIn("Station Hotel", self.story.brief("ruth", at))
        morning = timestamp("2029-10-24T11:14+02:00")
        self.assertFalse(any(s == "ben" and r == "staying-at"
                             for s, r, _ in self.story.snapshot("ruth", morning)))
        later = timestamp("2029-10-24T11:15+02:00")
        self.assertIn("Station Hotel", self.story.brief("ruth", later))
        self.assertNotIn("Room 26", self.story.brief("ruth", later))

    def test_clock_fold_uses_elapsed_order(self):
        first = timestamp("2029-10-28T01:17+02:00")
        second = timestamp("2029-10-28T01:17+01:00")
        self.assertEqual((second-first).total_seconds(), 3600)
        self.assertNotIn("two nets of nine", self.story.brief("dev", first))
        self.assertIn("two nets of nine", self.story.brief("dev", second))
        self.assertNotIn("two nets of nine", self.story.brief("gwen", second))
        self.assertEqual([k for k, _ in self.story.through(second) if k.startswith("sun-")],
                         ["sun-first", "sun-buy", "sun-clock", "sun-second"])
        with self.assertRaises(ValueError):
            timestamp("2029-10-28T01:17")

    def test_moves_and_access(self):
        def sofa(time):
            return [o for s, r, o in self.story.snapshot("world", timestamp(time))
                    if s == "sofa" and r == "at"]
        self.assertEqual(sofa("2029-10-22T17:35+02:00"), ["flat-3b"])
        self.assertEqual(sofa("2029-10-22T17:41+02:00"), ["bell-stop"])
        self.assertEqual(sofa("2029-10-22T19:25+02:00"), ["dry-arch"])
        self.assertEqual(sofa("2029-10-27T09:00+02:00"), ["laundrette"])
        self.assertEqual({s for s, r, o in self.story.snapshot(cutoff=END) if r == "has-key-to"
                          and o == "flat-3b"}, {"nina", "gwen"})

    def test_offstage_does_not_equal_known(self):
        self.assertIn(("replacement-bench", "at", "hospital"), self.story.snapshot(cutoff=END))
        self.assertNotIn(("replacement-bench", "at", "hospital"), self.story.snapshot("june", END))
        self.assertNotIn("hospital", "\n".join(self.story.graph(
            "replacement-bench", view="june", cutoff=END, dot=True)))
        self.assertTrue(any("green lace" in line for line in self.story.events("nico")))
        self.assertFalse(any("tue-ruth" in line for line in self.story.events()))

    def test_a_published_view_has_no_automatic_audience(self):
        story = self.story
        self.assertIn("hands and no faces", story.brief("bea", END))
        self.assertNotIn("hands and no faces", story.brief("kit", END))
        with self.assertRaises(ValueError):
            story.brief("world", END)
        with self.assertRaises(ValueError):
            story.brief("bea", None)

    def test_invalid_changes_fail_and_valid_future_edits_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for path in (".github", "author", "week-01"):
                shutil.copytree(ROOT / path, root / path)
            shutil.copy(ROOT / "CHARACTERS.md", root)
            folder = root / "author" / "world"
            changes = folder / "changes.jsonl"
            original = changes.read_text(encoding="utf-8")
            edge = dict(record="fixture", view="world", op="set",
                        **{"from":"sofa", "rel":"at", "to":"flat-3b"})

            def replace_last(**updates):
                changes.write_text(original + json.dumps({**edge, **updates}) + "\n",
                                   encoding="utf-8")

            for error, updates in [
                ("cannot change the world", dict(record="tue-ruth")),
                ("lacks evidence", dict(record="mon-hotel", view="kit")),
                ("Unknown record", dict(record="no-such-event")),
                ("Invalid relationship", dict(record="baseline", to="nowhere")),
                ("Cannot remove", dict(record="sun-open", op="remove")),
            ]:
                replace_last(**updates)
                with self.assertRaisesRegex(ValueError, error):
                    Story(root).check()
            event = dict(id="fixture", at="9999-12-01T10:00+01:00", fact="Test move.",
                         involves=["sofa", "flat-3b"], source="author/README.md", views={})
            with (folder / "events.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(event) + "\n")
            replace_last()
            updated = Story(root)
            updated.check()
            self.assertIn(("sofa", "at", "flat-3b"), updated.snapshot())
            self.assertEqual(updated.snapshot("bea"), self.story.snapshot("bea"))
            self.assertIn(("sofa", "at", "laundrette"), updated.snapshot(
                cutoff=END))
