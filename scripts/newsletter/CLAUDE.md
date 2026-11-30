# scripts/newsletter/ — weekly newsletter drafting

Loaded when working under `scripts/newsletter/`. Operator detail: `docs/weekly-newsletter.md`.

**The repo drafts; it never sends.** `scripts/newsletter/generate-draft.mjs` (run Wednesday 09:00 New York by `newsletter-draft.yml`, or by hand) writes `draft.md`, `draft.html` and `manifest.json`. Thursday 10:00 New York is a send *policy* for an operator following the approval checklist — don't add a sender, a scheduled send, a Resend call or a contacts write to this pipeline. The draft workflow keeps `contents: read`, SHA-pinned actions, `persist-credentials: false`, no secrets, no npm install and no `${{ }}` inside `run:`; `scripts/newsletter/workflow.test.mjs` enforces all of that.

**Sent history is the committed ledger `newsletter/issues/<issueId>.json`**, written only by `scripts/newsletter/record-sent.mjs` after a send is confirmed in Resend. It sets the next newness window and blocks repeats by canonical URL. Never hand-write a record, never record a draft, and never move history into workflow artifacts (they expire). Generating a draft cannot write there — it refuses an output directory inside the ledger.

**Everything fails closed**: one malformed post frontmatter (the reader is stricter than YAML — one-line `key: value` only), one bad ledger file, an invalid `send-requirements.json`, or one new post not confirmed live by a public GET stops the run with no draft. The live check only ever requests `https://concretecomeback.com/blog/<slug>/` for new, non-draft, non-future posts and validates every redirect before following it; keep the origin a constant, not a flag or env var. The weekend section quotes a practical section verbatim and never from a health-tagged post — don't make it generate text.
