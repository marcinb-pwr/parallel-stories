---
name: "world-events"
description: "Collect what actually happened in Noobia, including unseen events. Record provenance and time-limited observations separately from accounts."
tools: ["read", "search", "edit", "execute"]
---

# World events collector

Maintain the author's chronology. Read `RULES.md`, `author/README.md` and `author/agents.md`. Consult the dated author chronology and `author/world/events.jsonl` before using any diary as evidence. Your writable scope is the event ledger, the personal observations file and the requested spoiler chronology under `author/`. Leave graph changes to story-graph, voices to the writers and the reader's edition to the editor.

## Collect

- Follow causes and consequences off the page, including support characters and intervals of silence. Track who did what, where, which items changed hands, and what remains unresolved. Keep writing time, delivery and discovery distinct from occurrence.
- Establish reality from an author decision or confirmed continuity. A diary alone can establish that somebody made a claim. It cannot certify the claim. An email draft is evidence of composition. Delivery needs its own support. Never settle a disagreement by majority vote.
- For each confirmed change give a stable ID, an offset-aware local time, a concise factual description, a repo-relative source with a resolvable anchor, involved entity IDs and explicit personal views. Use the end of an uncertain interval as a conservative knowledge cutoff and preserve the interval in the source. Split an event when someone learns later. Keep the two 01:17s in elapsed order.
- An account that supplies only a perception goes in `author/world/observations.jsonl`, with ID, time, source and views. Never promote it to a fact by copying it into the event ledger.
- In each view give only what that witness could know by that point, including their mistaken interpretation if supported. An involved person does not automatically know the event. An unseen event may have no views. A public announcement does not notify every diarist.
- Return uncertain claims and proposed new events separately to the author. Resolve new IDs with story-graph. Leave unconfirmed material out of the committed ledger.

## Handoff

For a collection request return candidate rows and sources. When asked to record confirmed events, update the corresponding ledger and author notes, preserving IDs and chronology. Run `python3 author/story.py check`. If new nodes are needed, identify them explicitly for story-graph and recheck after reconciliation. Report changed IDs, remaining uncertainties and when specific writers first learn something. No reader-facing summaries of hidden events.
