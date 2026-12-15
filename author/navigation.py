"""Check the edition's navigation. Only --write replaces existing <sub> footers."""
import argparse
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from story import ROOT, require

HEADING = re.compile(r"## (\w+) (([0-2]\d):([0-5]\d)(?: (first|second))?)")
STOP = re.compile(r"(\d+)\. \[([^\]]+)\]\(([^)]+)\)")


@dataclass(frozen=True)
class Entry:
    page: Path
    name: str
    time: str
    line: int

    @property
    def anchor(self):
        return self.name.lower() + "-" + self.time.replace(":", "").replace(" ", "-")

    @property
    def ref(self):
        return f"{self.page.as_posix()}#{self.anchor}"

    @property
    def when(self):
        return self.page.stem[3:6].title() + " " + self.time

    def link(self, label, target):
        page = "" if target.page == self.page else target.page.name
        return f"[{label}]({page}#{target.anchor})"


def read_entries(pages):
    """Derive diary order from headings, independently of any outgoing link."""
    entries = {}
    previous = None
    for page, lines in pages.items():
        require(lines, f"{page} is empty")
        date = datetime.strptime(lines[0], "# %A · %d %B %Y")
        require(date.strftime("%A").lower() == page.stem[3:]
                and lines[0].startswith("# " + date.strftime("%A") + " ·"),
                f"{page} has a different weekday from its date")
        pending = None
        for number, line in enumerate(lines, 1):
            where = f"{page}:{number}"
            if line.startswith("## "):
                require(pending is None, f"{where} previous fragment lacks a footer")
                match = HEADING.fullmatch(line)
                require(match, f"{where} invalid fragment heading {line}")
                name, time, hour, minute, fold = match.groups()
                repeated = date.date().isoformat() == "2029-10-28" and hour == "01"
                require(int(hour) < 24 and repeated == bool(fold), f"{where} ambiguous time {time}")
                key = (date, hour, fold == "second", minute)
                require(previous is None or previous <= key, f"{where} out of elapsed order")
                previous = key
                pending = name, time
            elif line.startswith("<sub>"):
                require(pending and line.endswith("</sub>"), f"{where} unexpected footer")
                item = Entry(page, *pending, number)
                require(item.ref not in entries, f"{where} duplicate {item.ref}")
                entries[item.ref] = item
                pending = None
        require(pending is None, f"{page} last fragment lacks a footer")
    return entries


def read_paths(index, entries):
    """The numbered reader index is the editor's record of intended story order."""
    routes = {}
    for section in re.split(r"^## ", index, flags=re.M)[1:]:
        title, *lines = section.strip().splitlines()
        require(title not in routes, f"Repeated story {title}")
        route = routes[title] = []
        for line in lines:
            if not line or line.startswith("[Back to the book]"):
                continue
            match = STOP.fullmatch(line)
            require(match, f"{title} invalid stop {line}")
            number, label, ref = match.groups()
            where = f"{title} stop {number}"
            require(int(number) == len(route) + 1, f"{where} out of sequence")
            require(ref in entries, f"{where} missing heading {ref}")
            item = entries[ref]
            require(item not in route, f"{where} repeats {ref}")
            require(label == f"{item.name} · {item.when}", f"{where} label disagrees with {ref}")
            route.append(item)
        require(len(route) >= 2, f"{title} has too few stops")
    require(routes, "No story paths found")
    return routes


def footers(entries, routes, *, diaries_link="[All diaries](../README.md#diaries)",
            position_link="[{i} of {total}](../STORIES.md#{slug})",
            end_link="[End of {title}](../README.md#stories)"):
    rows = defaultdict(list)
    diaries = defaultdict(list)
    for item in entries.values():
        diaries[item.name].append(item)
    for name, diary in diaries.items():
        for i, item in enumerate(diary):
            links = []
            if i:
                prev = diary[i - 1]
                links.append(item.link(f"← {name}, {prev.when}", prev))
            if i + 1 < len(diary):
                following = diary[i + 1]
                links.append(item.link(f"{name} → {following.when}", following))
            else:
                links.append(diaries_link)
            rows[item].append(" · ".join(links))

    for title, route in routes.items():
        slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
        for i, item in enumerate(route, 1):
            position = position_link.format(i=i, total=len(route), slug=slug)
            if i == len(route):
                link = end_link.format(title=title)
            else:
                target = route[i]
                link = item.link(f"{title} → {target.name}, {target.when}", target)
            rows[item].append(f"{position} · {link}")
    return {entry: "<sub>" + " | ".join(row) + "</sub>" for entry, row in rows.items()}


def check(root=ROOT, write=False):
    pages = {file.relative_to(root): file.read_text(encoding="utf-8").splitlines()
             for file in sorted((root / "week-01").glob("*.md"))}
    entries = read_entries(pages)
    routes = read_paths((root / "STORIES.md").read_text(encoding="utf-8"), entries)
    problems = []
    changed = set()
    for item, expected in footers(entries, routes).items():
        lines = pages[item.page]
        actual = lines[item.line - 1]
        if expected != actual:
            problems.append(f"{item.ref} (line {item.line})\n  expected {expected}\n  found    {actual}")
            changed.add(item.page)
            lines[item.line - 1] = expected
    if problems and not write:
        raise ValueError("\n".join(problems))
    for page in sorted(changed):
        (root / page).write_text("\n".join(pages[page]) + "\n", encoding="utf-8")
    result = (f"{len(entries)} fragments, {len({s.name for s in entries.values()})} diaries, "
              f"{len(routes)} stories, {sum(map(len, routes.values()))} story stops")
    return result + (f", {len(problems)} footers updated" if write else " checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh navigation footers only")
    args = parser.parse_args()
    try:
        print(check(write=args.write))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
