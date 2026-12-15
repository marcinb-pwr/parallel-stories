"""Read the author ledger and replay its separate world and personal graphs."""
import argparse
import json
import re
from collections import defaultdict
from datetime import datetime
from heapq import merge
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SINGLE = {"at", "held-by", "lives-at", "staying-at"}
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(
        r"\d{4}-\d\d-\d\dT\d\d:\d\d[+-]\d\d:\d\d", value
    ), f"Expected a local minute and UTC offset, got {value!r}")
    return datetime.fromisoformat(value)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Repeated JSON key {key!r}")
        result[key] = value
    return result


def rows(path, fields):
    for line, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            row = json.loads(raw, object_pairs_hook=unique)
            require(isinstance(row, dict) and set(row) == set(fields.split()),
                    f"Expected fields {fields}")
            yield row
        except ValueError as error:
            raise ValueError(f"{path.name} line {line} — {error}") from error


def anchors(path):
    # Source links use simple, unique Markdown headings in this project.
    for title in re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M):
        yield re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")


def change(edges, row):
    """Apply one change and return any previous edge displaced by a set."""
    subject, rel, obj = row["from"], row["rel"], row["to"]
    key = subject, rel, obj
    op = row["op"]
    displaced = None
    if op == "remove":
        require(key in edges, f"Cannot remove missing edge {row}")
        del edges[key]
        return
    if rel in SINGLE:
        require(op == "set", f"Use set for {rel} in {row}")
        for old in list(edges):
            if old[:2] == key[:2]:
                if old != key:
                    displaced = old
                del edges[old]
    else:
        require(op == "add", f"Use add for {rel} in {row}")
        require(key not in edges, f"Repeated edge {row}")
    edges[key] = row["record"]
    return displaced


class Story:
    def __init__(self, root=ROOT):
        self.root = root
        folder = root / "author" / "world"
        self.labels = {}
        self.kinds = {}
        groups = json.loads((folder / "nodes.json").read_text(encoding="utf-8"),
                            object_pairs_hook=unique)
        require(set(groups) == {"person", "place", "item"}, "Expected person, place and item groups")
        for kind, group in groups.items():
            for node, label in group.items():
                require(ID.fullmatch(node) and node not in self.labels and node != "world",
                        f"Duplicate or invalid node {node}")
                require(isinstance(label, str) and label.strip(), f"Missing label for {node}")
                self.labels[node], self.kinds[node] = label, kind

        profiles = root / ".github" / "agents"
        self.writers = {key for key in groups["person"] if (profiles / (key + ".agent.md")).is_file()}
        self.records = {}
        sources = {}
        previous = None
        events = rows(folder / "events.jsonl", "id at fact source involves views")
        observations = rows(folder / "observations.jsonl", "id at source views")
        for e in merge(events, observations, key=lambda x: timestamp(x["at"])):
            name = e["id"]
            require(ID.fullmatch(name) and name not in self.records, f"Duplicate or invalid event {name}")
            time = timestamp(e["at"])
            require(previous is None or time >= previous, f"{name} out of elapsed order")
            previous = time
            if "fact" in e:
                require(isinstance(e["fact"], str) and e["fact"].strip(), f"{name} lacks an event")
                nodes = e["involves"]
                require(isinstance(nodes, list) and nodes and len(nodes) == len(set(nodes)),
                        f"Check entity list at {name}")
                for node in nodes:
                    require(node in self.labels, f"{name} unknown entity {node}")
            else:
                require(e["views"], f"{name} lacks an observation")
            require(isinstance(e["views"], dict), f"{name} needs a views object")
            for who, text in e["views"].items():
                require(who in self.writers and isinstance(text, str) and text.strip(),
                        f"{name} invalid observation for {who}")
            file, _, fragment = e["source"].partition("#")
            path = (root / file).resolve()
            require(root.resolve() in path.parents and path.suffix == ".md" and path.is_file(),
                    f"{name} missing source {file}")
            if "fact" in e:
                require(path == (root / "CHARACTERS.md").resolve() or
                        path.is_relative_to((root / "author").resolve()),
                        f"{name} needs an author source for a world fact")
            if fragment:
                if path not in sources:
                    sources[path] = set(anchors(path))
                require(fragment in sources[path], f"{name} missing heading {fragment}")
            self.records[name] = e

        self.changes = defaultdict(list)
        for row in rows(folder / "changes.jsonl", "record view op from rel to"):
            name, view = row["record"], row["view"]
            require(name in self.records, f"Unknown record {name}")
            if view == "world":
                require("fact" in self.records[name], f"Observation {name} cannot change the world")
            else:
                require(view in self.writers and
                        (name == "baseline" or view in self.records[name]["views"]),
                        f"{view} lacks evidence at {name}")
            require(ID.fullmatch(row["rel"]) and row["from"] in self.labels
                    and row["to"] in self.labels, f"Invalid relationship {row}")
            self.changes[name].append(row)

    def through(self, cutoff):
        for name, event in self.records.items():
            if cutoff and timestamp(event["at"]) > cutoff:
                break
            yield name, event

    def snapshot(self, view="world", cutoff=None):
        require(view == "world" or view in self.writers, f"Unknown view {view}")
        edges = {}
        for name, _ in self.through(cutoff):
            for row in self.changes.get(name, []):
                if row["view"] == view:
                    change(edges, row)
        return edges

    def check(self):
        for view in sorted(self.writers | {"world"}):
            self.snapshot(view)
        confirmed = sum("fact" in record for record in self.records.values())
        return (f"{len(self.labels)} nodes, {confirmed} events, "
                f"{len(self.records) - confirmed} observation records, "
                f"{sum(map(len, self.changes.values()))} changes, {len(self.writers)} personal views")

    def events(self, node=None, cutoff=None):
        if node:
            require(node in self.labels, f"Unknown node {node}")
        for key, record in self.through(cutoff):
            if "fact" in record and (not node or node in record["involves"]):
                yield f"{record['at']}  {key}  {record['fact']}  [{record['source']}]"

    def brief(self, who, cutoff, prompt=False):
        require(who in self.writers and cutoff is not None, "A named writer and cutoff are required")
        parts = []
        if prompt:
            path = self.root / ".github" / "agents" / (who + ".agent.md")
            parts.append(path.read_text(encoding="utf-8").split("---", 2)[2].strip())
        parts += [f"Personal brief for {self.labels[who]} through {cutoff.isoformat(timespec='minutes')}",
                  "Your recorded understanding may be incomplete or mistaken."]
        for s, rel, obj in sorted(self.snapshot(who, cutoff)):
            parts.append(f"- {self.labels[s]} / {rel.replace('-', ' ')} / {self.labels[obj]}")
        parts.append("\nWhat reached you, in elapsed order")
        for _, event in self.through(cutoff):
            if who in event["views"]:
                parts.append(f"- By {event['at']} — {event['views'][who]}")
        return "\n".join(parts)

    def graph(self, node=None, view="world", cutoff=None, history=False, dot=False):
        if node:
            require(node in self.labels, f"Unknown node {node}")
        if history:
            require(view == "world" or view in self.writers, f"Unknown view {view}")
            # Replay before filtering. The old holder may only occur on the
            # displaced edge, never in the record assigning the new holder.
            edges = {}
            for name, event in self.through(cutoff):
                for row in self.changes.get(name, []):
                    if row["view"] != view:
                        continue
                    ref = " " + name if view == "world" else ""
                    old = change(edges, row)
                    if old and (not node or node in (old[0], old[2])):
                        yield f"{event['at']}{ref}  remove {' '.join(old)}"
                    if not node or node in (row["from"], row["to"]):
                        yield (f"{event['at']}{ref}  {row['op']} "
                               f"{row['from']} {row['rel']} {row['to']}")
            return

        edges = self.snapshot(view, cutoff)
        selected = [(s, r, o) for s, r, o in sorted(edges) if not node or node in (s, o)]
        if dot:
            yield 'digraph Story {'
            yield '  rankdir=LR'
            for key in sorted({key for s, _, o in selected for key in (s,o)}):
                shape = {"person": "ellipse", "place": "box", "item": "note"}[self.kinds[key]]
                label = json.dumps(self.labels[key], ensure_ascii=False)
                yield f'  "{key}" [label={label}, shape={shape}]'
            for s, r, o in selected:
                yield f'  "{s}" -> "{o}" [label="{r}"]'
            yield '}'
        else:
            for s, r, o in selected:
                suffix = f"  [{edges[s, r, o]}]" if view == "world" else ""
                yield f"{s} {r} {o}{suffix}"
            if not selected:
                yield "No recorded relationship in this view."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check", help="Validate sources, observations and every graph")
    events = sub.add_parser("events", help="Author chronology, optionally filtered by entity")
    events.add_argument("node", nargs="?")
    events.add_argument("--at", type=timestamp)
    brief = sub.add_parser("brief", help="Build one writer's limited context")
    brief.add_argument("writer")
    brief.add_argument("--at", required=True, type=timestamp)
    brief.add_argument("--prompt", action="store_true", help="Include the writer's GitHub agent role")
    graph = sub.add_parser("graph", help="Inspect relationships at a point in time")
    graph.add_argument("node", nargs="?")
    graph.add_argument("--as", dest="view", default="world")
    graph.add_argument("--at", type=timestamp)
    mode = graph.add_mutually_exclusive_group()
    mode.add_argument("--history", action="store_true")
    mode.add_argument("--dot", action="store_true", help="Output a Graphviz diagram")
    args = parser.parse_args()
    try:
        story = Story()
        if args.action == "check":
            print(story.check())
        elif args.action == "events":
            for line in story.events(args.node, args.at):
                print(line)
        elif args.action == "brief":
            print(story.brief(args.writer, args.at, args.prompt))
        else:
            for line in story.graph(args.node, args.view, args.at, args.history, args.dot):
                print(line)
    except (ValueError, OSError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
