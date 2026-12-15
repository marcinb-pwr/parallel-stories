# Writing with the Noobia agents

*Author workspace · Contains week one spoilers*

Seventeen [GitHub Copilot custom agents](https://docs.github.com/en/copilot/reference/custom-agents-configuration) live in `.github/agents/`. Select an agent by name in a client that supports repository agents. They run when invoked. There is no publishing job, timer or requirement to call every writer.

## Try one exchange twice

From the repository root, use Python 3.10 or later. The scripts use the standard library.

```sh
python3 author/story.py brief nina --at 2029-10-22T07:46+02:00
python3 author/story.py brief ben  --at 2029-10-22T07:46+02:00
```

Open a fresh task for each writer. Give **nina** the first output and **ben** the second. Ask both the same question.

> What, if anything, do you put in writing in the next five minutes? Return just what survives.

Read the two replies together. Neither writer needs to see the other’s account. For another coding client, add `--prompt` to print the same agent’s instructions with the personal brief.

Writers have the edit tool for new drafts when explicitly requested. They normally return text or an editorial `[silent]` marker. Keep proposals and silence markers out of the book. Tools and instructions limit accidental spoilers, but a public repository and inherited chat history cannot guarantee secrecy. Use separate tasks, with no shared transcript or attached author notes.

## Who does what

| Choose | Give them | Expect |
| --- | --- | --- |
| [world-events](../.github/agents/world-events.agent.md) | An author decision, a time window or new material to reconcile | Confirmed occurrences, personal observations and unresolved claims kept apart |
| [story-graph](../.github/agents/story-graph.agent.md) | A change, entity ID or writer and cutoff | Updated relationships, a history or one limited brief |
| One or more writers below | Each writer’s own brief and any of their earlier material you want carried forward | Whatever they would leave behind, in whatever medium fits |
| [rules-reviewer](../.github/agents/rules-reviewer.agent.md) | Drafts, their proposed placement and reading paths | Independent findings against [all eight rules](../RULES.md), with evidence and the smallest useful fixes |
| [cross-references](../.github/agents/cross-references.agent.md) | A reported jump, a screenshot or a proposed change to the paths | Expected and actual stops, skipped entries and a trace of any deliberate jump |
| [polish-writer](../.github/agents/polish-writer.agent.md) | The reviewed English revision and the scope to translate | A literary Polish edition with the same fragments and reading paths, plus editorial notes on important choices |

| Writer | Writer | Writer |
| --- | --- | --- |
| [nina](../.github/agents/nina.agent.md) · Nina Baran | [ben](../.github/agents/ben.agent.md) · Ben Moss | [sal](../.github/agents/sal.agent.md) · Sal Haddad |
| [leon](../.github/agents/leon.agent.md) · Leon Park | [ruth](../.github/agents/ruth.agent.md) · Ruth Moss | [kit](../.github/agents/kit.agent.md) · Kit Moss |
| [june](../.github/agents/june.agent.md) · June Park | [bea](../.github/agents/bea.agent.md) · Bea Costa | [dev](../.github/agents/dev.agent.md) · Dev Shah |
| [gwen](../.github/agents/gwen.agent.md) · Gwen Okafor | [vic](../.github/agents/vic.agent.md) · Vic Russo | [edie](../.github/agents/edie.agent.md) · Edie Lowe |

For a new incident, let **world-events** collect the facts and **story-graph** reconcile any changes. Give the relevant writers separate briefs. If somebody drafts a message, the recipient learns nothing until delivery is established. Record delivery and refresh just that person’s brief. Have **rules-reviewer** read the pieces in more than one order before editing the reader’s edition. The editor decides which proposals become events and which words appear in the book.

## Translate a reviewed edition

Select **polish-writer** after editorial review. The [Polish book](../pl/README.md) follows the [reviewed English Week 01](https://github.com/marcinb-pwr/parallel-stories/commit/81d41fe466562a3cd4b9f43248a43e7cf525e897). For a later pass, give the writer the approved revision and the scope. With that revision checked out, you can use the following brief.

> Przeczytaj cały zatwierdzony tydzień. Zaktualizuj polskie wydanie w `pl/` tam, gdzie zmienił się oryginał. Sprawdź każdy zmieniony fragment w jego dzienniku i we wszystkich historiach, do których należy. W odpowiedzi opisz krótko, gdzie i dlaczego warto było odejść od dosłowności.

Judge a departure by what the reader can hear or deduce. Gwen’s awkward Scrabble tile becomes Ź because Polish Scrabble has no Q. Leon asks “Ile ścinamy?” in the language of a barber at work. Read the next line before judging his first one. Keep such notes here or in the editorial conversation.

The prose, headings, day menus and starting links are edited by hand. Keep each fragment under its writer and time in `pl/tydzien-01/`. Use “po raz pierwszy” and “po raz drugi” for the repeated hour. Leave one `<sub></sub>` slot below each new entry. The Polish titles in [polish.py](polish.py) pair the two editions.

Run `python3 -B author/polish.py --write` to refresh the Polish footers and [numbered paths](../pl/HISTORIE.md) from the English reading order. Then check both editions below. The checks can find a skipped fragment. Changes of meaning, voice or emphasis still need a reader.

## Check a reported skip

Ask **cross-references** to trace the link from a heading, URL or screenshot. A diary follows each successive piece by one writer. A story follows the editor’s [numbered paths](../STORIES.md). The number in a footer opens the list at the current story. A Friday link can go straight to Sunday if the story already visited Saturday. A reachable heading can also be the wrong destination.

The agent runs on request. The [Cross-references workflow](../.github/workflows/cross-references.yml) runs the mechanical checks on pull requests and pushes to main. It has read access and makes no edits.

To check locally, run these from the root.

```sh
python3 -B author/navigation.py
python3 -B author/polish.py
python3 -B author/story.py check
python3 -B -m unittest discover -s author/tests
```

When editing Week 01, put one `<sub></sub>` placeholder after each new fragment. Keep its heading in elapsed order, including “first” and “second” for the repeated hour. Edit the numbered lists only when the intended story order changes. Some pieces are reachable through days and diaries alone.

Run `python3 -B author/navigation.py --write` to rebuild the footers from those headings and lists. Check the diff, update the starting links in the README if necessary, then repeat the checks. The command leaves the index, manuscript text and world records alone. Compare a changed list with the previous edition so a simultaneous omission in the index and the footers gets a human review.

## Ask the graph

```sh
python3 author/story.py events case
python3 author/story.py graph case --history
python3 author/story.py graph flat-3b --at 2029-10-28T13:00+01:00
python3 author/story.py graph case --at 2029-10-28T01:17+01:00
python3 author/story.py graph case --at 2029-10-28T01:17+01:00 --as dev
```

The last two queries give different answers. The world puts the suitcase in a locker. Dev last saw it at the station. When the woman returns without it he can drop the claim that she is carrying it. He still has no way to locate it more precisely. A missing relationship means **unknown**. A personal view can be wrong or out of date.

Leave out the entity ID to inspect all relationships. Add `--dot` for a Graphviz diagram. For example, with Graphviz installed, run `python3 author/story.py graph flat-3b --dot | dot -Tsvg -o flat.svg`. The graph is rebuilt from the records on every invocation.

## Recording changes

These are the four editable records. Keep one JSON object per line in each JSONL file. Use stable lowercase IDs with hyphens.

- [nodes.json](world/nodes.json) gives each person, place and item one neutral display name. Supporting characters have identities even when they never write.
- [events.jsonl](world/events.jsonl) records confirmed occurrences. Each has an `id`, `at`, `fact`, `source`, `involves` and `views`. Use a source in the author material or cast. The list of related entities grants nobody knowledge. Leave `views` empty for an unseen event.
- [observations.jsonl](world/observations.jsonl) records who learnt, inferred or remembered something, with `id`, `at`, `source` and `views`. A view is a short second-person brief keyed by writer ID. This file may cite a diary. Its rows can update only personal graphs.
- [changes.jsonl](world/changes.jsonl) records directed relationships. Each change names the evidence in `record`, one `view` (world or a writer), an `op` and the triple `from`, `rel`, `to`. Personal changes need that writer’s view on the source record. The cast baseline supplies the initial relationships.

Here are two changes to the record of who is carrying the case. Dev finds out later.

```jsonl
{"record":"locker","view":"world","op":"remove","from":"case","rel":"held-by","to":"rider"}
{"record":"return","view":"dev","op":"remove","from":"case","rel":"held-by","to":"rider"}
```

Use `set` for a single current value of `at`, `held-by`, `lives-at` or `staying-at`. Use `add` for other relationships and `remove` to end a specific edge. Keep earlier records when things change. History shows the removal of the old relationship when a set replaces it, even in a query for the previous holder. Each view advances independently. Leave possibilities open. Ruth’s guess about who found her swimming costume changes only her view.

Order events and observations by elapsed time. At equal timestamps, confirmed events come first, then observations, each in file order. Changes for one record replay in file order. The cutoff is inclusive. We use **+02:00** before Sunday’s clock change and **+01:00** afterwards as an editorial convention. The two local readings of 01:17 are one hour apart.

In this edition, `at` means **established by**. Consult the [chronology](spoilers-week-01.md) for intervals. Where a source gives only a day or month, we generally use its end. These cutoffs avoid giving someone early knowledge. They do not claim a precise minute of occurrence. Keep later discoveries in their own records.

After changing a record, run both checks and compare the affected views. The checks verify structure and history. The reviewer still needs to judge whether a person could actually know what a brief says.

```sh
python3 author/story.py check
python3 -B -m unittest discover -s author/tests
```

[Back to author notes](README.md)
