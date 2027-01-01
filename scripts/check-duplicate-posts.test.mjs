import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { redirects, retiredBlogSlugs } from '../src/data/redirects.mjs';

const SCRIPT = fileURLToPath(new URL('./check-duplicate-posts.mjs', import.meta.url));
const BLOG = fileURLToPath(new URL('../src/content/blog/', import.meta.url));
const RETIRED = 'how-to-fall-without-breaking-your-wrist';

// A throwaway repo with one published post, then `change` committed on top.
function runCheck(t, change) {
  const cwd = mkdtempSync(join(tmpdir(), 'dup-posts-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  const git = (...args) => execFileSync(
    'git', ['-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', ...args],
    { cwd, stdio: 'pipe' }
  );
  const write = (slug, title) =>
    writeFileSync(join(cwd, 'src/content/blog', `${slug}.md`), `---\ntitle: "${title}"\n---\n\nBody text.\n`);

  mkdirSync(join(cwd, 'src/content/blog'), { recursive: true });
  git('init', '-q');
  write('bearing-cleaning', 'Bearing Cleaning at Home');
  git('add', '.');
  git('commit', '-qm', 'base');
  git('tag', 'base');
  change({ git, write });
  git('add', '-A');
  git('commit', '-qm', 'change');
  return spawnSync('node', [SCRIPT, '--base', 'base'], { cwd, encoding: 'utf8' });
}

test('a new post on a retired slug fails', (t) => {
  const r = runCheck(t, ({ write }) => write(RETIRED, 'Protect Yourself in a Slam'));
  assert.equal(r.status, 1);
  assert.match(r.stderr, new RegExp(`${RETIRED} is a retired slug`));
});

test('renaming a post onto a retired slug fails', (t) => {
  const r = runCheck(t, ({ git }) =>
    git('mv', 'src/content/blog/bearing-cleaning.md', `src/content/blog/${RETIRED}.md`));
  assert.equal(r.status, 1);
  assert.match(r.stderr, /is a retired slug/);
});

test('a new post on an unused slug passes', (t) => {
  const r = runCheck(t, ({ write }) => write('curb-wax', 'Choosing Curb Wax'));
  assert.equal(r.status, 0, r.stderr);
});

test('every retired post redirects straight to a live one', () => {
  assert.ok(retiredBlogSlugs.has(RETIRED));
  for (const [from, to] of Object.entries(redirects)) {
    assert.match(from, /^\/blog\/[^/]+\/$/);
    const target = to.match(/^\/blog\/([^/]+)\/$/)?.[1];
    assert.ok(target && existsSync(join(BLOG, `${target}.md`)), `${from} points to missing ${to}`);
  }
});
