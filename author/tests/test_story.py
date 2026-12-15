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
        editors = {"rules-reviewer", "story-graph", "world-events", "cross-references", "polish-writer"}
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
            elif name == "cross-references":
                self.assertEqual(set(tools), {"read", "search", "execute"})
            elif name == "polish-writer":
                self.assertEqual(set(tools), {"read", "search", "edit", "execute"})

    def test_whole_graph_and_every_writer(self):
        self.story.check()
        end = timestamp("2029-10-28T23:59+01:00")
        for writer in self.story.writers:
            self.assertTrue(any(writer in e["views"] for _, e in self.story.through(end)))
            brief = self.story.brief(writer, end, prompt=True)
            self.assertIn("# " + self.story.labels[writer], brief)
            self.assertNotIn("author/spoilers-", brief)
            self.assertNotIn("week-01/", brief)
            self.assertNotIn("pantomime horse", brief.lower())
            self.assertNotIn("buttonhole", brief.lower())

    def test_sending_is_not_receiving(self):
        cutoff = timestamp("2029-10-22T07:46+02:00")
        nina = self.story.brief("nina", cutoff)
        ben = self.story.brief("ben", cutoff)
        self.assertIn("asked Nina for her sofa", ben)
        self.assertNotIn("week apart", nina)
        self.assertNotIn("rent has gone up", ben)
        self.assertIn("rent has gone up", nina)
        before = timestamp("2029-10-22T07:51+02:00")
        after = timestamp("2029-10-22T07:52+02:00")
        self.assertNotIn("week apart", self.story.brief("nina", before))
        self.assertIn("week apart", self.story.brief("nina", after))

    def test_private_accounts_do_not_pass_to_child(self):
        kit = self.story.brief("kit", timestamp("2029-10-22T21:00+02:00"))
        self.assertIn("wardrobe", kit)
        self.assertNotIn("asked for a week", kit)
        self.assertNotIn("pack", kit)
        self.assertNotIn("sofa", kit)

    def test_a_memory_has_its_own_time(self):
        question = timestamp("2029-10-22T09:18+02:00")
        memory = timestamp("2029-10-22T10:10+02:00")
        position = ("switch", "formerly-at", "stair")
        self.assertIn(position, self.story.snapshot("world", question))
        self.assertNotIn(position, self.story.snapshot("june", question))
        self.assertIn(position, self.story.snapshot("june", memory))
        self.assertNotIn("third gap", self.story.brief("june", question))
        self.assertIn("third gap", self.story.brief("june", memory))

    def test_filtered_history_includes_displaced_holder(self):
        after = timestamp("2029-10-26T14:40+02:00")
        before = timestamp("2029-10-26T14:39+02:00")
        for view in ("world", "kit"):
            earlier = list(self.story.graph("moira", view, before, history=True))
            later = list(self.story.graph("moira", view, after, history=True))
            self.assertTrue(any("set journal held-by moira" in line for line in earlier))
            self.assertFalse(any("remove journal held-by moira" in line for line in earlier))
            self.assertTrue(any("remove journal held-by moira" in line for line in later))
            self.assertIn(("journal", "held-by", "kit"), self.story.snapshot(view, after))
        self.assertFalse(any("journal" in line for line in
                             self.story.graph("moira", "vic", after, history=True)))

    def test_a_guess_is_not_an_event(self):
        guess = ("edie", "may-have-returned", "costume")
        self.assertIn(guess, self.story.snapshot("ruth", END))
        self.assertNotIn(guess, self.story.snapshot("world", END))
        self.assertNotIn(guess, self.story.snapshot("edie", END))
        self.assertNotIn("pool attendant", self.story.brief("ruth", END).lower())
        self.assertTrue(any("pool attendant" in line for line in self.story.events("costume")))
        self.assertFalse(any("read-peg" in line for line in self.story.events()))

    def test_clock_fold_uses_elapsed_order(self):
        first = timestamp("2029-10-28T01:17+02:00")
        second = timestamp("2029-10-28T01:17+01:00")
        self.assertEqual((second-first).total_seconds(), 3600)
        self.assertNotIn("without her case", self.story.brief("dev", first))
        self.assertIn("without her case", self.story.brief("dev", second))
        self.assertNotIn("without her case", self.story.brief("gwen", second))
        with self.assertRaises(ValueError):
            timestamp("2029-10-28T01:17")

    def test_luggage_and_passenger_separate(self):
        before = timestamp("2029-10-28T01:17+02:00")
        middle = timestamp("2029-10-28T01:06+01:00")
        after = timestamp("2029-10-28T01:17+01:00")
        carried = ("case", "held-by", "rider")
        for view in ("dev", "world"):
            self.assertIn(carried, self.story.snapshot(view, before))
            self.assertNotIn(carried, self.story.snapshot(view, after))
        self.assertIn(carried, self.story.snapshot("dev", middle))
        self.assertNotIn(carried, self.story.snapshot("world", middle))
        self.assertIn(("case", "at", "left-luggage"), self.story.snapshot("world", after))
        self.assertIn(("case", "at", "station"), self.story.snapshot("dev", after))
        self.assertNotIn("left-luggage", " ".join(self.story.graph(
            "case", view="dev", cutoff=after, history=True)))

    def test_temporary_stay_and_discovery(self):
        before = timestamp("2029-10-25T07:24+02:00")
        after = timestamp("2029-10-25T07:25+02:00")
        stay = ("ben", "staying-at", "flat-3b")
        self.assertIn(stay, self.story.snapshot("world", before))
        self.assertNotIn(stay, self.story.snapshot("world", after))
        self.assertIn(stay, self.story.snapshot("nina", after))
        self.assertNotIn(stay, self.story.snapshot("nina", END))
        self.assertIn(("ruth", "staying-at", "mags-home"), self.story.snapshot("kit", END))
        self.assertIn(("ben", "lives-at", "ben-home"), self.story.snapshot("world", before))

    def test_offstage_does_not_equal_known(self):
        self.assertIn(("replacement-bench", "at", "hospital"), self.story.snapshot(cutoff=END))
        self.assertNotIn(("replacement-bench", "at", "hospital"), self.story.snapshot("june", END))
        self.assertNotIn("hospital", "\n".join(self.story.graph(
            "replacement-bench", view="june", cutoff=END, dot=True)))
        self.assertNotIn("Kay Reed", self.story.brief("edie", END))

    def test_a_private_draft_has_no_automatic_audience(self):
        story = self.story
        self.assertIn("wages twice", story.brief("ruth", END))
        self.assertNotIn("wages twice", story.brief("ben", END))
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
                        **{"from":"sofa", "rel":"at", "to":"laundrette"})

            def replace_last(**updates):
                changes.write_text(original + json.dumps({**edge, **updates}) + "\n",
                                   encoding="utf-8")

            for error, updates in [
                ("cannot change the world", dict(record="read-peg")),
                ("lacks evidence", dict(record="first-night", view="kit")),
                ("Unknown record", dict(record="no-such-event")),
                ("Invalid relationship", dict(record="baseline", to="nowhere")),
                ("Cannot remove", dict(record="outbound", op="remove")),
            ]:
                replace_last(**updates)
                with self.assertRaisesRegex(ValueError, error):
                    Story(root).check()
            event = dict(id="fixture", at="9999-12-01T10:00+01:00", fact="Test move.",
                         involves=["sofa", "laundrette"], source="author/README.md", views={})
            with (folder / "events.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(event) + "\n")
            replace_last()
            updated = Story(root)
            updated.check()
            self.assertIn(("sofa", "at", "laundrette"), updated.snapshot())
            self.assertEqual(updated.snapshot("bea"), self.story.snapshot("bea"))
            self.assertIn(("sofa", "at", "flat-3b"), updated.snapshot(
                cutoff=END))
