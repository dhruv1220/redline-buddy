# Free eval audit — 1 week, 50 documents

**The offer:** we score your document agent on your own documents and hand
you the failure report — the 10 worst failures, with traces — for free.
One week, no sales call required to get the report.

## Who it is for

Teams with a document agent in production (or about to ship one) that reads,
summarises, extracts from, or acts on contracts, invoices, policies, or
claims — and who cannot answer, with evidence, "is it right?"

## What you send

50 of your documents (contracts, or whatever your agent processes), plus
your agent's output for each one: the findings, extractions, or decisions
it produced. Or, if you prefer, run the harness yourself — see below.

## What you get back

- A scored report: precision / recall / F1 per case, exact-match pass rate,
  and the headline score — against a golden set built from your documents
  plus our contract golden set.
- The 10 worst failures, with traces: what the agent missed, what it
  hallucinated, and the exact document language involved.
- A per-rule breakdown: which kinds of risk your agent systematically
  misses — the failing set, not a single number.
- A one-page read on what to fix first (prompt, retrieval, rules, or
  human-in-the-loop), and whether a standing quality gate would catch the
  next regression before it ships.

## How it runs (local-first)

Two options, your choice:

1. **You run it.** Install the harness, run `redline eval` with your
   agent's outputs, and send us only the scored report. Your documents
   never leave your machine.
2. **We run it.** You send the 50 documents + agent outputs; we run the
   eval and return the report within 5 working days. Documents are deleted
   after the audit; nothing is retained, and nothing is used to train
   anything.

## What happens after

Nothing, unless you ask. If the report is useful and you want the gate
standing up — the harness wired into your CI so a bad agent change fails
the build before it ships — that is the paid part: a self-hosted licence
or a per-evaluated-document price. The audit itself is free either way,
and the report is yours to keep.

## To book

Open an issue on the repo, or email the maintainer (see the repo README).
Say how many documents your agent processes a month and what it does with
them; we will confirm the slot and the document format.
