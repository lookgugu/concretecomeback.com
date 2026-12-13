const test = require('node:test');
const assert = require('node:assert/strict');
const { createHmac } = require('node:crypto');
const { main, createToken, readToken, idempotencyKey, timeoutBudget, createSendLimiter, RATE_WINDOW_MS, TOKEN_TTL_MS, IDEMPOTENCY_BUCKET_MS } = require('./newsletter');

const ENV_KEYS = ['RESEND_API_KEY', 'RESEND_CONTACTS_API_KEY', 'NEWSLETTER_CONFIRM_SECRET'];

async function withEnvironment(fetchImpl, callback) {
  const previousFetch = global.fetch;
  const previous = Object.fromEntries(ENV_KEYS.map((key) => [key, process.env[key]]));
  process.env.RESEND_API_KEY = 'send-key';
  process.env.RESEND_CONTACTS_API_KEY = 'contacts-key';
  process.env.NEWSLETTER_CONFIRM_SECRET = 'a-long-random-test-secret';
  global.fetch = fetchImpl;
  try { return await callback(); }
  finally {
    global.fetch = previousFetch;
    for (const key of ENV_KEYS) previous[key] === undefined ? delete process.env[key] : process.env[key] = previous[key];
  }
}

async function captureWarnings(callback) {
  const warnings = [];
  const original = console.warn;
  console.warn = (...args) => warnings.push(args);
  try { await callback(); } finally { console.warn = original; }
  return warnings;
}

test('signup sends a confirmation email without creating a contact', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200 };
  }, async () => {
    const result = await main({ http: { method: 'POST' }, email: 'Skater@Example.com', consent: 'yes' });
    assert.equal(result.statusCode, 202);
    assert.deepEqual(JSON.parse(result.body), { ok: true, status: 'pending' });
    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, 'https://api.resend.com/emails');
    const payload = JSON.parse(requests[0].options.body);
    assert.deepEqual(payload.to, ['skater@example.com']);
    assert.match(payload.text, /api\/forms\/newsletter\?token=/);
    // The list moved from a monthly to a weekly cadence; the consent the
    // address is confirming must name the cadence it will actually receive.
    for (const body of [payload.subject, payload.text, payload.html]) assert.doesNotMatch(body, /monthly/i);
    assert.match(payload.text, /weekly Concrete Comeback roundup/);
    assert.match(payload.html, /weekly Concrete Comeback roundup/);
    assert.match(requests[0].options.headers['Idempotency-Key'], /^newsletter-confirmation\/[A-Za-z0-9_-]+$/);
  });
});

test('repeated signup shares one idempotency key, reports pending, and logs the suppression', async () => {
  const requests = [];
  const warnings = await captureWarnings(() => withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return requests.length === 1 ? { ok: true, status: 200 } : { ok: false, status: 409 };
  }, async () => {
    const first = await main({ http: { method: 'POST' }, email: 'Skater@Example.com', consent: 'yes' });
    const repeated = await main({ http: { method: 'POST' }, email: 'skater@example.com', consent: 'yes' });

    assert.equal(first.statusCode, 202);
    assert.equal(repeated.statusCode, 202);
    assert.deepEqual(JSON.parse(repeated.body), { ok: true, status: 'pending' });
    assert.equal(requests.length, 2);
    assert.equal(
      requests[0].options.headers['Idempotency-Key'],
      requests[1].options.headers['Idempotency-Key'],
    );
  }));

  // The visitor is told "check your inbox" either way; the log line is the only
  // evidence that no second email went out.
  assert.equal(warnings.length, 1);
  assert.equal(warnings[0][1].code, 'confirmation_email_suppressed');
  assert.doesNotMatch(JSON.stringify(warnings), /skater@example\.com/);
});

test('the idempotency key is stable within the deduplication window and rotates after a minute', () => {
  const secret = 'test-secret';
  const start = 7 * IDEMPOTENCY_BUCKET_MS + 1_000;
  assert.equal(idempotencyKey('skater@example.com', secret, start), idempotencyKey('skater@example.com', secret, start + 10_000));
  assert.notEqual(idempotencyKey('skater@example.com', secret, start), idempotencyKey('skater@example.com', secret, start + IDEMPOTENCY_BUCKET_MS));
  assert.notEqual(idempotencyKey('skater@example.com', secret, start), idempotencyKey('other@example.com', secret, start));
});

// The browser posts through fetch, and DO only parses JSON and form-urlencoded
// bodies into `args`. Anything else arrives base64-encoded in `__ow_body`, so the
// encoded-body path is the one real visitors exercise.
test('a urlencoded request body posted by the browser reaches the function', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200 };
  }, async () => {
    const body = new URLSearchParams({ _gotcha: '', consent: 'yes', email: 'Skater@Example.com' });
    const result = await main({
      http: { method: 'POST' },
      __ow_body: Buffer.from(body.toString(), 'utf8').toString('base64'),
    });

    assert.equal(result.statusCode, 202);
    assert.equal(requests.length, 1);
    assert.deepEqual(JSON.parse(requests[0].options.body).to, ['skater@example.com']);
  });
});

test('an unencoded urlencoded body is decoded too', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200 };
  }, async () => {
    const result = await main({
      http: { method: 'POST' },
      __ow_isBase64Encoded: false,
      __ow_body: 'consent=yes&email=skater%40example.com',
    });

    assert.equal(result.statusCode, 202);
    assert.equal(requests.length, 1);
  });
});

// The link in the email is a GET. It must not subscribe anyone by itself, and
// neither may the page it renders: some email security scanners run scripts, so
// a page that submits itself confirms people who never asked.
test('confirmation link waits for a person to press the button', async () => {
  let calls = 0;
  await withEnvironment(async () => { calls += 1; return { ok: true, status: 200 }; }, async () => {
    const token = createToken('skater@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'GET' }, token });
    assert.equal(result.statusCode, 200);
    assert.match(result.headers['content-type'], /text\/html/);
    assert.match(result.body, /method="post" action="\/api\/forms\/newsletter"/);
    assert.match(result.body, /name="confirmation_token"/);
    assert.match(result.body, /<button type="submit">Confirm my subscription<\/button>/);
    assert.doesNotMatch(result.body, /<script|\bon\w+=|http-equiv/i);
    assert.equal(calls, 0);
  });
});

test('health check reports all newsletter configuration without making an outbound call', async () => {
  let calls = 0;
  await withEnvironment(async () => { calls += 1; return { ok: true, status: 200 }; }, async () => {
    const result = await main({ http: { method: 'GET' }, health: '1' });
    assert.deepEqual(JSON.parse(result.body), {
      ok: true,
      hasSendKey: true,
      hasContactsKey: true,
      hasConfirmSecret: true,
      clientAddressHeader: null,
    });
    const behindProxy = await main({ http: { method: 'GET', headers: { 'cf-connecting-ip': '203.0.113.9' } }, health: '1' });
    assert.equal(JSON.parse(behindProxy.body).clientAddressHeader, 'cf-connecting-ip');
    assert.doesNotMatch(behindProxy.body, /203\.0\.113/);
    assert.equal(calls, 0);
  });
});

test('confirming reactivates an existing contact with a single update', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200 };
  }, async () => {
    const token = createToken('returning@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'POST' }, confirmation_token: token });
    assert.equal(result.headers.location, '/newsletter/confirmed/');
    assert.equal(requests.length, 2);
    assert.equal(requests[0].url, 'https://api.resend.com/contacts/returning%40example.com');
    assert.equal(requests[0].options.method, 'PATCH');
    assert.deepEqual(JSON.parse(requests[0].options.body), { unsubscribed: false });
    assert.ok(requests[0].options.signal instanceof AbortSignal);
    assert.equal(
      requests[1].url,
      'https://api.resend.com/contacts/returning%40example.com/segments/35b5b4f0-ac74-4ffa-b7d3-620e4f0014ed',
    );
    assert.equal(requests[1].options.method, 'POST');
  });
});

test('a returning subscriber is still confirmed when the segment add fails', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return requests.length === 1 ? { ok: true, status: 200 } : { ok: false, status: 500 };
  }, async () => {
    const token = createToken('returning@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'POST' }, confirmation_token: token });
    assert.equal(result.headers.location, '/newsletter/confirmed/');
    assert.equal(requests.length, 2);
  });
});

test('NEWSLETTER_SEGMENT_ID overrides the built-in segment', async () => {
  const requests = [];
  process.env.NEWSLETTER_SEGMENT_ID = 'override-segment';
  try {
    await withEnvironment(async (url, options) => {
      requests.push({ url, options });
      return { ok: true, status: 200 };
    }, async () => {
      const token = createToken('returning@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
      await main({ http: { method: 'POST' }, confirmation_token: token });
      assert.equal(requests[1].url, 'https://api.resend.com/contacts/returning%40example.com/segments/override-segment');
    });
  } finally {
    delete process.env.NEWSLETTER_SEGMENT_ID;
  }
});

test('confirming a new address creates the contact only after the update reports 404', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return requests.length === 1 ? { ok: false, status: 404 } : { ok: true, status: 201 };
  }, async () => {
    const token = createToken('skater@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'POST' }, confirmation_token: token });
    assert.equal(result.headers.location, '/newsletter/confirmed/');
    assert.equal(requests.length, 2);
    assert.equal(requests[0].options.method, 'PATCH');
    assert.equal(requests[1].url, 'https://api.resend.com/contacts');
    assert.equal(requests[1].options.method, 'POST');
    assert.deepEqual(JSON.parse(requests[1].options.body), {
      email: 'skater@example.com',
      unsubscribed: false,
      segments: [{ id: '35b5b4f0-ac74-4ffa-b7d3-620e4f0014ed' }],
    });
    assert.ok(requests[1].options.signal instanceof AbortSignal);
  });
});

test('an update failure other than 404 lands on the error page without attempting a create', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: false, status: 401 };
  }, async () => {
    const token = createToken('skater@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'POST' }, confirmation_token: token });
    assert.equal(result.headers.location, '/newsletter/error/');
    assert.equal(requests.length, 1);
  });
});

test('a confirmation whose update reports 404 and whose create fails lands on the error page', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return requests.length === 1 ? { ok: false, status: 404 } : { ok: false, status: 500 };
  }, async () => {
    const token = createToken('broken@example.com', process.env.NEWSLETTER_CONFIRM_SECRET);
    const result = await main({ http: { method: 'POST' }, confirmation_token: token });
    assert.equal(result.headers.location, '/newsletter/error/');
    assert.equal(requests.length, 2);
  });
});

test('each Resend call in a confirmation draws on one shared budget', () => {
  assert.equal(timeoutBudget(undefined), 8000);
  assert.equal(timeoutBudget(50_000, 45_000), 5_000);
  // An exhausted budget still gets a floor, so the call fails fast instead of hanging.
  assert.equal(timeoutBudget(50_000, 50_500), 1_000);
});

test('invalid consent and bot submissions do not call Resend', async () => {
  let calls = 0;
  await withEnvironment(async () => { calls += 1; return { ok: true, status: 200 }; }, async () => {
    const invalid = await main({ http: { method: 'POST' }, email: 'skater@example.com' });
    const bot = await main({ http: { method: 'POST' }, email: 'bot@example.com', consent: 'yes', _gotcha: 'filled' });
    assert.equal(invalid.statusCode, 400);
    assert.equal(bot.statusCode, 202);
    assert.equal(calls, 0);
  });
});

test('tampered and expired tokens are rejected', () => {
  const secret = 'test-secret';
  const valid = createToken('skater@example.com', secret, 1_000);
  assert.equal(readToken(`${valid}x`, secret, 2_000), null);
  assert.equal(readToken(valid, secret, 1_000 + TOKEN_TTL_MS - 1), 'skater@example.com');
  assert.equal(readToken(valid, secret, 1_000 + TOKEN_TTL_MS), null);
});

test('a signed payload without an expiry is rejected rather than living forever', () => {
  const secret = 'test-secret';
  const payload = Buffer.from(JSON.stringify({ email: 'skater@example.com' })).toString('base64url');
  const signature = createHmac('sha256', secret).update(payload).digest('base64url');
  assert.equal(readToken(`${payload}.${signature}`, secret, 2_000), null);
});

// The inline CTA on every blog post is server-rendered, so it still submits when
// the client bundle never runs. Those submissions are plain navigations and must
// land on a page; only the fetch path should ever see JSON.
test('a no-JS form submission lands on a branded page instead of raw JSON', async () => {
  const requests = [];
  await withEnvironment(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, status: 200 };
  }, async () => {
    const result = await main({
      http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8' } },
      email: 'skater@example.com',
      consent: 'yes',
    });
    assert.equal(requests.length, 1, 'the confirmation email is still sent');
    assert.equal(result.statusCode, 303);
    assert.equal(result.headers.location, '/newsletter/pending/');
    assert.equal(result.body, '');
  });
});

test('a failed no-JS submission lands on the branded error page', async () => {
  await withEnvironment(async () => ({ ok: false, status: 500, text: async () => 'nope' }), async () => {
    const result = await main({
      http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', accept: 'text/html' } },
      email: 'skater@example.com',
      consent: 'yes',
    });
    assert.equal(result.statusCode, 303);
    assert.equal(result.headers.location, '/newsletter/error/');
  });
});

test('the fetch path keeps JSON, and so does a caller that sends no Accept header', async () => {
  await withEnvironment(async () => ({ ok: true, status: 200 }), async () => {
    const asJson = await main({
      http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', accept: 'application/json' } },
      email: 'skater@example.com',
      consent: 'yes',
    });
    assert.equal(asJson.statusCode, 202);
    assert.deepEqual(JSON.parse(asJson.body), { ok: true, status: 'pending' });

    const headerless = await main({ http: { method: 'POST' }, email: 'other@example.com', consent: 'yes' });
    assert.equal(headerless.statusCode, 202);
  });
});

test('a signup that did not come from the site sends nothing', async () => {
  let calls = 0;
  await withEnvironment(async () => { calls += 1; return { ok: true, status: 200 }; }, async () => {
    const signup = (headers) => main({ http: { method: 'POST', headers }, email: 'skater@example.com', consent: 'yes' });
    assert.equal((await signup({ accept: '*/*' })).statusCode, 403);
    assert.equal((await signup({ origin: 'https://example.com' })).statusCode, 403);
    assert.equal((await signup({ origin: 'https://example.com', accept: 'text/html' })).headers.location, '/newsletter/error/');
    assert.equal(calls, 0);
    assert.equal((await signup({ Origin: 'https://www.concretecomeback.com' })).statusCode, 202);
    assert.equal((await signup({ 'sec-fetch-site': 'same-origin' })).statusCode, 202);
    assert.equal(calls, 2);
  });
});

test('one visitor address cannot trigger a run of confirmation emails', async () => {
  let calls = 0;
  const warnings = await captureWarnings(() => withEnvironment(async () => { calls += 1; return { ok: true, status: 200 }; }, async () => {
    const statuses = [];
    for (let i = 0; i < 4; i += 1) {
      const result = await main({
        http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', 'do-connecting-ip': '203.0.113.7' } },
        email: `skater${i}@example.com`,
        consent: 'yes',
      });
      statuses.push(result.statusCode);
    }
    assert.deepEqual(statuses, [202, 202, 202, 429]);
    assert.equal(calls, 3);
  }));
  assert.doesNotMatch(JSON.stringify(warnings), /203\.0\.113|example\.com/);
});

test('a send that fails or is deduplicated does not use up the limit', async () => {
  const replies = [500, 500, 500, 409, 409, 409, 'throw', 200];
  const statuses = [];
  const originalError = console.error;
  console.error = () => {};
  try {
    await captureWarnings(() => withEnvironment(async () => {
      const status = replies.shift();
      if (status === 'throw') throw new Error('network');
      return { ok: status === 200, status };
    }, async () => {
      for (let i = 0; i < 8; i += 1) {
        const result = await main({
          http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', 'do-connecting-ip': '203.0.113.20' } },
          email: 'skater@example.com',
          consent: 'yes',
        });
        statuses.push(result.statusCode);
      }
    }));
  } finally { console.error = originalError; }
  assert.deepEqual(statuses, [502, 502, 502, 202, 202, 202, 502, 202]);
});

test('a no-JS visitor over the limit is told to wait, not to request another link', async () => {
  await captureWarnings(() => withEnvironment(async () => ({ ok: true, status: 200 }), async () => {
    let result;
    for (let i = 0; i < 4; i += 1) {
      result = await main({
        http: { method: 'POST', headers: { origin: 'https://concretecomeback.com', accept: 'text/html', 'do-connecting-ip': '203.0.113.30' } },
        email: `skater${i}@example.com`,
        consent: 'yes',
      });
    }
    assert.equal(result.statusCode, 303);
    assert.equal(result.headers.location, '/newsletter/busy/');
  }));
});

test('the send limiter caps the total, gives slots back and recovers after the window', () => {
  const reserve = createSendLimiter({ perClient: 2, total: 3 });
  const release = reserve('a', 0);
  assert.ok(release);
  assert.ok(reserve('a', 1));
  assert.equal(reserve('a', 2), null);
  release();
  release();
  assert.ok(reserve('a', 2), 'a released slot can be used again, once');
  assert.equal(reserve('a', 2), null);
  assert.ok(reserve('b', 3));
  assert.equal(reserve('c', 4), null, 'the total applies to everyone');
  assert.ok(reserve('a', RATE_WINDOW_MS + 4));
});
