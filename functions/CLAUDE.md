# functions/ — DigitalOcean Functions (submit + newsletter)

Loaded when working under `functions/`. The root CLAUDE.md keeps the cross-cutting rules (field contract, form-urlencoded fetch, secrets-before-merge).

## The submit function

`src/components/forms/SubmitForm.astro` posts to `/api/forms/submit`, a DigitalOcean Functions web action (`functions/packages/forms/submit/submit.js`) that emails submissions via the Resend API and redirects (303) to `/submit/thanks/`, or to the branded `/submit/error/` page on failure. Form fields normally arrive as properties of `args`; the function falls back to decoding `args.__ow_body` (base64) when DO doesn't parse them, and reads the verb from `args.http.method` (`__ow_method` is the legacy fallback). The functions component is declared in `.do/app.yaml` (route prefix `/api`) with runtime `nodejs:18` in `functions/project.yml` (`nodejs:20` is rejected by DO Functions). Two secrets must be set in the DigitalOcean control panel: `RESEND_API_KEY` (send-only key scoped to concretecomeback.com) and `SUBMIT_NOTIFY_EMAIL` (inbox that receives submissions). Sending is from `submissions@concretecomeback.com`, which requires the domain to be verified in Resend.

**Deploy/verify** — DigitalOcean does **not** re-read `.do/app.yaml` on git push; it deploys the *stored* app spec. If the stored spec drifts (e.g. a manual "app spec updated" that drops the `api` component → `/api` returns `Couldn't route the request`), add the missing part back to the stored spec (`doctl apps spec get <app-id> > spec.yaml`, edit, `doctl apps update <app-id> --spec spec.yaml`), using `.do/app.yaml` as the reference. Don't apply `.do/app.yaml` itself: it mirrors the stored spec without the encrypted secret values. After any deploy, smoke-test the wiring without submitting a real listing:

```bash
curl "https://concretecomeback.com/api/forms/submit?health=1"
# {"ok":true,"hasApiKey":true,"hasNotify":true}
```

The health check is GET-only (so a POST carrying a `health` field can't divert a real submission) and only checks env-var presence — it makes no outbound call. A send-only Resend key can only be validated by actually sending, so confirm the key itself with one real test submission. Note: DO masks any 5xx function response with a generic error page and run logs are often unreachable (`doctl apps logs --type run` → "websocket: bad handshake"), so the health check plus a test submission are the practical way to diagnose config.


## The newsletter function

`src/components/marketing/NewsletterSignup.astro` posts to `/api/forms/newsletter` (`functions/packages/forms/newsletter/newsletter.js`) and runs double opt-in: the POST only sends a signed, two-hour confirmation link. The link is a GET that renders a page with a button; only pressing it sends the confirming POST. **Never make that page submit itself.** It did until December 2026, on the assumption that email security scanners do not run scripts. Some do, and that is the likely reason 12 unrelated company addresses were confirmed during a run of 193 abusive signups (Nov 30 to Dec 3). The Resend Contact is only ever created by that POST. It needs two more secrets on the `api` component: `RESEND_CONTACTS_API_KEY` (a Resend key with Contacts access — the send-only `RESEND_API_KEY` still delivers the confirmation email) and `NEWSLETTER_CONFIRM_SECRET` (32+ random bytes used to sign links; rotating it invalidates every link in flight).

**Set both secrets in the DigitalOcean control panel before merging anything that references them.** `functions/project.yml` substitutes `${VAR}` at deploy time, and the deployer aborts the whole `forms` package — the submit function included — on an unresolved name, while the previous deployment stays live so nothing in that push ships. The secrets are app-level environment variables (app → Settings → App-Level Environment Variables); the `SECRET` entries in `.do/app.yaml` only document them, since DO deploys the stored spec, not the file.

Every confirmed subscriber is placed in the Resend segment **"Concrete Comeback"** (`35b5b4f0-ac74-4ffa-b7d3-620e4f0014ed`, hard-coded as `DEFAULT_SEGMENT_ID` in `newsletter.js`, overridable with `NEWSLETTER_SEGMENT_ID`), because the Resend team is shared with other sites and account-wide contacts include their lists too. Read the subscriber count from that segment, not from total contacts. The ID is deliberately not a `${VAR}` in `functions/project.yml`: an unresolved name there aborts the whole `forms` deploy. New contacts get the segment in the create call; returning contacts get a follow-up add-to-segment call whose failure is logged but does not block the confirmation.

Confirmation links live for two hours and are never invalidated (used links are not recorded), so the TTL is the entire replay window; `PENDING_MS` in `newsletter-signup.js` mirrors it so the prompt can return once a link is dead. Confirming always reactivates the contact — PATCH first, create on 404 — because Resend returns 2xx for a duplicate create and a create cannot be trusted to un-unsubscribe anyone. Signup abuse controls, all partial: the honeypot; a per-address, 60-second idempotency key; `isFromSite`, which returns 403 to a POST with neither a same-origin `Sec-Fetch-Site` nor this site's `Origin` (a script can forge both); and `createSendLimiter`, which allows 3 confirmation emails per client IP and 20 in total per hour (failed and deduplicated sends give their slot back) but keeps its count in instance memory, so it resets on a cold start. The total cap means one abuser can pause signups for everyone on that instance for up to an hour. The per-IP limit only works if the health check's `clientAddressHeader` is not `null`. None of these stops a slow run from a real browser. An edge rule is not available: DNS is at DigitalOcean and the Cloudflare layer in front is App Platform's own, so we cannot configure it. The next step up is a bot check such as Turnstile.

```bash
curl "https://concretecomeback.com/api/forms/newsletter?health=1"
# {"ok":true,"hasSendKey":true,"hasContactsKey":true,"hasConfirmSecret":true,"clientAddressHeader":"<header name, or null>"}
```

