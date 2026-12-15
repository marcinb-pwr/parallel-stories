"""Check the Polish reading paths against Week 01. Only the Polish footers and path index are generated."""
import argparse
from collections import defaultdict
from pathlib import Path

from navigation import Entry, footers, read_entries, read_paths
from story import ROOT, require

DAYS = [
    ("poniedzialek", "Poniedziałek", "pon."),
    ("wtorek", "Wtorek", "wt."),
    ("sroda", "Środa", "śr."),
    ("czwartek", "Czwartek", "czw."),
    ("piatek", "Piątek", "pt."),
    ("sobota", "Sobota", "sob."),
    ("niedziela", "Niedziela", "niedz."),
]
TITLES = {
    "Half past five": "Wpół do szóstej",
    "Three nights": "Trzy noce",
    "The last couple": "Ostatnia para",
    "Take two": "Ujęcie drugie",
    "The long way back": "Dłuższą drogą",
    "Two singles": "Dwa w jedną stronę",
    "The good side": "Z lepszej strony",
    "From the front row": "Z pierwszego rzędu",
    "An extra turn": "Jeszcze jeden ruch",
}


def day_file(day):
    return Path("tydzien-01") / f"{day:02}-{DAYS[day-1][0]}.md"


def day_menu(day):
    parts = ["[Historie równoległe](../README.md)"]
    if day > 1:
        parts.insert(0, f"[← {DAYS[day-2][1]}]({day_file(day-1).name})")
    if day < len(DAYS):
        parts.append(f"[{DAYS[day][1]} →]({day_file(day+1).name})")
    return " · ".join(parts)


class PolishEntry(Entry):
    @property
    def when(self):
        day = int(self.page.stem[:2])
        return f"{DAYS[day-1][2]} {self.time}"


def reading_order(root):
    pages = {file.relative_to(root): file.read_text(encoding="utf-8").splitlines()
             for file in sorted((root / "week-01").glob("*.md"))}
    source = read_entries(pages)
    routes = read_paths((root / "STORIES.md").read_text(encoding="utf-8"), source)
    require(routes.keys() == TITLES.keys(), "Review the Polish story titles")
    entries = {}
    for ref, entry in source.items():
        time = entry.time.replace(" first", " po raz pierwszy").replace(" second", " po raz drugi")
        page = day_file(int(entry.page.stem[:2]))
        entries[ref] = PolishEntry(page, entry.name, time, entry.line)
    return entries, {TITLES[key]: [entries[s.ref] for s in route] for key, route in routes.items()}


def story_index(routes):
    lines = ["# Historie krok po kroku", "",
             "[Wróć do książki](README.md) · [Wybierz dziennik](README.md#dzienniki)", "",
             "Zacznij od dowolnego numeru. Numery biegną po kolei, daty czasem się cofają. "
             "W niedzielę pierwsza w nocy wybija dwa razy."]
    for title, route in routes.items():
        lines.extend(["", "## " + title, ""])
        for i, stop in enumerate(route, 1):
            lines.append(f"{i}. [{stop.name} · {stop.when}]({stop.ref})")
    lines.extend(["", "[Wróć do książki](README.md) · [English](../STORIES.md)", ""])
    return "\n".join(lines)


def check(root=ROOT, write=False):
    """Match by day and heading. Never use English line numbers to edit Polish."""
    entries, routes = reading_order(root)
    expected = footers(entries, routes,
                       diaries_link="[Wszystkie dzienniki](../README.md#dzienniki)",
                       position_link="[{i} z {total}](../HISTORIE.md#{slug})",
                       end_link="[Koniec historii „{title}”](../README.md#historie)")
    by_day = defaultdict(list)
    for entry in entries.values():
        by_day[entry.page].append(entry)
    folder = root / "pl"
    pages = set((folder / "tydzien-01").glob("*.md"))
    require(pages == {folder / page for page in by_day}, "Polish and English days differ")
    updates = {}
    problems = []
    for page, items in by_day.items():
        path = folder / page
        lines = path.read_text(encoding="utf-8").splitlines()
        day = int(page.stem[:2])
        title = f"# {DAYS[day-1][1]} · {21+day} października 2029"
        require(lines and lines[0] == title, f"{page} expected {title}")
        require(len(lines) > 2 and lines[2] == lines[-1] == day_menu(day), f"{page} wrong day menu")
        starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
        require(len(starts) == len(items), f"{page} expected {len(items)} fragments")
        for item, start, end in zip(items, starts, starts[1:] + [len(lines)]):
            require(lines[start] == f"## {item.name} {item.time}", f"{item.ref} wrong heading")
            slots = [j for j in range(start+1, end) if lines[j].startswith("<sub>")]
            require(len(slots) == 1 and lines[slots[0]].endswith("</sub>"),
                    f"{item.ref} needs one navigation footer")
            slot = slots[0]
            body = "\n".join(lines[start+1:slot]).strip()
            require(body.startswith("*") and "\n\n" in body, f"{item.ref} missing cue or text")
            if lines[slot] != expected[item]:
                problems.append(f"{item.ref} expected {expected[item]}\n  found {lines[slot]}")
                lines[slot] = expected[item]
                updates[path] = lines
    index = folder / "HISTORIE.md"
    content = story_index(routes)
    index_changed = not index.exists() or index.read_text(encoding="utf-8") != content
    if index_changed:
        problems.append("pl/HISTORIE.md differs from the reviewed reading order")
    if problems and not write:
        raise ValueError("\n".join(problems))
    for path, lines in updates.items():
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if index_changed:
        index.write_text(content, encoding="utf-8")
    return f"Polish edition checked against {len(entries)} English fragments and {len(routes)} paths"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Refresh Polish footers and story index")
    args = parser.parse_args()
    try:
        print(check(write=args.write))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
