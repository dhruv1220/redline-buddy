# redline-buddy

**Local-first evals + quality gates for document agents.** Score any agent
that reads, extracts from, or acts on documents — against golden datasets,
with a failure report — and fail the build when the score drops. No data
leaves your machine.

```bash
pip install redline-buddy
redline eval evals/golden/contract-v1/suite.yaml                  # builtin baseline: 100/100
redline eval evals/golden/contract-v1/suite.yaml --system outputs.json --format md
redline eval evals/golden/contract-v1/suite.yaml --fail-below-score 80   # CI quality gate
```

Document agents are shipping faster than anyone can check them: quality is
the #1 barrier to production, and most teams with agents in production run
no evals at all. redline-buddy is the checking layer — a harness that grades
an agent's output on documents with known-good answers, names exactly what
it missed, and blocks a bad change before it ships. The contract reviewer
below is the first demo adapter and the first golden dataset: 84 synthetic
contracts with expected outcomes. See [docs/evals.md](docs/evals.md), and
[docs/audit-offer.md](docs/audit-offer.md) for the free 1-week eval audit.

**Local-first contract red-flag checker.** Paste in a vendor MSA, get a plain-language risk memo — with zero data leaving your machine.

Founders sign vendor MSAs they haven't fully read — auto-renewals, uncapped
liability, and one-sided termination clauses hiding in plain sight.
redline-buddy checks your draft against 51 deterministic playbooks and tells
you exactly what to push back on, with quotable fallback language you can send
back to the vendor.

```bash
pip install redline-buddy
redline review examples/sample-vendor-msa.md   # the bundled sample grades 34/100 · Grade F
```

Existing contract AI tools send your documents to someone else's LLM. redline-buddy is the opposite: deterministic, auditable YAML playbooks, pure-Python heuristics, no API keys, no network calls. What you lose in nuance you gain in privacy and predictability — and every finding links back to the exact rule that fired.

> **Not legal advice.** Heuristic checks, not a lawyer's judgment. Treat the memo as a draft for attorney review.

## Quickstart

```bash
pip install -e .
redline review examples/sample-msa.md
# no --playbook? redline auto-detects the best bundled playbook (clear winner
# only — ambiguous docs fall back to saas-vendor and say so on stderr)
# or with your own playbook:
redline review contract.pdf --playbook saas-vendor
# see the playbook ranking without reviewing:
redline suggest contract.pdf
# list all bundled playbooks:
redline playbooks
# batch review: point at a directory of contracts, get a summary table + per-file memos
# (omit --playbook and each file is auto-detected independently)
redline review ./contracts/
redline review ./contracts/ --playbook lease-tenant
# machine-readable output for CI gates:
redline review contract.pdf --format json | jq '.finding_count'
# fail CI when a high-or-worse finding appears:
redline review contract.pdf --fail-on high || echo "contract gate failed"
# fail CI when the risk grade drops below B:
redline review contract.pdf --fail-below B || echo "risk gate failed"
# minimal local web UI (paste text, pick a playbook, get the memo —
# or switch to drafting-hygiene mode):
redline serve
# the web UI now shows playbook descriptions in the picker, one-click
# "Copy fallback" buttons per finding, severity filters on memos, a
# "Download Word redline" link after every review, a "Download Word letter"
# link after every negotiation letter, and a round-2 follow-up mode (paste
# both drafts, get the follow-up letter plus a Word download)
# validate a playbook you wrote, optionally against a sample contract:
redline validate my-playbook.yaml --sample examples/sample-msa.md
# redline diff view: their language vs. your fallback, per finding:
redline review contract.pdf --format diff
# compare two negotiation rounds — what changed, what risk changed:
redline compare round1.pdf round2.pdf --playbook saas-vendor
# fail CI when the new draft introduces new high-or-worse red flags:
redline compare round1.pdf round2.pdf --fail-on-gain high
# Word redline with tracked changes — a counter-draft you can send back:
redline review contract.pdf --format docx   # writes contract.redline.docx
# compare two negotiation rounds — text changes plus flags gained/resolved/reworded:
redline compare round1.pdf round2.pdf
# round-2 follow-up letter — thank them for the concessions won, re-press what's still open:
redline followup round1.pdf round2.pdf --to "Acme Corp" --from "Alex" --format docx
# drafting-hygiene check — defined terms, cross-references, consistency:
redline hygiene contract.pdf
# fail CI when hygiene drops below medium:
redline hygiene contract.pdf --fail-on medium
# draft negotiation letter — turn the findings into change requests you can send:
redline letter contract.pdf --to "Acme Corp" --from "Alex" --format txt -o letter.txt
redline letter contract.pdf --to "Acme Corp" --from "Alex" --format docx   # sendable Word letter
```

## Comparing negotiation rounds

Contracts move in rounds: the other side sends "draft v2" and you need to know
what they quietly edited. `redline compare` diffs the two drafts at the
paragraph level and re-runs the playbook on both, reporting:

- **🚨 New red flags** — findings present in the new draft but not the old one
  (with the offending language, why it matters, and quotable fallback text),
- **✅ Resolved** — findings the new draft fixed (their concessions),
- **🔁 Reworded but still flagged** — a rule still fires, but on rewritten
  language (they redrafted the clause; it's still risky),
- **📝 Text changes** — every paragraph added, removed, or reworded, as
  `+`/`-` diff hunks.

Use `--format json` for machine-readable output and `--fail-on-gain high`
as a CI gate: fail the pipeline when a new round introduces new red flags at
or above a severity. Add `--format html` for a shareable comparison page
you can send to your attorney, or `--format docx` for a Word redline of the
new draft — gained and reworded flags as tracked changes, concessions won,
and paragraph-level text changes, ready to send back as your counter to
their round. Try it on the bundled example:

```bash
redline compare examples/compare-round1.md examples/compare-round2.md
```

## Negotiation letter

`redline review` tells you what's wrong; `redline letter` drafts what to send
back. It turns each finding into a numbered change request — the contract's
current language, the concern in plain words, and the playbook's quotable
fallback text as proposed replacement language — addressed to the
counterparty. `--format txt` gives you plain text for pasting into an email,
`--format docx` gives you a sendable Word letter (date, addressee block,
salutation, numbered change requests with quoted excerpts and proposed
language, signature), and `--min-severity` keeps the letter focused
(default: medium and up). The `redline serve` web UI offers the letter as a
`.docx` download too, plus a round-2 follow-up mode that takes both drafts
and returns the follow-up letter with its own Word download. The output is
a starting draft for attorney review, not legal advice.

```bash
redline letter contract.pdf --to "Acme Corp" --from "Alex" --format txt -o letter.txt
redline letter contract.pdf --to "Acme Corp" --from "Alex" --format docx   # writes contract.letter.docx
```

When the counterparty sends back a revised draft, `redline followup`
compares the two rounds and drafts the next letter for you: it thanks them
for the concessions won (resolved findings), then re-presses everything
still open — each change request tagged **NEW IN THIS DRAFT**,
**STILL FLAGGED AFTER REDRAFTING**, or **NOT ADDRESSED**, worst-severity
first. When nothing remains, it drafts the short ready-to-move-forward
letter instead. Same `--to`/`--from`/`--min-severity`/`--format` options as
`letter` (`--format docx` writes `<new-draft>.followup.docx`).

```bash
redline followup round1.pdf round2.pdf --to "Acme Corp" --from "Alex" --format docx
```

## Drafting hygiene

Playbooks judge a contract's substance; `redline hygiene` judges its
plumbing — whether the draft is internally consistent, regardless of which
side you're on:

- **dead definitions** — a term is defined but never used again,
- **undefined terms** — a capitalized phrase is used 3+ times but never defined,
- **inconsistent case** — a defined `Agreement` also appears as lowercase
  `agreement`,
- **defined twice** — the same term gets two definitions,
- **dangling references** — `Section 7.3` or `Exhibit B` points at a target
  that doesn't exist in the document,
- **used before defined** — the reader meets the term before its definition.

```bash
redline hygiene contract.pdf                 # human-readable report
redline hygiene contract.pdf --format json   # machine-readable, for CI gates
redline hygiene contract.pdf --fail-on medium
```

Try it on the bundled example: `redline hygiene examples/hygiene-sample.md`.
The checks are deterministic heuristics, not legal analysis — every finding
links back to the exact line that triggered it, so review each one in context.

## How it works

1. A **playbook** (`src/redline/playbooks/saas-vendor.yaml`) declares rules: severity, plain-language explanation, and checks (`requires_any`, `forbids_any`, `forbids_unless`, `max_value`).
2. The **review engine** runs every rule against the contract text and collects findings with excerpts.
3. Findings render five ways: a **markdown memo** (default), **JSON** (`--format json`) for CI gates, a **redline diff** (`--format diff`) — each finding as a unified-diff hunk with the flagged contract language as `-` lines and quotable fallback clause language as `+` lines, ready to paste into your counter-draft — a **Word redline** (`--format docx`), the full contract as a `.docx` with each finding's flagged language struck through and the fallback inserted as real tracked changes (open Review → All Markup to accept/reject each edit, then send it back), or a **self-contained HTML memo** (`--format html`), a single file with inline CSS (no JS, no network) you can email to your attorney or save as a PDF from the browser.

Every rule carries a `fallback:` field: concrete, quotable clause language — not just advice — so the diff view gives you something you can actually propose back.

### Optional LLM second reader

The deterministic engine is the default: offline, no API keys, nothing leaves
your machine. Regex rules can still miss paraphrased clauses or get fooled by
negations, so `review` accepts an opt-in second pass:

```bash
pip install "redline-buddy[llm]"   # adds litellm (optional dependency)
export OPENAI_API_KEY=...          # or ANTHROPIC_API_KEY, etc. — your key, your provider

redline review contract.md --playbook saas-vendor --second-reader gpt-4o-mini
```

The model re-reads the contract against the same playbook. Rule hits it
independently flags are marked **✓ confirmed by second reader**; genuinely new
observations are appended as **🤖 second-reader observations** (anything
referencing an unknown rule, lacking a verbatim quote, or carrying a bogus
severity is dropped — a hallucinating model must not invent findings).

⚠️ `--second-reader` sends your contract text to the model provider. Redact
or skip it for documents you can't share. Single-file review only; batch mode
ignores the flag with a warning. Output is still a first-pass draft for human
attorney review — never legal advice.

## Risk score

Every memo opens with a headline: **Risk score: 63/100 · Grade C** — a
deterministic 0–100 score (critical findings cost 30 points, high 15,
medium 7, low 3) mapped to ToS;DR-style letter grades (A ≥ 90, B ≥ 75,
C ≥ 60, D ≥ 40, else F). It also appears in JSON output (`risk_score`,
`risk_grade`), in the batch summary table, in the web UI banner, and —
most usefully — in `redline compare`, which reports the risk delta between
negotiation rounds (`Risk: C (63) → B (78) — improved`).

## Playbooks

| Playbook | Reviews from | Checks |
|---|---|---|
| `saas-vendor` | customer side | liability cap, mutual indemnification, auto-renewal, termination for convenience, confidentiality, notice period, AI training on customer data, data return/deletion on exit, uptime SLA/service credits, unilateral terms changes |
| `saas-provider` | provider side | liability cap, customer termination for convenience, uncapped SLA credits, customer IP ownership claims, late-payment remedy, price uplift rights, overbroad indemnity, customer audit rights |
| `nda-recipient` | recipient side | hidden non-compete, survival > 5 years, missing standard exclusions, injunctive relief, return-or-destroy |
| `contractor` | hiring-company side | IP assignment, hidden non-compete, payment terms, termination at will, confidentiality, expense pre-approval |
| `dpa` | customer / controller side | subprocessor objection, return-or-delete, breach-notification timeline, security measures, audit rights, cross-border transfers |
| `offer-letter` | candidate side | equity terms, non-compete, severance, stated base salary, arbitration, at-will |
| `client-sow` | freelancer / agency side | change-order process, payment terms, late-payment remedy, kill fee, liability cap, non-compete |
| `consulting-msa` | client (hiring-company) side | work-product IP assignment, background-IP carve-out, liability cap, mutual indemnity, termination for convenience, rate-increase cap, warranty, acceptance, auto-renewal, transition assistance |
| `lease-tenant` | tenant side | deposit cap, rent-escalation cap, repair obligations, early termination, personal guarantee, entry notice, subletting, attorneys' fees, auto-renewal, utilities, wear and tear |
| `consulting-vendor` | vendor (consultant/agency) side | IP assignment scope, liability cap, mutual indemnity, payment terms, late-payment remedy, kill fee, non-compete, one-sided non-solicitation, change-order process, client cooperation, insurance terms |
| `loan-borrower` | borrower side | confession of judgment, prepayment penalty / yield maintenance, variable-rate cap, personal guarantee, blanket lien, default cure period, vague late fee, arbitration, lender assignment, rate disclosure, governing law |
| `commercial-landlord` | landlord side | CAM cap / exclusions, base year, audit right, personal / good-guy guarantee, holdover premium, assignment consent, exclusivity, casualty termination, relocation limits, environmental indemnity, ADA allocation, subrogation waiver |
| `commercial-tenant` | tenant side | personal guarantee, uncapped CAM pass-throughs, landlord relocation / redevelopment termination, assignment consent standard, renewal option, competitor exclusivity, structural repair burden, excessive security deposit |
| `employment-agreement` | employee side | post-employment non-compete, invention-assignment scope (§2870 carve-out), non-solicitation, perpetual confidentiality, mandatory arbitration, severance, signing-bonus clawback, equity acceleration, garden leave, moonlighting ban, termination notice period, prior-inventions exhibit |
| `employment-employer` | employer side | missing invention assignment, missing confidentiality, missing at-will statement, included non-compete, overtime waiver, severance without release, missing arbitration, missing non-solicitation |
| `nda-discloser` | discloser side | marked-only definition, residual-knowledge carve-out, license grant, unbounded affiliate sharing, return-or-destroy, one-year survival, injunctive relief, defined purpose, fixed term, compelled-disclosure notice, no-obligation clause |
| `advisor-agreement` | advisor side | vesting schedule, stated compensation, background-IP carve-out, termination right, non-compete, confidentiality, expense reimbursement, term length |
| `franchise-agreement` | franchisee side | exclusive territory, unilateral fee increases, personal guarantee, post-term non-compete, sole-supplier pricing, transfer fee, unilateral manual amendments, renewal right |
| `software-license` | licensee side | vendor audit rights, retroactive true-up fees, source-code escrow, transfer restriction without M&A carve-out, unilateral discontinuation, seat minimums, mandatory support fees, refund of prepaid fees |
| `software-licensor` | licensor side | liability cap, warranty disclaimer, unrestricted sublicensing, licensee-owned improvements, overbroad IP indemnity, license-compliance verification, termination for breach, export-control compliance |
| `healthcare-services` | provider (clinic/practice) side | missing HIPAA business associate agreement, vendor breach-notification duty, PHI purpose limitation, PHI return/destruction on exit, uncapped fee increases, auto-renewal without opt-out, uptime SLA/service credits, one-sided staff non-solicitation |
| `home-improvement` | homeowner side | large upfront deposit, missing lien waivers, no written change-order process, unstated permit responsibility, no completion date, no workmanship warranty, no homeowner termination right, no contractor insurance |
| `nonprofit-grant` | grantee (nonprofit) side | vague clawback of disbursed funds, disallowed indirect costs, excessive reporting, matching-funds requirement, funder-owned project IP, funder termination for convenience, no carryover of unspent funds, key-person contingency |
| `distribution-agreement` | distributor side | post-term non-compete, inventory buyback on termination, unilateral wholesale price increases, termination without cause, MAP pricing, goodwill compensation, prepayment terms, marketing/co-op support |
| `tos-user` | user side | mandatory arbitration, class-action waiver, unilateral term changes, account termination at will, sale of personal data, data-deletion right, perpetual content license, easy cancellation |
| `privacy-policy` | user side | admitted data sale, data-deletion right, retention limits, breach notification, biometric collection, marketing sharing, opt-out of sale/sharing, policy-change notice |
| `severance-agreement` | employee side | general release of claims, 21-day consideration period, mutual non-disparagement, paid cooperation, non-compete in severance, no-rehire clause, COBRA coverage, tax treatment |
| `equipment-lease` | lessee side | hell-or-high-water payment clause, evergreen auto-renewal, no early-termination right, no purchase option, as-is disclaimer, lessee insurance burden, assignment restriction, excessive late fees |
| `real-estate-purchase` | buyer side | non-refundable earnest money, no inspection contingency, no financing contingency, as-is sale, seller specific performance, buyer pays all closing costs, uncapped HOA assessments, no closing deadline |
| `partnership-agreement` | partner side | no deadlock resolution, no buyout mechanism, no vesting schedule, unlimited capital calls, overbroad post-exit non-compete, no IP contribution terms, no mandatory tax distributions, fiduciary duty waiver |
| `ip-assignment` | assignor side | no prior-inventions exhibit, unrelated future IP capture, post-employment trailer, moral-rights waiver, no stated consideration, no license-back, blanket disclosure duty, no open-source carve-out |
| `website-development` | client side | no IP ownership of deliverables, no source-code delivery, no acceptance testing, no warranty/bug-fix period, uncapped change fees, site-hostage takedown right, no third-party license terms, no launch deadline |
| `settlement-agreement` | claimant / individual side | broad release incl. unknown claims (§1542 waiver), no firm payment deadline, dismissal required before payment, one-sided non-disparagement, one-sided confidentiality, no tax allocation, no late-payment remedy, no enforcement fee-shifting |
| `data-license-agreement` | licensee side | no data-accuracy warranty, no refresh obligation, termination kill-switch on derived data/models, unilateral use-restriction changes, licensor reselling derived insights, broad usage audits, no feed uptime SLA, uncapped overage fees |
| `software-escrow` | beneficiary / licensee side | narrow release conditions, no deposit verification, no update deposits, beneficiary pays all fees, no build instructions, vendor can stall release with objections, no post-release support, escrow-agent liability capped at fees |
| `event-venue` | organizer side | narrow force majeure, F&B minimum with no attrition, front-loaded cancellation fees, exclusive in-house vendors, uncapped damage liability, venue can move/bump your date, no setup/teardown time included, restrictive noise curfew |
| `dpa-processor` | processor / vendor side | uncapped liability for data incidents, unlimited audits at your expense, impossible deletion timeline, full flow-down sub-processor liability, breach-notice window under 48 hours, unilateral scope expansion, unlimited DSR handling at your cost, suspension on mere allegation |
| `homeowners-insurance` | policyholder side | anti-concurrent causation exclusion, dwelling settled at actual cash value, percentage windstorm/hurricane deductible, mold/fungi sublimit, sewer/drain backup exclusion, low ALE cap, insurer's right to repair with own contractors, no ordinance-or-law coverage |
| `reseller-agreement` | reseller side | vendor termination for convenience on short notice, exclusivity/non-compete lock-in, no price protection, quotas without marketing support, no deal-registration protection, reseller indemnifying vendor's IP, unilateral program changes, no transition assistance |
| `term-sheet` | founder side | discount with no valuation cap, full-ratchet anti-dilution, participating preferred, MFN without carveouts, super pro-rata, investor veto over operating decisions, founder vesting with no acceleration, exclusivity > 30 days |
| `convertible-note` | founder side | cash repayment at maturity, change-of-control payout multiple, shadow-series liquidation preference, compounding interest, no pro-rata rights for noteholders, discount+cap with no "greater of" language, qualified-financing threshold too high, noteholder consent veto over operations |
| `construction-contract` | homeowner side | large upfront deposit, final payment before inspection, no written change orders, no start/completion dates, no lien-waiver protection, vague scope, binding arbitration, assignment/subcontracting without consent, no workmanship warranty, no three-day cancellation right, uncapped time-and-materials pricing, owner made responsible for permits |
| `term-sheet-investor` | investor side | no pro-rata rights, no information rights, no founder vesting, no liquidation preference, no protective provisions, no anti-dilution, no drag-along, no board seat or observer rights |
| `construction-contractor` | contractor / subcontractor side | pay-if-paid, no-damages-for-delay, overbroad indemnity, excessive retainage, termination for convenience without demobilization costs, uncapped liquidated damages, upfront unconditional lien waiver, unseen prime-contract flow-down |
| `distribution-manufacturer` | manufacturer / supplier side | exclusivity without minimums, uncontrolled trademark use, distributor-owned adaptations, post-term non-compete on manufacturer, short-notice walkaway, most-favored-distributor pricing, no sales-audit right, no diligence standard |
| `solar-installation` | homeowner side | annual payment escalator, UCC-1 filed against the home, roof-damage disclaimer, payments continue during downtime, removal/reinstall at homeowner cost, sale-transfer hurdles, no production guarantee, salesperson promises disclaimed |
| `moving-company` | consumer side | non-binding estimate with no cap, released-value ($0.60/lb) liability default, large upfront deposit, withholding goods for payment, no delivery date, broker-not-carrier, short claim-filing window, open-ended extra fees |
| `auto-dealership` | buyer side | spot delivery / yo-yo financing, packed add-ons (VIN etch, paint protection, nitrogen), mandatory binding arbitration + class-action waiver, steep doc fee, non-cancelable extended service contract, negative equity rolled into the new loan, starter-interrupt / GPS kill switch, as-is sale |
| `gym-membership` | consumer side | in-person/certified-mail cancellation gauntlet, auto-renewal without notice, buried annual fee, restricted/fee-laden freeze, expiring or auto-renewing training sessions, non-refundable initiation fee, broad negligence liability waiver, dues during closures |
| `childcare-enrollment` | parent side | non-refundable deposit, full tuition for absences/vacation/illness, 60-day withdrawal notice with full billing, uncapped unannounced rate increases, no credits for closures/holidays, broad injury liability waiver, steep per-minute late pick-up fees, blanket photo/social-media release |
| `self-storage` | renter side | lien sale after brief nonpayment, uncapped anytime rent hikes, theft/damage liability disclaimer, compounding late + lien fees, forced facility-sold insurance, office-hours-only access, immediate lockout, short abandonment timeline |

Write your own playbook in YAML — see `src/redline/playbooks/saas-vendor.yaml` for the schema, or scaffold one:

```bash
redline new-playbook equipment-lease --description "Lessee-side review of equipment leases."
```

## Input formats

Markdown, plain text, `.docx` (Word), and **PDF** files are accepted — all text is extracted locally with no network calls.

Scanned/image-only PDFs are rejected with a clear error instead of silently reviewing nothing. Pass `--ocr` to run those pages through Tesseract OCR instead — it needs the `tesseract` and `pdftoppm` system binaries (e.g. `apt install tesseract-ocr poppler-utils`), still fully local, no extra Python packages. If a readable PDF contains pages with no extractable text, the memo notes which pages were skipped.

## Development

```bash
pip install -e ".[dev]" 2>/dev/null || pip install -e .
python -m pytest
```

## License

MIT — see [LICENSE](LICENSE).
