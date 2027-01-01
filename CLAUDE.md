# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
npm run dev        # local dev server
npm run build      # generate-llms → astro build (outputs to dist/)
npm run preview    # serve dist/ locally
npm test           # node --test over the submit-function, form and newsletter unit tests
npx astro check    # TypeScript/Astro diagnostics
npm run newsletter:draft -- --out <dir>   # weekly newsletter draft (live GETs; never sends)
python3 scripts/social/post-blog-to-social.py --max-posts 1  # repurpose next unposted live blog post to Instagram & X via PostEverywhere
python3 scripts/social/instagram-inbox.py fetch   # stage media DM'd to @concretecomeback by INSTAGRAM_SOURCE_USERNAME; `post <id> --caption-file f` reposts it (show the owner the caption first)
```

`astro check` and `npm test` are deliberately not part of `npm run build` — CI runs them as separate steps. To run a single test file: `node --test src/scripts/submit-form.test.js`. There is no linter.

## Architecture

**Astro 7 static site** (`output: 'static'`, `format: 'directory'`). No server-side rendering. All pages are pre-rendered HTML. Deployed to DigitalOcean App Platform via `.do/app.yaml`; every push to `main` auto-deploys.

**Tailwind CSS v4** — configured entirely through `src/styles/global.css`. There is no `tailwind.config.js`. Design tokens live in the `@theme {}` block. Always use CSS custom properties (`var(--color-concrete-700)`) — never the `theme()` function, which is not supported in v4. Plugins are loaded with `@plugin` directives. The `prose-concrete` typography palette lives here too — a component's `<style is:global>` only ships on pages that render that component, which is how `/about`, `/privacy`, and the directory detail pages silently lost it.

**Content Layer API** — collection schemas are defined in `src/content.config.ts` (root of `src/`, not inside `src/content/`). Collections use `glob()` loaders. Import `z` from `zod` directly, not from `astro:content`. Four collections: `blog`, `parks`, `shops`, `groups`.

**Directory content is organized by country subdirectory** (`us/`, `uk/`, `ca/`, `au/`, `online/`). Because of this, Content Layer generates IDs like `au/bondi-beach-skatepark-nsw`, which contain slashes. Directory detail routes therefore use `[...slug].astro` (rest params) with `params: { slug: entry.id }`. Blog content is flat (no subdirectories), so `src/pages/blog/[slug].astro` uses a plain param — don't "fix" it to a rest param.

**Blog pagination** uses `src/pages/blog/[...page].astro` (rest param handles both `/blog` and `/blog/2`). Access page props as `const page = Astro.props.page as Page<CollectionEntry<'blog'>>`.

**`scripts/generate-llms.mjs`** runs before `astro build` and concatenates all `.md`/`.mdx` content into `public/llms-full.txt` for AI indexing. It is a plain Node.js ESM script — no build tools. It parses frontmatter with its own naive line-splitting regex, not a YAML parser, so multi-line or nested frontmatter values won't survive into the dump.

**SEO/GEO** — `SEOHead.astro` emits all meta tags and JSON-LD. Structured data types: `WebSite`/`Organization` (home), `BlogPosting` (posts), `SportsActivityLocation` (parks), `SportingGoodsStore` (shops), `FAQPage` (faq), `BreadcrumbList` (all pages), `ItemList` (directory index pages, built inline in each index). Google Tag Manager (`GTM-N65JD942`) is in `SEOHead.astro` (head snippet) and `BaseLayout.astro` (noscript body snippet). GA4 (`G-VYW5FDDX52`) is routed through GTM — there is no direct gtag snippet.

## Cross-file contracts

**Directory filtering** is pure client-side and spans three files that must stay in sync:
1. `DirectoryLayout.astro` owns the DOM the filter script targets: `#directory-grid` (cards go in the default `<slot />`), `#filter-count`, and `#no-results`.
2. Each `*Card.astro` renders a top-level `<article>` with `data-*` attributes (`data-country`, `data-difficulty`, `data-adult`, `data-indoor`, `data-online`, `data-adult-advice`, `data-name`, `data-city`, …). `data-name`/`data-city` (and, on parks, `data-tags`) are lowercased at render time because the search compares against a lowercased query; a park's tags are searchable so a metro alias like `boston` finds a park whose `city` is Cambridge.
3. The vanilla TS `<script>` in `DirectoryFilter.astro` reads/writes `URLSearchParams` (via `history.replaceState`) so filter state is bookmarkable, then toggles `card.hidden`.

The script selects `#directory-grid > article` — a card wrapped in an extra element silently stops filtering. Attribute names map to camelCase in `dataset` (`data-adult-advice` → `dataset.adultAdvice`). No JS framework.

**Directory proximity sort** ("Find near me") adds a fourth file to that group and one generated data file:
1. `src/data/city-coords.json` — city centroids, **generated** by `node scripts/geocode-cities.mjs` (Nominatim, 1 req/sec, cached so a rerun only fetches genuinely new cities; a failed lookup keeps the previous row and exits non-zero). Rows are keyed `COUNTRY|state|city` (folded: lowercase, diacritics stripped, so `Montréal`/`Montreal` are one row) — the state segment is what keeps Portland, OR apart from a future Portland, ME. Each row keeps the `source` display name it matched, so a wrong match is reviewable instead of being two anonymous numbers. Country rows (bare `"UK"`) are *not* geocoded — free-form country lookup returns nonsense (Nominatim puts "Canada" in Bolivia) — they are the mean of that country's listed cities.
2. `src/scripts/geo-distance.js` — `resolveCoords`/`haversineKm`/`formatDistance` plus the `NATIONWIDE` set, imported both at build time (by the cards and the geocoder) and at runtime (by the filter script). Covered by `src/scripts/geo-distance.test.js`.
3. `cardPosition.ts` stamps each card with `data-lat`, `data-lng` and `data-position` (`exact` | `city` | `country`). **It throws — failing the build — for any non-online entry it cannot position**, naming the file and the geocoder command. That is the enforcement for new cities; there is deliberately no separate frontmatter-parsing test, because zod has already parsed the data here.
4. The `sortByDistance` block in `DirectoryFilter.astro` **moves the card nodes** (remembering the original sequence to undo it) rather than setting CSS `order`, so keyboard focus and screen-reader reading order match the visual order once "Nearest first" is announced. The served HTML is unaffected either way — the reorder only ever runs after a visitor's click.

An entry's position is its own frontmatter `coordinates` if present (optional on all three collections), else — when its city is one of the `NATIONWIDE` placeholders (`Various`, `Nationwide`, `Countrywide`; that set is the single source of truth) — its country centroid, else its city centroid. A `country`-precision card sorts but shows **no** distance label, because that position is a sort anchor rather than a place. The nationwide check runs *before* the city lookup so a stray geocoded placeholder can never surface as a driveable distance.

The visitor's coordinates deliberately stay out of the URL (filter state is meant to be shared; a location is not) and live in `sessionStorage` under `cc-near-me`, which is what re-applies the sort across `/directory/parks`, `/directory/shops` and `/directory/groups` without a second permission prompt. Geolocation is only ever requested from the explicit button, which toggles: while a sort is active, clicking it undoes the sort alone. A geolocation answer that lands after the visitor has reset is dropped via a generation token rather than undoing the reset.

**Submit form conditional sections** need *two* markers on the same element, driving two mechanisms:
- `.park-fields` / `.shop-fields` / `.group-fields` — the CSS `:has()` rules in `global.css` that control visibility.
- `data-listing-section="park|shop|group"` — read by `initListingTypeFields` in `src/scripts/submit-form.js`, which disables controls in inactive sections so the browser omits them from the submission.

Adding a section with only the class leaves hidden fields enabled and they get submitted anyway; adding only the data attribute leaves the section permanently visible.

**Submit form → function field contract**: every `name` attribute in `SubmitForm.astro` needs a matching entry in `FIELD_LABELS` in `functions/packages/forms/submit/submit.js`, or the field is silently dropped from the notification email. `REQUIRED` is a different, deliberately short list — `listing-type`, `name`, `city`, `country`, `description` — and only those five belong in it. Don't add a new field there to make it mandatory: the function rejects any submission missing a `REQUIRED` key, and since the form disables the inactive listing-type sections, a park-only field in `REQUIRED` would reject every shop and group submission. `submit.test.js` covers this function directly — run `npm test` after touching it.

**Tap targets**: `global.css` applies a 44px `min-height`/`min-width` to every `a`, `button`, and `[role="button"]` in `@layer base`. Inline links, badges, and card image wrappers must opt out with `min-h-0 min-w-0` or they blow out the layout.

**User-facing copy says "older skaters", not "adult"** — the data layer kept its original names (`adultFriendly` in the schema, `data-adult` / `data-adult-advice` on cards, `adult` / `adult-advice` in query strings and form fields). Don't rename the data to match the copy; the filter script, card attributes, and submit function all key off the old names.

## Adding content

**Blog topic discovery and refreshes go through the `blog-research` skill** (`.claude/skills/blog-research/SKILL.md`). Before adding a blog post, run `python3 .claude/skills/blog-research/scripts/discover_topics.py --stdout-md` and `node scripts/check-duplicate-posts.mjs --audit` to check on-site GA4 reader engagement, Google Search Console (GSC) demand/refresh gaps, seasonal Google Trends/Autocomplete queries, and existing `src/content/blog/` coverage. Never reuse a slug that already exists — that silently replaces a published article at a live URL. Never write a new post on a topic already covered; update the existing post instead. This is enforced in CI, but the check runs after the writing is done, so check first. Skipping this has already cost one cleanup: 25 overlapping posts (including three extra "how to fall" guides) had to be folded into 17 others. **Retired slugs live in `src/data/redirects.mjs`, which `astro.config.mjs` builds the redirects from; never reuse one.** When you retire a post, add its redirect there; `check-duplicate-posts.mjs` fails any post that takes a retired slug.

**A job drafts one new post per writer every 14 to 28 days, at a random interval** (`scripts/weekly-blog.sh`, `docs/weekly-blog.md`): topics from reader intent and OpenSEO, the `humanizer` skill on every draft, then validation by the `agy` CLI. It opens a `blog/weekly-*` pull request for the owner. Never add a merge step to it, and never give its Claude run `git push` or `gh`.

**Blog posts follow the Author Voice Guide & Editorial Standards (`docs/AUTHOR-VOICES.md`).** Every post must be assigned to an established author persona (Sam Torres, Jo Fairweather, or Marcus Webb) and adhere to their voice, domain, and constraints without inventing biographical claims or patient consults. Public-facing copy must use "older skaters" (never "adult"), and drafts must be de-slopped against the Anti-AI Rubric: no em dashes as universal connectors, no formulaic "not X but Y" pivots, no bold-label listicles, and no model crutch words ("genuinely", "crucial", "testament"). **Posts must follow SEO best practice and be influenced by Google Search Console data** (targeting high-impression/low-CTR queries; eliminating keyword cannibalization) **and Google Trends** (seasonal search volume curves and natural search phrasing), with front-loaded titles (max 80 chars, optimal 50–60), snippet-ready meta descriptions (50–165 chars), first-paragraph direct answers, and 2–3 contextual internal reciprocal links.

**Parks, shops and groups go through the `directory-research` skill** (`.claude/skills/directory-research/SKILL.md`). It holds the inclusion bar — sourced evidence of adult-friendliness, park↔shop pairing, gap-filling, never publishing a guess — plus the research → verify → build → PR → verify-live workflow and the held-back register. Do not add a directory entry that does not meet it.

Create a `.md` file in the appropriate `src/content/{collection}/{country}/` subdirectory. The filename becomes the URL slug. Schema violations fail the build, so watch:

- `country` is the **uppercase** enum `US | UK | CA | AU`, even though the folder is lowercase (`us/`, `uk/`, …).
- There is no `ONLINE` country. Entries under `groups/online/` still set a real `country` plus `isOnline: true`.
- Length floors are enforced: `description` min 50 chars everywhere; blog `description` 50–165, blog `title` max 80, blog `tags` 1–8.
- `addedDate` is required on parks/shops/groups; `pubDate` and `author` are required on blog posts.
- A listing in a **city (or city + state) not already used by another entry** needs `node scripts/geocode-cities.mjs` rerun and `src/data/city-coords.json` committed — the build fails otherwise (see *Directory proximity sort*). Entries with their own `coordinates` are exempt.
- `googleMapsUrl` for parks must use `https://www.google.com/maps/search/?api=1&query=ADDRESS` format — not `maps.app.goo.gl` short links.

## The submit function

`SubmitForm.astro` posts to the DO Functions web action `functions/packages/forms/submit/submit.js` (Resend email, 303 redirect). Runtime, secrets, deploy-drift repair and the health-check smoke test are in `functions/CLAUDE.md`. DigitalOcean deploys the *stored* app spec, not `.do/app.yaml`, which mirrors it minus the encrypted secret values. To change the spec, or if `/api` stops routing (`Couldn't route the request`), edit the stored one: `doctl apps spec get <app-id> > spec.yaml`, edit, `doctl apps update <app-id> --spec spec.yaml`, then update `.do/app.yaml` to match. Never apply `.do/app.yaml` directly: its secrets have no values.

## The newsletter signup

**There are two signup components and they share one submit path.** `NewsletterSignup.astro` is the dismissible popup, rendered site-wide by `BaseLayout.astro`. `NewsletterInline.astro` is the server-rendered form: `BlogLayout.astro` renders it after the `<slot />`, so **every blog post gets one automatically — never write a signup CTA into a post's Markdown** — and the homepage (below the hero) and `/directory/parks` (the `intro` slot of `DirectoryLayout`, outside `#directory-grid`) render its `compact` variant. Every CTA calls `bindNewsletterForm` in `src/scripts/newsletter-signup.js`, which owns the endpoint contract, the `cc-newsletter-*` bookkeeping and the error copy; only the presentation around it differs. Keep new CTAs on that function rather than re-implementing the fetch. The two suppression rules are deliberately different: `isSignupSuppressed` (popup) counts a 30-day dismissal, `signupCompletionState` (inline) does not — dismissing the popup silences the popup, not every mention of the newsletter. The inline `source` prop (`in_post` / `home_inline` / `parks_inline`, allow-listed in `INLINE_SOURCES`) is both the `newsletter_source` analytics value and the element-id namespace, so placements never share ids; the popup's source is `popup`. A successful submit broadcasts `cc:newsletter-pending` on `document` so the other mounted CTAs stand down — without it, a page shows a live second form directly under "check your inbox".

**Popup policy** (tested in `newsletter-exposure.test.js`): its only trigger is `POPUP_DELAY_MS` (5s) — no scroll or page-count trigger. After that it appears at most once per page, only when the tab is visible, no inline form is on screen or in use (focused, typed into, submitting) and no form control has focus; until then it re-checks whenever one of those changes, so it can still appear after the visitor scrolls past an inline form. An open popup stands down (`newsletter_popup_stood_down`, not a dismissal) if an inline form comes into view while the popup itself is not in use, and does not return on that page.

**Analytics routing**: every newsletter `gtag` event must carry `send_to: 'G-VYW5FDDX52'` (`GA4_MEASUREMENT_ID`) — on this site a destination-less event is queued and never sent. Never add a `gtag('config', …)` (a second page_view) or GTM tags for the `newsletter_*` names (double counting). `newsletter_impression` is the exposure event: once per mounted placement, only when ≥50% of a live form is on screen in a visible tab (the popup counts from the frame that reveals it; an inline form with no observer entry yet, or no IntersectionObserver, counts as possibly on screen and holds the popup). Params are fixed source/reason values only — never the address or a token.

The inline CTA is server-rendered and always visible, so it submits even when the client bundle never runs. The signup POST therefore **303s to `/newsletter/pending/` (or `/newsletter/error/`, or `/newsletter/busy/` over the hourly limit) when the request prefers `text/html`**, and keeps its JSON response for everything else — the fetch path sends `Accept: application/json`, and a caller sending no Accept at all still gets JSON. `/newsletter/pending/` writes the same `cc-newsletter-*` keys the fetch path records, so the CTAs stand down for a no-JS visitor too. `/newsletter/error/` renders the inline CTA for the same reason: it is the retry path a no-JS visitor is sent to, and the popup — hidden until a script reveals it — cannot be one. Popup analytics distinguish the two exits: `newsletter_popup_dismissed` is the visitor closing it, `newsletter_popup_stood_down` is the coordinated retreat after an inline signup.

**Newsletter function** (double opt-in, Resend segment, link TTL, health check): see `functions/CLAUDE.md`. **Set `RESEND_CONTACTS_API_KEY` / `NEWSLETTER_CONFIRM_SECRET` (or any new `${VAR}` in `functions/project.yml`) in the DigitalOcean control panel before merging anything that references them** — an unresolved name aborts the whole `forms` deploy, submit function included.

**Any browser `fetch` to `/api/forms/*` must send `application/x-www-form-urlencoded`** — never a raw `FormData` object. DO Functions parses only JSON and form-urlencoded bodies into a web action's `args`; a multipart body arrives base64-encoded in `__ow_body` with a boundary the `URLSearchParams` fallback in each function cannot decode, so every field reads as undefined and the request fails validation. Use `body: new URLSearchParams(new FormData(form))` and let the browser set the content type. Unit tests that call `main()` with pre-parsed args cannot catch this; cover the encoded-body path instead.

## Article engagement tracking and scorecard

`src/scripts/analytics-transport.js` is the single GA4 route (`send_to`, dataLayer push, no `config`) for both `newsletter_*` and `article_*` events, and owns the QA suppression flag (`localStorage['cc-analytics-suppress'] = '1'`; GTM's own page_view is not suppressed). `BlogLayout.astro` marks the prose div `data-article-body` with slug/author/topic/word-count metadata and embeds the published-slug allowlist `#cc-article-allowlist`; `src/scripts/article-engagement.js` reads both — keep the newsletter CTA outside that div. The read-only GA4 report is `scripts/analytics/article_scorecard.py` (Python tests: `python3 -m unittest discover -s scripts/analytics -p 'test_*.py'`); article and newsletter event metrics stay UNKNOWN until `scripts/analytics/instrumentation-rollout.json` records a verified, complete rollout (validated; bump `TRACKER_VERSION` and that file together when the tracker's events change). Full detail in `docs/article-scorecard.md`.

## The weekly newsletter

The roundup is **weekly** (it was monthly); every signup surface, the confirmation email and `/privacy` say so, and `src/scripts/newsletter-cadence-copy.test.js` keeps it that way. Full operator detail is in `docs/weekly-newsletter.md`.

**The repo drafts; it never sends** — never add a sender, a scheduled send, a Resend call or a contacts write to the draft pipeline. **Sent history** is the committed ledger `newsletter/issues/<issueId>.json`, written only by `scripts/newsletter/record-sent.mjs` after a confirmed send — never hand-write or draft-record one, and never move sent history into workflow artifacts (they expire). `newsletter-draft.yml` stays read-only: `contents: read`, SHA-pinned actions, `persist-credentials: false`, no secrets (`scripts/newsletter/workflow.test.mjs` enforces it). Pipeline detail (workflow hardening, fail-closed rules, live check) is in `scripts/newsletter/CLAUDE.md`.
