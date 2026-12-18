---
name: directory-research
description: Find, verify and add skate parks, shops or groups to the concretecomeback.com directory. Use when asked to find parks/shops/groups to add, add a specific venue, fill a city or country gap in the directory, or research whether a venue meets the site's adult-friendly bar.
---

# Directory research: parks, shops and groups

The directory exists for skaters returning in their 40s and beyond. Every entry must give such a reader a concrete reason to trust it — evidence, not fame. This skill is the bar and the workflow. Do not add a directory entry without meeting it.

## 1. Inclusion criteria

### Fill a gap first
Inventory what exists (`ls src/content/{parks,shops,groups}/*/`) and target the empty regions and big uncovered cities. Prefer two entries per country per batch; 7–9 entries per PR is the precedent (#18, #43, #44).

### Require evidence of adult-friendliness
Every park needs at least one — ideally two — of these, **from a source you read**:
- an adult-specific session, night or lesson programme (e.g. Projekts MCR's Wednesday Adults Night; Kona's lessons open to adults)
- a layout that separates ability levels so a beginner is not in advanced traffic (e.g. Cowboys Park's beginner section; Hyde Park's "easier lines" street section)
- forgiving terrain described as such by a source ("mellow bowls")
- a documented quiet window (Houston's 9–11am)
- covered/indoor, lit, or open 24h — practical for people who skate around work and weather

Every shop needs, from the shop's own site or customer reviews on it:
- staff described as patient with beginners or experienced skaters who talk through setups, **or**
- lessons/clinics, repairs, or on-site assembly/custom builds, **or**
- long tenure plus a clear core-shop range (accept, but do not set `adult-advice` on tenure alone)

### Pair shops with listed parks
A shop in a city whose park is listed (or vice versa) is worth more than either alone. Cross-reference the pair in both bodies. Hold a fully-sourced shop back if its city has no park yet, and say so in the PR.

### Prefer independent core shops
Skip shopping-centre chains unless nothing else exists and the chain is skater-owned; say which call you made in the PR.

### Publish caveats, not just praise
If a source says a park is less beginner-friendly than expected, closes for festivals, or requires helmets for adult beginners, put it in the entry. Omitting it makes the listing less trustworthy, not more appealing.

### Never publish a guess
Every address, hours line, fee, feature and service must trace to a page you read. If a **required** field cannot be sourced (e.g. a park's riding surface), hold the entry back and list it under "Held back" in the PR with what is known and what is missing. If an **optional** field cannot be sourced, leave it unset or point the reader to the site ("check the site for current hours").

## 2. Research workflow

1. **Inventory** existing entries by country/city and read the newest entry of that collection as a style template.
2. **Search in parallel** with the Firecrawl CLI (it works even when the `firecrawl` MCP server reports "Connection closed"):
   ```bash
   mkdir -p .firecrawl/parks && cd .firecrawl/parks   # .firecrawl/ is gitignored
   firecrawl search "Lee and Joe Jamail Skatepark Houston address hours features" --limit 4 --scrape -o search-houston.json --json &
   firecrawl search "Kona Skatepark Jacksonville address admission features"       --limit 4 --scrape -o search-kona.json    --json &
   wait
   ```
   Never write shell positional parameters (dollar-one, dollar-two) or `RANDOM` in this file: the skill loader substitutes them with the skill's arguments when it renders. Name each query for the venue, ask for address + hours + features in the query, and run one extra "discovery" query per region only if you lack candidates (they are usually noise — roller rinks, coaching companies).
3. **Extract** with `jq` plus **short** greps. `grep` here is ugrep and fails with "exceeds complexity limits" on long alternations or `.{0,80}` wildcards:
   ```bash
   jq -r '.data.web[] | "=== \(.title) | \(.url)\n\(.markdown // "" | gsub("\n+";"\n"))"' search-kona.json \
     | grep -iE "^===|address|open|hours|free|admission|bowl|street|lights|adult|beginner|built|opened" \
     | cut -c1-200 | awk '/^===/{n=0} {if(n<12){print; n++}}'
   ```
4. **Verify** the one fact that anchors each entry — the street address — against an official council/park/shop page or a mapping listing that quotes it. Run a second targeted search per venue if the first pass lacked it. Official sources outrank goskate/Yelp/blogs; use the latter for features and colour, never for hours or fees when an official page exists.
5. **Write entries** (section 3), using **absolute paths** — the shell's working directory drifts after `cd .firecrawl/...`, and a relative heredoc will fail silently while a trailing `echo` still prints "written". Confirm with `test -s <file>`.
6. **Build to validate**: `npm run build`. Schema violations fail here. Confirm the new pages exist under `dist/directory/...`.
7. **Branch, commit, PR** (`content/<what>-<yyyy-mm>`). Commit `public/llms-full.txt` as regenerated by the build — content PRs do. The commit message and PR body must list each venue with its adult-friendly evidence, the sourcing rule applied, and a **Held back** section.
8. **Review bot**: wait ~4 minutes for the Codex reviewer. It reliably catches dated claims copied from a venue's site ("celebrating 30 years") and misused booleans (`isIndoor` on an open-sided covered park). Fix, reply on the thread with the commit SHA, resolve, re-run checks. A "Safety review" check showing *fail at 0s* after you reply is a **cancelled duplicate** triggered by `pull_request_review` — confirm via the check-runs API, then merge.
9. **Merge and verify live**: squash-merge, watch the "Post-deploy smoke test" run, then curl each new page **with a cache-buster** (append `?cb=` and a random number) — Cloudflare caches every route for 24h, so plain URLs can show stale content. New URLs appear immediately; the listing pages (`/directory/parks/`) may show the old count for up to a day.

## 3. Writing the entries

### Rules that apply to every collection
- File: `src/content/<collection>/<country-lowercase>/<slug>.md`. The filename is the URL — never reuse a slug.
- `country` is the **uppercase** enum `US | UK | CA | AU` even though the folder is lowercase. There is no `ONLINE` country: online groups set a real country plus `isOnline: true`.
- `description` must be ≥ 50 characters; write 2–3 sentences that carry the adult-friendly evidence.
- `addedDate`: today, `YYYY-MM-DD`, unquoted. `lastVerified` (same format) exists on **parks and shops only**; groups track currency with `active` instead.
- **Only use fields the collection's schema declares** (`src/content.config.ts`). Zod strips unknown keys silently, so a misplaced field passes `npm run build` and simply disappears from the page.
- Copy says **"older skaters"**, never "adult", in user-facing prose. Field names (`adultFriendly`, `adult-advice`) keep their code names.
- Use durable wording: "more than 30 years", not "celebrating 30 years" or "marking its 30th year".
- Body: one or two short paragraphs in the site's voice — practical, specific, addressed to someone rebuilding confidence. Say where to start in the park. Cross-reference the paired shop/park by name.
- `city`: use the venue's actual municipality (e.g. "South Houston", "Cambridge"). The filter's search matches substrings of name, city and — for parks — `tags`, so "Houston" still finds South Houston, and a park in Cambridge is found by "Boston" if you add a `boston` tag. Use a tag for the metro alias; never put it in `city`.

### Parks (`src/content.config.ts` → `parks`)
- `surface` (≥1): `concrete | wood | asphalt | hybrid | tiles` — **required; hold the entry if unsourced.**
- `features` (≥1): `bowl | pool | street | ramps | rails | stairs | flatground | pump-track | banks | transitions | mini-ramp | vert | flow-section`. A snake run is `flow-section`; a full pipe or cradle is `vert`/`transitions`.
- `difficulty`: `beginner-friendly | mixed | intermediate | advanced`. Most large parks are `mixed`; use `beginner-friendly` only when a source says so.
- `adultFriendly: true` only with the evidence above.
- `isCovered` = roof over an open-sided park (Projekts under a flyover). `isIndoor` = enclosed building. Never set `isIndoor` for a covered outdoor park — it wrongly matches the "Indoor only" filter.
- `hasLighting`, `hasParking`, `hasToilets`: set only when a source states them; otherwise omit.
- `openingHours` / `entryFee`: quote the official page; if hours vary, say "check the site" rather than picking one.
- `googleMapsUrl` (parks only): `https://www.google.com/maps/search/?api=1&query=<address+with+pluses>` — never `maps.app.goo.gl`. Shops and groups have no map-link field; their `address` is rendered as text.

### Shops (`shops`)
- `servicesOffered` (≥1): `decks | completes | trucks | wheels | bearings | shoes | apparel | protective-gear | repairs | lessons | adult-advice | board-building | online-only`. The first seven are safe for any core shop whose site visibly sells them. Set `repairs`, `lessons`, `board-building` (assembly / custom builds) and `adult-advice` **only when the shop says so in its own words or its customers do in reviews on its site.**
- `adultsWelcomeNote` (≤ 250 chars): the sourced evidence, phrased for a returning skater. Omit if you have none.
- `instagram` is a bare handle; `facebook` and `website` are full URLs; `phone` as displayed locally.
- `hasOnlineShop: true` only if you saw the store.

### Groups (`groups`)
Same bar: evidence that older skaters are welcome (an age range, an "all levels" statement, a regular meet). `skillLevel` enum: `all-levels | beginner | intermediate | advanced`. Provide at least one contact route (`website`, `facebook`, `instagram`, `discord`, `reddit`, `contactEmail`). Groups have `addedDate` and `active` but **no `lastVerified` and no `googleMapsUrl`**; `city` is still required (use "Online" for online-only groups, with `isOnline: true`).

## 4. Templates

```yaml
# park
---
name: "Cowboys Park Skatepark (formerly Shaw Millennium Park)"
country: "CA"
stateProvince: "Alberta"
city: "Calgary"
address: "1220 9 Ave SW, Calgary, AB"
description: "…2–3 sentences carrying the evidence…"
surface: ["concrete"]
features: ["bowl", "street", "stairs", "rails", "banks", "transitions", "vert"]
difficulty: "mixed"
adultFriendly: true
hasLighting: true
hasParking: true
isIndoor: false
openingHours: "Skatepark open 24 hours; surrounding park 5am–11pm"
entryFee: "Free"
website: "https://www.calgary.ca/parks/cowboys-park.html"
googleMapsUrl: "https://www.google.com/maps/search/?api=1&query=1220+9+Ave+SW+Calgary+AB"
featured: false
addedDate: 2026-09-05
lastVerified: 2026-09-05
tags: ["concrete", "free", "lit", "downtown"]
---
```

```yaml
# shop
---
name: "NOTE"
country: "UK"
stateProvince: "England"
city: "Manchester"
address: "61 Thomas Street, Northern Quarter, Manchester"
description: "…2–3 sentences carrying the evidence…"
website: "https://www.noteshop.co.uk"
instagram: "noteshop"
phone: "0161 478 3535"
servicesOffered: ["decks", "completes", "trucks", "wheels", "bearings", "shoes", "apparel", "board-building", "adult-advice"]
hasOnlineShop: true
adultsWelcomeNote: "…≤250 chars, sourced…"
featured: false
addedDate: 2026-09-05
lastVerified: 2026-09-05
---
```

## 5. Held-back register

Keep this current when a batch defers something, so the next pass starts here. Tip: Trucks and Fins (trucksandfins.com) tags surface ("Concrete Park") and lights explicitly and resolved four surface gaps in one pass in the September 2026 parks batch; search `trucksandfins <park name>` before holding an entry for surface.
- **Charlie Bowins Skate Park (McNabb Park), Ottawa** — Bronson & Gladstone; concrete (New Line, 2015; banks, ledges, rails, pyramid, quarterpipe, wallride per Trucks and Fins); community-funded. Held: no adult-friendly evidence found (no sessions, ability separation, lighting or hours in any source). Ottawa coverage satisfied instead by Legacy Skatepark (Nepean/Centrepointe).
- **Halifax Common Skatepark, Halifax NS** — Cast-in-place concrete with granite features; entered full reconstruction and replacement in June 2026, closed through mid-2027. Held: active construction closure.
- **Underpass Park, Toronto ON** — Covered urban concrete street park under Eastern/Adelaide overpasses; undergoing municipal bridge rehabilitation through early 2027 with ongoing partial facility closures. Held: infrastructure construction and partial closures.
- **Pittville Park Skatepark, Cheltenham UK** — Metal ramps on tarmac base; no floodlighting, rough rolling surface, and no evidence of adult sessions or physical ability separation. Held: surface quality and lack of adult-friendly evidence.
- **Flo Skatepark, Nottingham / Derby** — Indoor timber park; operating hub transitioned to Derby (Derbion) with Nottingham site schedule variable. Held: physical operating address in transition.
- **Palm Isle Skateshop** — 450 av. Victoria, Saint-Lambert QC J4P 2J4 (south shore, not Montréal); hours Mon–Wed 10–6, Thu–Fri 10–7, Sat 10–5, Sun 11–5. Held: new shop, no adult-friendly evidence and not in the paired park's city.
- **Brisbane shop** — Barry Kicker, 115 Gotha St, Fortitude Valley, surfaced only as a blog listing (no hours/site).
- **Adelaide shop** — nothing solid surfaced.
- **Melbourne shop** — Fast Times is a shopping-centre chain; no independent core shop found yet.
- **Grundy's Skate Store, Newcastle NSW** — long-standing skater-owned shop; historical addresses between Warners Bay and Charlestown unverified for current active retail storefront. Held: physical storefront address unconfirmed.
- **Prime Skatepark / Deluxe, Plymouth UK** — Commercial Place / Ebrington St; adult session schedules variable across facilities. Held: session schedules and operating hours require verification.
- **Kangaroo Bay Skate Park (Rosny Skatepark), Hobart / Clarence TAS** — Bastick St, Rosny; concrete competition bowl and street course; City of Clarence master planning reviews for surrounding precinct. Held: civic precinct master planning review.
- **Crushed Skate Shop, Washington DC** — 1342 U Street NW; closed physical storefront in April 2025. Held: physical storefront closed.
- **Cream City Skatepark, Milwaukee WI** — 5560 N. Park Dr; lease ended April 12th, actively looking for a new location. Held: no longer at the original address.
- **Four Seasons Skatepark, Milwaukee WI** — 200 N 25th St; permanently closed on March 31, 2026 after building sold. Held: permanently closed.
- **Kanis Skatepark, Little Rock AR** — 820 S Rodney Parham Rd; concrete. Held: renowned for its challenging deep peanut bowl; described as best suited for experienced skaters with no documented beginner-friendly features or adult sessions.
- **Trinity Skatepark, Providence RI** — downtown Providence; community-built DIY spot. Held: grassroots space with no formal beginner or adult programs and no documented lighting for evening sessions.
- **Roberts Skate Park, Omaha NE** — 730 N 78th St; 14,000 sq ft concrete park. Held: no strong evidence of adult-specific sessions, physical separation, or lighting (open dawn to dusk only).
- **Tosa Skatepark, Wauwatosa WI** — 7300 W Chestnut St. Held: no strong evidence of adult-specific sessions, physical separation, or lighting (fundraising for lights ongoing).
- **Seymour Smith Skate Park, Omaha NE** — 6802 Harrison St; 11,161 sq ft concrete. Held: no strong evidence of ability separation or adult programs.
- **Laurel Skatepark, Glen Allen VA** — 10301 Hungary Spring Rd; concrete. Held: standard transition and street features with no documented ability separation or adult-friendly sessions.
- **Renaissance Park Skatepark, Charlotte NC** — 1536 W Tyvola Rd; concrete. Held: has lights, but is a small 4,000 sq ft park noted to get crowded, with no documented beginner-friendly features or separation.
- **Oso Skate Park, Charlotte NC** — 933 Louise Ave. Held: permanently closed.
- **Osage Park, Bentonville AR** — 700 SW 16th St. Held: contains recreational amenities but no skatepark facility.
- **Clemente DIY Skatepark, Grand Rapids MI** — 546 Rumsey St SW; DIY concrete. Held: uneven surfaces and no explicit beginner separation or features typical of DIYs.
- **Skate Naked, Columbus OH** — 3790 E 5th Ave. Held: permanently closed.
- **Skate Rock City, Las Vegas NV** — 4680 Boulder Hwy. Held: roller skating rink with maple wood floor, no skateboard ramps or skatepark amenities.
- **Curbside Skatepark, Denver CO** — 4000 S Lowell Blvd. Held: permanently closed.
- **Marilla Park Skatepark (old), Morgantown WV** — Marilla Center. Held: demolished during pool reconstruction, new action sports complex in planning.
- **Magdalena Ecke YMCA Skatepark (Adult Night), Encinitas CA** — 200 Saxony Rd. Held: historical adult-specific night discontinued; open skate only.
- **Dodge Skatepark, Columbus OH** — 667 Sullivant Ave; concrete. Held: features significant advanced bowl and transition elements; known for lumpy/uneven concrete with no documented beginner ability separation or adult programs.
- **Iowa City Skatepark (Terrell Mill Park), Iowa City IA** — 1209 N Dubuque St; concrete. Held: open dawn to dusk with no dedicated night lighting, and undergoing active 2026 expansion and pump-track construction.
- **The Railyard Bike Park, Rogers AR** — 299 E Cherry St. Held: dedicated bike skill park with dirt/composite jump lines and rollers rather than a skateboard park.
- **Mount Trashmore Skatepark, Virginia Beach VA** — 310 Edwin Dr; SkateLite composite over wood framing. Held: closes at sunset with no night floodlighting, and its large elements (7-foot bowl and 13.5-foot vert ramp) cater primarily to advanced transition and vert riders; Virginia Beach coverage satisfied by lit concrete Williams Farm Skatepark.
- **Ollie's Skatepark, Florence KY** — 8171 Dixie Hwy; indoor wood warehouse skatepark. Held: permanently closed; Northern Kentucky coverage satisfied instead by municipal concrete Boone/Florence Skate Park.
- **Carmel Skatepark (Central Park), Carmel IN** — 1235 Central Park Dr E; concrete bowl and street plaza operated by Carmel Clay Parks & Recreation. Held: open sunrise to sunset only with no dedicated night lighting, and no documented ability separation or adult-specific sessions.
- **Walker Park Skatepark (Grinders Skate Park), Fayetteville AR** — 10 W 15th St; Purkis Rose concrete bowl and street plaza with push-button lights until 11pm. Held: regional skate sources note the deep bowl pockets and large stair/rail street features lean toward intermediate-to-advanced riders, with no documented beginner separation or structured lessons.
- **Davenport Skatepark (Centennial Park), Davenport IA** — 315 S Marquette St; riverfront concrete park with deep bowls and street obstacles. Held: open sunrise to 30 minutes after sunset with no night lighting, and no documented beginner separation or structured lessons; eastern Iowa coverage satisfied instead by lit Spohn Ranch concrete Riverside Skatepark in Cedar Rapids.
- **Mary Dennison Park Skatepark, Framingham MA** — 54 Beaver St; concrete park designed by Pillar Design Studios and built by Artisan Skateparks. Held: following a Nov 23, 2026 city preview of the $38.6M remediation and park redevelopment, finishing touches remain underway and the skatepark has not yet officially opened to the public.
- **Rapid City Skatepark (Memorial Park), Rapid City SD** — 209 New York St; outdoor concrete street-focused park. Held: no night lighting and no documented beginner separation or structured adult sessions.
- **Runway Bike Park (The Jones Center), Springdale AR** — 922 E Emma Ave; 2.75-acre outdoor bicycle skills park with a Velosolutions asphalt pump track. Held: open sunrise to sunset only with no night lighting, and primarily a mountain-bike training facility where skateboards are prohibited on the progressive skills course.
- **Logan Blvd. Skate Park, Chicago IL** — 2430 W Logan Blvd (N. Western Ave. & Logan Blvd.); covered ramp park beneath the I-90/94 Kennedy Expressway overpass. Held: Chicago Park District lists the facility as impacted/closed due to IDOT Kennedy Expressway bridge repairs, with community advocacy ongoing to replace the aging metal ramps with permanent concrete.
- **Crooked River Skatepark, Cleveland OH** — 1785 Merwin Ave; 15,000 sq ft Grindline public concrete park in the Flats. Held: official park site lists hours as open until sundown only with no night lighting, and no documented beginner separation or structured adult sessions; Greater Cleveland coverage satisfied instead by lit Lakewood Skatepark and Westside Skates.
- **Spearfish Skatepark (Spartan Park), Spearfish SD** — 330 State St (State & Elgin Streets); 8,800 sq ft municipal concrete skatepark. Held: while the skatepark opened after its initial ribbon-cutting postponement, `spearfish.gov/799/Spartan-Park` still publishes no operating hours, confirmed night lighting schedule, or documented beginner ability separation.
- **Las Cruces Skate Park (Walnut Street) & East Mesa Skatepark, Las Cruces NM** — 151 N Walnut St / 5589 Porter Dr; the 1998 Walnut Street park has poorly sloped, steep transitions reported as hazardous by local skaters and the *Las Cruces Sun-News*, while the newer 2022-Bond Grindline skatepark at the East Mesa Public Recreation Complex opened without published municipal operating hours or a lighting schedule on `lascruces.gov`'s Skate Parks and Tracks directory.
- **Al-Town DIY Skatepark, Memphis TN** — Midtown Memphis; community-built DIY concrete spot with homemade quarter-pipes, banks, and rails. Held: local skate guides explicitly note its rough concrete, unconventional transitions, lack of night lighting, and lack of beginner-friendly features; Memphis coverage satisfied instead by lit concrete Raleigh Springs Civic Center Skate Park and indoor Society Memphis.
- **Crossroads Park Skate Bowl, Bellevue WA** — 16000 NE 10th St; Grindline concrete pool-style bowl. Held: official City of Bellevue page lists hours as dawn to dusk only with no night lighting, and its 4-to-9.5-foot depths and over-vertical clamshell cater to advanced transition skaters without a separated beginner area; Bellevue coverage satisfied instead by Bellevue Indoor Skate Park & Highland Skate Plaza.
- **Wasilla Skate Park (Iditapark), Wasilla AK** — Swanson Ave & Tommy Moe Ave; 13,000 sq ft outdoor concrete park. Held: open dawn to dusk only per municipal code with no dedicated night lighting, and no documented beginner separation or structured programs for older skaters; Alaska coverage expanded instead with covered, LED-lit Turnaround Skate Park in Sitka.
- **Russellville Skate Park (Harmon Park), Russellville AR** — S Independence Ave & S Jonesboro Ave; Wally Hollyday / California Skateparks concrete park. Held: open daylight to dark only with no night lighting, and no documented beginner separation or structured programs; Arkansas coverage expanded instead with lit Riverfront Skate and Bike Park in Fort Smith.
- **Coonskin Skate Park, Charleston WV** — 375 Henry C. Shores Dr; Kanawha County Parks & Recreation concrete park. Held: open daylight to dusk only with no dedicated night floodlighting, and no documented ability separation or structured programs; West Virginia coverage expanded instead with lit Grindline concrete Fort Neal Skate Park in Parkersburg.
- **Skate Park of Athens (Southeast Clarke Park), Athens GA** — 4440 Lexington Rd; 14,000 sq ft concrete facility. Held: open 8am to sunset only with no night lighting, and heavily vert-focused with a 5-to-13-foot bowl complex rather than separated beginner terrain; Georgia coverage expanded instead with lit 27,000 sq ft Brook Run Skate Park in Dunwoody.
- **Dr. James A. Dillon Park Skatepark, Noblesville IN** — 6001 Edenshall Ln; concrete bowl and street park. Held: closes at dark/sunset with no dedicated night lighting for after-work sessions, and no documented ability separation or structured programs; Indiana coverage expanded instead with lit 27,000 sq ft Sunset Skatepark in Evansville.
- **Swarner Skate Park, Shawnee KS** — 15120 W 63rd St; municipal concrete bowl and flow park. Held: operates on a dawn-to-dusk daylight schedule without dedicated night lighting, and no documented beginner separation or structured sessions; Kansas coverage expanded instead with lit Centennial Skate Park in Lawrence.
- **Long Branch Skateplex (Seven Presidents Oceanfront Park), Long Branch NJ** — 221 Ocean Ave N; Monmouth County Park System concrete plaza and bowl. Held: open 8am to dusk only with no night lighting, and no documented ability separation or structured sessions; New Jersey coverage expanded instead with lit Pennsauken Skatepark.
- **Orem Skatepark, Orem UT** — 355 N 1200 W; Spohn Ranch concrete plaza and bowl. Held: unlit dawn-to-dusk facility with no dedicated night lighting and no documented beginner separation or structured sessions; Utah coverage expanded instead with lit Spohn Ranch concrete Taylorsville Skatepark.
- **The Bay Omaha (Benson Community Center), Omaha NE** — 6008 Maple St; indoor community skate space. Held: official schedule restricts Thu–Sat 3pm–8pm sessions to "Youth Open Skate & Gaming" with no adult sessions (unlike The Bay Lincoln's 19+ Sunday nights); Nebraska coverage expanded instead with lit Artisan concrete Pier Park Skatepark in Grand Island.
- **Groton Skatepark (Sutton Park), Groton CT** — 185 Fort Hill Rd; municipal concrete bowl and transition park. Held: closed for a full-park municipal redevelopment project through Summer 2027.
- **K Street Skate Park (Case Street) & Marion Kreiner Park Skatepark, Casper WY** — 1701 E K St / 1120 N Kimball St. Held: K Street was permanently closed and demolished in March 2026, while the replacement Marion Kreiner facility drew local skater complaints over abrasive brushed-concrete finishing and flow issues; Wyoming coverage expanded instead with Dreamland concrete LaBonte Skate Park in Laramie.
- **7th Street Skatepark (Wilmington Skatepark), Wilmington DE** — 1180 E 7th St; community-built DIY concrete park on the 7th Street Peninsula. Held: grassroots DIY facility with no formal beginner separation, structured older-skater programs, or verified municipal lighting schedule.
- **Roosevelt Park Skatepark, Minot ND** — 909 3rd Ave NE; outdoor concrete skatepark behind Roosevelt Park pool. Held: impacted by temporary closures from local flood-mitigation construction in the park corridor.
- **Schutte Park Skatepark, Dover DE** — Electric Ave (near John W. Pitts Recreation Center); DIY concrete obstacles on an aging municipal slab. Held: open dawn to dusk only with no dedicated night lighting, and no documented beginner separation or structured municipal programs; Delaware coverage expanded instead with Evergreen concrete Epworth Skatepark in Rehoboth Beach.
- **Holmes Playground Skate Park, Plymouth MA** — 106 Summer St; renovated poured-concrete park with a bowl, street section, and whale-tail feature. Held: unlit daylight-only facility with no dedicated night floodlighting and no documented beginner separation or structured older-skater sessions.
- **I.G. Levy Memorial Park Skatepark (Pascagoula Skate Plaza), Pascagoula MS** — 3900 Chicot St; SITE Design Group concrete street plaza. Held: classified by its designers as an unlit facility with no night floodlighting, and no documented beginner separation or structured programs.
- **Perseverance Skatepark (Living Memorial Park), Brattleboro VT** — 157 Memorial Park Dr; 5,000 sq ft concrete bowl and street park. Held: official Town of Brattleboro rules restrict hours to dawn to dusk with no night floodlighting, and no documented beginner separation or structured sessions.
- **William N. Brimmer Park Skatepark, Cheyenne WY** — 3056 Windmill Rd (E Pershing Blvd & Windmill Rd); 14,800 sq ft SITE Design Group concrete bowls and street plaza. Held: explicitly classified by its designers as an unlit daylight-only facility with no night floodlighting and no documented beginner separation or structured sessions; Wyoming coverage expanded instead with lit Sheridan Community Skate Park in Thorne-Rider Park.
- **Gillette Skatepark (Dalbey Memorial Park area), Gillette WY** — 2301 S 4-J Rd; Spohn Ranch concrete bowl and street park. Held: lacks dedicated overhead night lighting for after-work sessions and has no documented physical beginner separation or structured older-skater sessions; Wyoming coverage expanded instead with lit Sheridan Community Skate Park.
- **Jamestown Skate Park (McElroy Park), Jamestown ND** — 1000 2nd Ave SE / 4th Ave SE; municipal skatepark. Held: skatepark equipment removed and placed in storage during McElroy Park field renovation and construction projects while Jamestown Parks and Recreation evaluates a replacement location; North Dakota coverage expanded instead with Lions Park Skate Park in Bismarck.
- **Renasant Park Skatepark (Pidgeon Park / Hernando Skatepark), Hernando MS** — 3335 Hwy 51 S; Evergreen Skateparks and 5th Pocket Skateparks concrete bowl and street plaza. Held: unlit daylight-only municipal facility closing at dusk/8pm with no dedicated night lighting and no documented beginner separation or structured older-skater programs; Mississippi coverage expanded instead with floodlit California Skateparks concrete Petal Skateboard Park.
- **Anacostia Park Skating Pavilion, Washington DC** — 1500 Anacostia Dr SE; covered National Park Service concrete roller-skating pavilion open daily 6am–10pm. Held: NPS regulations designate the pavilion floor for roller skates and inline skates and prohibit standard street skateboards on the rink surface; Washington DC coverage expanded instead with the Green Skate Lab concrete bowl at Langdon Park.
- **Auburn/Opelika Skate Park, Auburn AL** — 900 Country Club Dr (Indian Pines); municipal concrete bowl and street park. Held: open sunrise to sunset only with no dedicated night floodlighting and no documented beginner separation or structured older-skater programs; Alabama coverage expanded instead with bike- and scooter-free Veterans Skate Park in Alabaster.
- **Foley Skate Park (Max Griffin Park), Foley AL** — 300 W Roosevelt Ave; 6,000 sq ft municipal concrete street park. Held: unlit daylight-to-dark facility with no dedicated night floodlighting and no documented beginner separation or structured older-skater programs; Alabama coverage expanded instead with Veterans Skate Park in Alabaster.
- **Boyd Park Skate Plaza, Eau Claire WI** — 1202 Fairway St; municipal concrete skatepark along the Eau Claire River. Held: unlit sunrise-to-sunset facility with no dedicated evening lighting and no documented beginner separation or structured older-skater programs; Wisconsin coverage expanded instead with lit Lueth Park Skate Park & Pump Track in La Crosse.
- **Westerville Skatepark, Westerville OH** — 535 Park Meadow Rd; municipal concrete street and bowl park. Held: unlit daylight facility with no dedicated night floodlighting and no documented beginner separation or structured older-skater sessions; central Ohio coverage expanded instead with lit Spohn Ranch concrete Everett Park Skatepark in Newark.
- **McDowell Mountain Ranch Skatepark, Scottsdale AZ** — 15525 N Thompson Peak Pkwy; 16,000 sq ft concrete street and 10-foot bowl park. Held: City of Scottsdale requires a monitored electronic access card ($26 lifetime pass or $1 drop-in fee restricted to staffed normal operating hours with signed digital waiver); East Valley coverage expanded instead with free, floodlit 35,000 sq ft Snedigar Skate Park in Chandler.
- **Carter Jones Skate Park (Fonticello Skate Park), Richmond VA** — 2813 Bainbridge St; neighborhood concrete slab with transition and street ramps. Held: unlit facility with steep metal coping on its features (four taller features were removed by the city following an injury) and no documented beginner separation or structured older-skater programs; central Virginia coverage expanded instead with lit 30,000 sq ft Charlottesville Skate Park at McIntire Park.
- **Bethlehem Skateplaza, Bethlehem PA** — 1325 Steel Ave; 23,000 sq ft concrete street plaza on the South Bethlehem Greenway. Held: official City of Bethlehem recreation page restricts hours to dawn to dusk only, and local skate guides describe its dense, ledge-heavy street course as intense without separated beginner transition zones; Lehigh Valley coverage expanded instead with lit Grindline/Spohn Ranch concrete Jordan Park Skatepark in Allentown.
- **Woodland Skate Park & Kirklevington Skate Park, Lexington KY** — 601 E High St / 369 Redding Rd; Lexington Parks & Recreation skateparks. Held: official City of Lexington rules state that all municipal skateparks close each evening after dark with no night skating, and Woodland utilizes aging modular Skatewave ramps rather than modern ability-separated concrete.
- **Castle Point Skate Park, Hoboken NJ** — 9 Castle Point Terrace; waterfront modular ramp park on Frank Sinatra Drive. Held: undergoing demolition of remaining modular features and full reconstruction into a new poured-in-place concrete skatepark under the City of Hoboken's Maritime Park Improvements Project (Bid No. 25-10); New Jersey coverage expanded instead with SITE Design Group concrete Berry Lane Skatepark in Jersey City.
- **Bristol Sports Arena Skatepark, Hilton Head Island SC** — 4 Helmsman Way (next to Crossings Park); Town of Hilton Head Island skatepark and multipurpose rink. Held: undergoing a municipal skatepark redevelopment and new pump-track construction project; South Carolina coverage expanded instead with lit 5th Pocket concrete Matt Hughes Skate Park in Myrtle Beach.
- **Two Trails Park Skatepark, Olathe KS** — 1000 N Ridgeview Rd; neighborhood municipal skateboard and bicycle park. Held: unlit daylight-only facility with rough aging concrete and no documented beginner separation or structured programs for older skaters; Kansas coverage expanded instead with New Line concrete Harmon Park Skate Park in Prairie Village.
- **J.C. Snow Park Skatepark (St. George Skatepark), St. George UT** — 171 E 1160 S / 275 E 900 S; 15,000 sq ft outdoor concrete bowl and street park. Held: lacks dedicated overhead skatepark floodlighting for hot desert evenings and centers on 4-to-7-foot bowls without separated beginner zones; St. George coverage expanded instead with lit Omega Ramps concrete Little Valley Skate Park.
- **White Rock Skate Park, White Rock / Los Alamos NM** — 99 Sherwood Blvd; Los Alamos County modular skatepark. Held: undergoing modular ramp replacement with American Ramp Company and lacks poured-concrete ability separation; New Mexico coverage expanded instead with lit 35,000 sq ft Alamosa Skate Park in Albuquerque.
- **Canopy Yard Skatepark (Telegraph Skate Park) & Peter Pan Park Skatepark, Lincoln NE** — 7th & N Streets / 32nd & W Streets; Lincoln Parks and Recreation facilities. Held: Canopy Yard soft-launched inside the active $25M South Haymarket Park construction zone with recurring temporary construction closures, while Peter Pan Skatepark has undergone repeated resurfacing and repair closures; Lincoln outdoor coverage expanded instead with Tierra Skate Park in Tierra/Briarhurst Park alongside indoor 19+ sessions at The Bay.
- **Whitemoore Mini Action Park & Lower Marilla Park Action Sports Complex, Morgantown WV** — Whitemoore Park / E Brockway Ave; BOPARC concrete skatepark and bike jump/pump-track projects replacing the demolished 2004 Marilla Skate Park. Held: under active construction in 2026 and not yet fully open with published municipal operating hours.
- **Aberdeen Skate Park (Melgaard Park), Aberdeen SD** — 501 E Melgaard Rd; outdoor concrete park in Melgaard Park. Held: unlit daylight-only facility with aging transitions and no documented physical ability separation or structured older-skater programs; South Dakota coverage expanded instead with Evergreen Skateparks' 12,000 sq ft concrete skatepark and pump-track hybrid in Watertown.
- **Biloxi DIY Skatepark (I-110 Underpass), Biloxi MS** — Hopkins Blvd under I-110; covered community-built DIY spot beneath the I-110 bridge where the City of Biloxi installed overhead lights in 2026 to support Wednesday night sessions. Held: temporary grassroots DIY facility built with donated materials while the Gulf Coast Skatepark Association raises funds for the design phase of a permanent municipal concrete skatepark.
- **Smyrna Skate Park (George C. Wright Jr. Municipal Park), Smyrna DE** — 502 N Main St; Town of Smyrna municipal skatepark. Held: on June 3, 2026, the Town of Smyrna announced the temporary removal and closure of the skatepark due to deteriorating equipment condition and insurance coverage withdrawal while the town evaluates replacement options under its Master Parks Plan.
- **Silver Lake Park Skatepark, Middletown DE** — 70 S Cummings Dr; municipal skatepark inside Silver Lake Park. Held: built on an aging asphalt/blacktop surface with rough concrete obstacles reported by local skaters to need resurfacing, with no dedicated night lighting or documented older-skater programs.
- **Greenside Skatepark, Middletown RI** — 825 W Main Rd; private indoor concrete and Masonite ramp facility on Aquidneck Island. Held: permanently closed.
- **Billy Taylor Park Skate Area, Providence RI** — 124 Camp St; compact neighborhood concrete skate spot in Mount Hope. Held: unlit daylight-only micro spot with no documented physical ability separation or structured programs for older skaters.
- **Portland Skatepark (Dougherty Field), Portland ME** — 76 St. James St; 12,000 sq ft Artisan Skateparks concrete expansion. Held: `city: "Portland", stateProvince: "Maine"` is reserved as the negative-lookup fixture in `src/scripts/geo-distance.test.js`; Maine coverage expanded instead with American Ramp Company's 7,000 sq ft concrete facility at Hayford Park in Bangor.
- **Chattanooga Skate Park (Chattown Skate Park), Chattanooga TN** — 1801 Reggie White Blvd; municipal skatepark near First Horizon Pavilion. Held: closed since November 2025 for a multi-million-dollar poured-in-place concrete reconstruction project; renovations remain underway while local skaters use Cassette Skateshop's temporary Pocket Plaza in St. Elmo.
- **White Rock Skate Park (Gingerella Sports Complex), Westerly RI** — 49 White Rock Rd; municipal concrete skatepark. Held: Town of Westerly issued Bid No. 27-24 ("White Rock Skate Park Upgrades", closed October 2, 2026) with fall-to-spring construction work and temporary security fencing.
- **Hill Street Skate Park, Frederick MD** — 100 Hill St; 17,000 sq ft outdoor concrete skatepark. Held: operates on daylight hours without dedicated night skatepark floodlighting and is slated for complete replacement under a $1.7M City of Frederick and Grindline redesign project; Maryland coverage expanded instead with supervised Gaithersburg Skate Park at Bohrer Park.
- **Burr's Hill Park Skate Spot, Warren RI** — 540 Water St; former municipal ramp spot. Held: historical skate features were removed by the Town of Warren and the space was redeveloped into multi-use pickleball and basketball courts.
- **Bryn Mawr Meadows Park, Minneapolis MN** — 601 Morgan Ave S; Minneapolis Park and Recreation Board park. Held: contains a natural-surface wooded bicycle skills course with raised skinnies rather than a concrete skateboard park; Minneapolis outdoor coverage expanded instead with California Skateparks' Elliot Park Skate Plaza.
- **Northside Skate Park (Northside Skate Plaza), Norfolk VA** — 8401 Tidewater Dr; 20,000 sq ft Pillar Design Studios / Artisan concrete park. Held: official City of Norfolk Parks & Recreation pages list hours as sunrise to sunset only with no confirmed night floodlighting (despite conflicting OSM tags) and no documented beginner separation or structured programs for older skaters; Virginia coverage expanded instead with push-button lit Eric Brown Skate Plaza at Catoctin Park in Leesburg.
- **Switchyard Park Skatepark, Bloomington IN** — 1601 S Rogers St; Hunger Skateparks concrete bowl, snake run, and rail-themed street plaza. Held: multiple City of Bloomington uReport citizen tickets report insufficient skatepark lighting after 6–6:30pm during shorter days, and official Switchyard Park pages do not publish dedicated skatepark lighting hours or beginner separation.
- **Rob Dyrdek / DC Shoes Skate Plaza, Kettering OH** — 2801 E Stroop Rd; 42,000 sq ft SITE Design Group concrete street plaza. Held: official City of Kettering / Play Kettering pages confirm free admission and address, but neither municipal pages nor OpenStreetMap confirm night floodlighting, dedicated beginner separation, or structured older-skater sessions.
- **Rothermel Family Skate Facility (Centennial Park) & Frontier Sports Complex, Naperville IL** — 500 W Jackson Ave / 3380 Cedar Glade Dr; Naperville Park District skate facilities. Held: official park district pages restrict both facilities to 8:00am–sunset daylight hours with no night lighting and no documented beginner separation or older-skater sessions.
- **Ranney Skate Park, Lansing MI** — 3201 E Michigan Ave; 20,000 sq ft Team Pain concrete bowl and street park. Held: open daily 10:00am–dusk with no night floodlighting, closed seasonally from November 15 to April 1, and no documented beginner separation or structured sessions.
- **Medford Skatepark (Bear Creek Park), Medford OR** — 411 W 8th St / Barnett Rd; concrete bowl park. Held: regional skate guides report dawn-to-dusk unlit hours and steep 7-to-11-foot bowls catering primarily to advanced transition riders without a separated beginner zone.
- **Bellingham Waterfront Skatepark, Bellingham WA** — Downtown Waterfront District under Roeder Ave Bridge; planned $3M Grindline Skateparks facility. Held: in design and development phase following late-2025 conceptual design feedback and Port of Bellingham land acquisition; Washington Eastside coverage expanded instead with lit concrete The Edge Skate Park in Redmond.
- **East Side Sports Complex Skate Park, St. Charles IL** — Legacy Blvd off Kirk Rd; St. Charles Park District skate facility. Held: official St. Charles Park District page (`stcparks.org/skate-parks/`) lists the skatepark as under construction until Spring 2027.
- **Wheel Park Skatepark, Aurora CO** — 2465 S Chambers Rd; 20,000 sq ft 2001 SITE Design Group concrete park. Held: unlit daylight-only facility with no night lighting, aging concrete noted by local skaters as needing repair/patchwork, and no documented beginner separation or structured programs.
- **Scott Carpenter Skatepark (Boulder Skatepark), Boulder CO** — 1505 30th St; 21,000 sq ft concrete bowl and street park (SITE Design Group + 2021 Evergreen Skateparks expansion). Held: official City of Boulder page (`bouldercolorado.gov`) restricts hours to dawn to dusk without dedicated night lighting, and no documented beginner separation or structured older-skater sessions.
- **High Point Action Sports Park (High Point Skatepark), State College PA** — 855 W Whitehall Rd; 20,000 sq ft free public concrete plaza opened May 29, 2026. Held: official site (`highpointskatepark.com`) explicitly states "No lighting — no night skating" (sunrise to sunset only) with no documented beginner separation or structured older-skater programs; Pennsylvania coverage expanded instead with Reid Menzer Memorial Skatepark in York.
- **Town of Mount Pleasant Skatepark, Mount Pleasant SC** — 391 Egypt Rd (behind R.L. Jones Center); 70' × 110' concrete pad with Skatelite Pro ramps. Held: unlit daylight-only facility per OSM with mandatory full pads and no documented beginner separation or structured older-skater programs.
- **West Jordan Wheels Park Skate Park, West Jordan UT** — 8600 S & Ron Wood Park Rd; planned 20,000 sq ft concrete skatepark. Held: official City of West Jordan page (`westjordan.utah.gov/parks-department/skate/`) lists the facility as under construction; Salt Lake Valley coverage expanded instead with lit beginner-to-intermediate concrete Sandy City Skate Park.
- **Bowling Green City Park Skatepark, Bowling Green OH** — 520 Conneaut Ave; free municipal skatepark open dawn–10pm (scooters prohibited). Held: official `bgohio.gov` page confirms hours and rules, but neither municipal pages nor skate directories confirm riding surface or overhead night lighting.
- **Telulah Park Skatepark, Appleton WI** — 1300 E Newberry St; municipal skatepark. Held: Appleton Parks & Recreation announced renovation closures and `parks.appletonwi.gov` does not publish current skatepark operating hours, riding surface, or ability separation.
- **Oil City Skatepark, Oceanside NY** — 3565 Maple Ct; former indoor Long Island skatepark. Held: permanently closed.
- **Tri-Star Skateboards / Indoor Skatepark, Cleveland OH** — Brookpark Rd; indoor skatepark and retail shop. Held: permanently closed in December 2024.
- **Carson City Skatepark (Virginia Orcutt Skatepark / Mills Park), Carson City NV** — 1111 E William St; 1997 Wormhoudt concrete park. Held: unlit dawn-to-dusk hours and slated for major Mills Park Master Plan reconstruction starting in 2027; Nevada coverage expanded instead with timer-lit, beginner-to-intermediate concrete Duck Creek Park Skatepark in Las Vegas.
- **Pacific Community Park Skatepark, Vancouver WA** — 1501 NE 164th Ave; Clark County concrete bowl with cradle and small street section. Held: official Clark County page (`clark.wa.gov`) lists hours as 7am–dusk with no night lighting, and no documented beginner separation or structured older-skater sessions.
- **Walter E. Hall Park Skatepark, Everett WA** — 1226 W Casino Rd; municipal concrete skatepark. Held: official City of Everett page (`everettwa.gov`) lists hours as 6am–dusk with no night lighting, and no documented beginner separation or structured sessions.
- **American Legion Skatepark, West Des Moines IA** — 301 Vine St; Spohn Ranch concrete park. Held: official City of West Des Moines page (`wdm.iowa.gov`) restricts skatepark hours to dawn–dusk with no dedicated night lighting and no documented beginner separation or structured sessions; Iowa coverage expanded instead with lit 5am–11pm Muscatine Skate Park at Musser Park.
- **Scott Adams Memorial Skatepark (Brickyard Park), Kingsport TN** — 2016 Brickyard Park Dr; 10,000 sq ft concrete skatepark. Held: official Kingsport Parks & Recreation page (`kingsportparksandrecreation.org`) lists hours as dawn to dark with no night lighting and no documented beginner separation or older-skater sessions.
- **East Side Rec Skate Park, Saratoga Springs NY** — 226 Lake Ave; 2023 Artisan Skateparks concrete renovation. Held: official City of Saratoga Springs page (`saratogaspringsny.gov`) lists hours as dawn to dusk with no dedicated skatepark lighting and no documented beginner separation or older-skater sessions.
- **Chehalem Skatepark (Ewing Young Historical Park), Newberg OR** — 1201 S Blaine St; Dreamland concrete skatepark. Held: official Chehalem Park & Recreation District page (`cprdnewberg.org`) lists hours as dawn to dusk with no night lighting and no documented beginner separation; Willamette Valley coverage expanded instead with Evergreen Skateparks' Geer Park Skatepark in Salem.
- **Rails & Rivers Skate Park (Centennial Park), North Platte NE** — 815 W Leota St; new municipal concrete skatepark opened November 21, 2025. Held: official `northplattene.gov` and Visit North Platte pages do not yet publish confirmed operating hours, overhead night lighting, or beginner separation.
- **Battleground Skate House (Lakeview Square Mall), Battle Creek MI** — 5775 Beckley Rd; indoor nonprofit skatepark and youth center running 18+ "Fossil Friday" sessions (8pm–11pm) with staffed etiquette coaching, $12–$16 open passes, and $2 helmet rentals. Held: neither the venue site nor skatepark directories explicitly confirm the ramp/floor riding surface material (`wood` vs `concrete` vs `hybrid`).
- **Portales Action Sports Park (Rotary Park), Portales NM** — S Avenue I; June 2024 American Ramp Company Pivot Custom concrete skatepark, Velosolutions asphalt pump track, and Pro Series halfpipe. Held: official `portalesnm.gov` parks page does not publish a verified street address, operating hours, or lighting schedule.
- **Mentor Civic Center Skatepark, Mentor OH** — 8600/8604 Munson Rd; concrete skatepark inside Civic Center Park. Held: Civic Center Park is undergoing multi-year pool and site reconstruction through 2027, and `cityofmentor.com`'s current Civic Center Park page no longer lists an active skatepark facility; Ohio coverage expanded instead with lit Grindline concrete Clinton County Skate Park in Wilmington.
- **Heritage Park Skate Park, Clarksville TN** — 1671 Fort Campbell Blvd; municipal concrete skatepark inside Heritage Park Complex. Held: official `clarksvilletn.gov` restricts hours to dawn to dusk without night lighting and documents no beginner separation or older-skater programs; Middle Tennessee coverage expanded instead with Old Fort Park Skate Park & Pump Track in Murfreesboro.
- **Jeffersonville Skate Park, Jeffersonville IN** — 2107 Middle Rd; quarter-acre municipal concrete park beside the Jeffersonville Aquatic Center. Held: official `jeffparks.org` lists dawn-to-dusk unlit hours with no documented beginner separation or structured programs; Indiana coverage expanded instead with lit Grindline concrete Flounder & Friends Skatepark in Valparaiso.
- **Optimist Skatepark, Pocatello ID** — 972 N 7th Ave; 7,000–8,000 sq ft Artisan Skateparks / Pillar Design Studios concrete park opened July 2025. Held: official `pocatello.gov` does not publish operating hours, confirmed overhead night lighting, or beginner ability separation.
- **Oconomowoc Skate Park (Roosevelt Park), Oconomowoc WI** — 130 E Forest St; 2021 Evergreen Skateparks concrete bowl and street park. Held: despite 7am–9pm visitor-guide hours, neither `oconomowoc-wi.gov` nor OpenStreetMap confirm overhead skatepark night lighting or physical beginner separation.
- **The Skatepark @ Rocketown, Nashville TN** — 601 4th Ave S; 7,500 sq ft indoor skatepark and youth outreach center. Held: official site states the venue is "specially designed for teenagers and youth" with no documented older-skater sessions; Middle Tennessee coverage expanded instead with Old Fort Park Skate Park & Pump Track in Murfreesboro.
- **Poe Mill DIY Skatepark, Greenville SC** — grassroots volunteer-built concrete DIY spot. Held: unlit daylight-only DIY space without formal municipal standing, beginner separation, or structured older-skater programs.
- **Summerville Skate Park, Summerville SC** — S Magnolia St & E Richland St; municipal skatepark. Held: official `summervillesc.gov` lists dawn-to-dusk unlit hours with no confirmed riding surface or beginner separation.
- **Lancaster County Skate Park, Lancaster PA** — 99 Yeates Ct; Lancaster County concrete snake run, 4–10-foot bowls, and steel/shotcrete full pipe. Held: official `co.lancaster.pa.us` restricts hours to sunrise–sunset with no night lighting, requires full pads, and skater reviews flag rough concrete finishing; eastern Pennsylvania coverage expanded instead with lit Doylestown YMCA Skatepark.
- **Red Alert Skateboard Shop & Indoor Park, Rochester NH** — 54 Allen St Suite 2; 6,500–7,000 sq ft indoor skatepark with 1-hour lessons ($20 member / $40 non-member) and an unlimited "Bad Dad Membership" ($500/yr). Held: neither `redalertskateshop.com` nor news/directory listings explicitly confirm the indoor ramp/floor riding surface material (`wood` vs `concrete` vs `hybrid`).
- **Black Mamba Skate Park, DeWitt / Syracuse NY** — 1 Lepage Pl; indoor skatepark and roller rink running Sat–Sun 10:30am–noon beginner skateboard sessions. Held: official `blackmambaskatepark.com` does not confirm the ramp/floor riding surface material or session admission rates online.
- **The Level Up Academy (formerly Level Up Skatepark), Freehold NJ** — Freehold Raceway Mall; indoor skate academy offering beginner-focused open skate and all-ages classes after relocating from Brick Township. Held: current Freehold Raceway Mall storefront riding surface material is unconfirmed online, and open skate is limited to online-booked 30–60 min slots subject to class availability.
- **Silver Lake Skate Park, Rochester MN** — outdoor concrete skatepark beneath the bridge. Held: `rochestermn.gov` reports active improvement construction with fenced-off zones continuing through mid-summer 2027.
- **Westlake Park Skatepark, Grand Junction CO** — 18,000 sq ft concrete bowl and street park. Held: unlit daylight-only facility with steep 7-foot bowl and keyhole transitions and no documented beginner separation or structured programs; Colorado coverage expanded instead with lit New Line concrete Idaho Springs Skatepark.
- **Spalding Park Skatepark, Champaign IL** — 18,000 sq ft concrete park with 3 bowls, snake run, and street course. Held: Champaign Park District restricts the skatepark to dawn-to-dusk daylight hours with no skatepark lighting system; Illinois coverage expanded instead with lit York Commons Skate Park in Elmhurst.
- **Grinding Edge Skate Park, Orland Park IL** — 15600 West Ave; 25,000 sq ft municipal concrete park. Held: official `orlandpark.org` lists seasonal daylight-to-dusk hours only (open March 24 – November 4, closed all winter) with no night lighting and no documented beginner separation.
- **Riverside Railyard Skate Park, Great Falls MT** — 400/500 River Dr N; 27,000 sq ft Grindline concrete park with 9-foot bowl, full pipe, and clamshell. Held: official `greatfallsmt.gov/855/Riverside-Railyard-Skate-Park` restricts use strictly to daylight-to-dusk park hours (with trespass citations after hours) and emphasizes advanced vert/full-pipe terrain without documented beginner separation.
- **Kirk Park Skatepark (Bozeman Skate Park), Bozeman MT** — 2100 W Beall St; 6,000 sq ft free municipal concrete park. Held: no documented overhead night lighting, operating hours, or physical beginner separation on `bozemanmt.gov` or regional guides.
- **Kiwanis Park Skatepark, Sheboygan WI** — 726 Kiwanis Park Dr; 2018 concrete bowl and street park. Held: no confirmed overhead night lighting (fundraising for lights was still incomplete after opening and `sheboyganwi.gov` does not publish skatepark lighting or operating hours).
- **Buckwalter Skate Park, Bluffton SC** — 905 Buckwalter Pkwy; 11,000 sq ft Pillar Design / Artisan Skateparks concrete bowl and street park at Buckwalter Recreation Center. Held: neither Beaufort County Parks & Recreation (`bcscrec.com`) nor builder pages confirm skatepark night lighting or standalone outdoor operating hours (only indoor recreation center hours are published).
- **Upjohn Park Skatepark, Kalamazoo MI** — 894–1000 Walter St; small fenced prefabricated ramp park on a slab. Held: unlit (only adjacent parking lot has lights) prefab park with no documented beginner separation or structured programs; Michigan coverage expanded instead with lit Evergreen concrete Sterling Heights Skate Park.
- **Jim Warren Park Skate Plaza, Franklin TN** — 705 Boyd Mill Ave; 15,000–16,000 sq ft concrete plaza and kidney bowl. Held: official `franklintn.gov` restricts hours to dawn–dusk (closing at 5pm daily in fall/winter) with no night lighting, and its 7-to-11-foot deep bowl targets advanced transitional riders without separated beginner terrain.
- **Maple Grove Skate Plaza (Community Center), Maple Grove MN** — 12951 Weaver Lake Rd; concrete skate plaza. Held: official `maplegrovemn.gov` reports the Skate Plaza closed for the Community Center renovation and expansion project while the Park Board evaluates a replacement site.
- **Hamilton-Fairfield Skate Park, Fairfield OH** — 95 Joe Nuxhall Way; 8,000 sq ft concrete park with two bowls and halfpipe. Held: official `fairfield-city.org` lists dawn-to-dusk daylight-only hours without overhead lighting and no documented beginner separation or structured sessions; Ohio coverage expanded instead with 11pm-lit The Athens Skate Park.
- **Lexington-Diffley Skate Park, Eagan MN** — concrete skatepark at Lexington-Diffley Athletic Fields. Held: official `cityofeagan.com` restricts hours strictly to dawn–dark with no dedicated night lighting and no documented beginner separation or structured programs.
- **Horeb Springs Skatepark, Waukesha WI** — 330 Spring St; reconstructed municipal skatepark. Held: official `waukesha-wi.gov` limits seasonal hours to 10am–dusk (no later than 8pm, closed from first snowfall until spring) with no night lighting and no documented beginner separation.
- **Apollo Skate Park, Kearney NE** — 3403 7th Ave / 507 W 33rd St; 10,000 sq ft concrete skateboard/inline-only park. Held: official `cityofkearney.org` restricts hours to sunrise–sunset (conflicting with third-party lighting tags) and documents no physical beginner separation or structured programs.
- **Park Circle Skate Park (JV Morris Park), North Charleston SC** — planned reinforced-concrete facility focused on intermediate skill levels. Held: `northcharleston.org` project page lists the skatepark in pre-construction planning rather than open with published operating hours.
- **Starkville Skate Park, Starkville MS** — planned Pillar Design Studios concrete park. Held: local reporting (`cdispatch.com`) places planned opening in spring 2027.
- **Stampede Park Skatepark, Nampa ID** — 1220 11th Ave N Ext; municipal skatepark. Held: official `cityofnampa.us` restricts park hours to sunrise–sunset with no dedicated night lighting, confirmed surface, or documented beginner separation; Idaho coverage expanded instead with Dreamland concrete Guy Coles Skate Park in Ketchum.
- **Harold E. LeMay Skateboard Park (Sprinker Recreation Center), Tacoma WA** — 521 Military Rd S; large Pierce County all-concrete park. Held: requires in-person photo membership card check-in at the control room during office hours and centers on deep 9-to-11-foot bowls, an 8-to-11-foot snake run, and a 10-foot vert wall / 14-foot clamshell without a separated beginner zone.
- **Prairie Ridge Skate Park, Ankeny IA** — 1400 NW Prairie Ridge Dr; 9,000+ sq ft concrete park adjacent to Prairie Ridge Aquatic Center. Held: official `ankenyiowa.gov` publishes no operating hours or confirmed overhead night lighting, and skater reviews flag rough construction quality without separated beginner terrain.
- **Sycamore Park Skate Park, Farmington NM** — 1051 Sycamore St; skatepark with ramps, bowl, and flatbars beside a planned dirt bicycle pump track. Held: official `farmingtonnm.gov` publishes neither riding surface material, operating hours, nor confirmed overhead night lighting.
- **Linden Skatepark (Veterans Memorial Park), Linden NJ** — 2300–2450 S Wood Ave; compact concrete park. Held: local skate sources conflict on overhead lighting (`njgrind.com` lists `Lights - No` while social posts claim lights until 10pm) and `linden-nj.gov` publishes no skatepark hours or lighting schedule; New Jersey coverage expanded instead with Spohn Ranch concrete Toms River Skatepark.
- **Serious JuJu Indoor Skatepark, Kalispell MT** — free nonprofit indoor skatepark. Held: `seriousjuju.com` emphasizes youth mentoring programs and does not publish a verified street address, open-skate hours, or indoor riding surface material (`wood` vs `concrete`) on its public pages.
- **Park View Skate Park (Cookeville Skatepark), Cookeville TN** — 570 Scott Ave; 10,000 sq ft Grindline concrete bowl and street park. Held: official `cookeville-tn.gov` restricts skatepark hours to 7am–dusk (unlike the broader park's 10pm closing) with no dedicated skatepark night lighting or documented beginner separation.
- **Switzer Park Skate Park, Overland Park KS** — 10507 W 135th St; municipal concrete park with mini bowl, quarter pipes, stairs, and rails. Held: official `opkansas.gov/switzer-park` confirms night lights until 10pm for adjacent basketball, pickleball, and tennis courts but omits lighting on the skatepark section, and rider directories report the skatepark itself is unlit.
- **Westgate Indoor Skatepark, Newport News VA** — 14343 Warwick Blvd; indoor skatepark banning BMX bikes, restricting scooters to Tue/Thu/Sun, and offering $9–$22 passes and $75 private lessons. Held: neither `westgateskate.com` nor local listings explicitly confirm the indoor ramp/floor riding surface material (`wood` vs `concrete` vs `hybrid`).
- **B3 Skate Park (Pershing Park), Racine WI** — 800 Pershing Dr; 18,000 sq ft lakefront park with a beginner's area and 8am–10pm hours. Held: neither `cityofracinewi.gov` nor `visitracinecounty.com` explicitly confirms the riding surface construction (`concrete` vs `hybrid`) or overhead skatepark lighting schedule.
- **Lighthouse Skatepark, Providence / Pawtucket RI** — indoor wooden skatepark with $15 sessions and $50/hr lessons. Held: `lhsktprk.com` omits its street address on public pages and links to an active GoFundMe campaign to find a new home, leaving physical operating location unconfirmed.
- **Jeannette Taylor Skateboard Park, Richland WA** — 1185 Carondelet Dr; 22,100 sq ft Wormhoudt/Grindline concrete park with snake run, 8-foot bowl, and 10-foot pool bowl. Held: official `richlandparksandrec.com` publishes neither operating hours nor confirmed overhead LED lighting, and regional directories (`skatethestates.com`) list sunrise–sunset hours only.
- **Stevens Point Skatepark (Bukolt Park), Stevens Point WI** — 100 Bukolt Ave; 11,321 sq ft concrete street plaza and boomerang bowl. Held: official City of Stevens Point rules restrict hours to dawn–dusk with no dedicated night lighting and no documented beginner separation.
- **Valley Street Skatepark, Hot Springs AR** — 411 Valley St; compact concrete street and mini-ramp park on the Hot Springs Creek Greenway. Held: unlit daylight-only facility with no dedicated night lighting or documented beginner separation.
- **Veterans Memorial Park Skatepark, Boulder City NV** — 1650 Buchanan Blvd; municipal skatepark. Held: unlit daylight-only facility with no dedicated night lighting or documented beginner separation; southern Nevada coverage expanded instead with timer-lit concrete Silverado Ranch Park Skatepark in Las Vegas.
- **Lehi Skatepark (Pointe Meadow Park), Lehi UT** — 2000 W 2100 N; 11,000–12,000 sq ft Spohn Ranch concrete bowl and street park. Held: official `lehi-ut.gov` restricts hours to 7:30am–dusk with no dedicated night lighting; Utah coverage expanded instead with bike- and scooter-free indoor All Together Skatepark Salt Lake.
- **Reading Skatepark, Reading PA** — 601 Canal St; Grindline cast-in-place concrete park. Held: regional skate guides report daylight-only hours (sunrise–sunset) without automated night floodlighting or documented beginner separation.
