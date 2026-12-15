import { test } from 'node:test';
import assert from 'node:assert/strict';
import { documentTitle, metaDescription, SITE_TITLE, TITLE_MAX, DESCRIPTION_MAX } from './seo-text.js';

test('short titles get the brand suffix', () => {
  assert.equal(documentTitle('About'), `About | ${SITE_TITLE}`);
});

test('the bare site title is left alone', () => {
  assert.equal(documentTitle(SITE_TITLE), SITE_TITLE);
});

test('long titles drop the suffix instead of overflowing', () => {
  const long = 'Osteoporosis and Skateboarding: What Bone Density Means for Older Skaters';
  assert.equal(documentTitle(long), long);
  assert.ok(documentTitle('x'.repeat(40)).length <= TITLE_MAX);
});

test('descriptions within the limit pass through unchanged, with no ellipsis', () => {
  assert.equal(metaDescription('A short description.'), 'A short description.');
});

test('long descriptions are cut at a word boundary and marked', () => {
  const text = 'Word '.repeat(60);
  const out = metaDescription(text);
  assert.ok(out.length <= DESCRIPTION_MAX, `${out.length} chars`);
  assert.ok(out.endsWith('Word…'));
});

test('trailing punctuation before the cut is dropped', () => {
  const text = `${'a'.repeat(150)} bb, — ${'c'.repeat(40)}`;
  assert.equal(metaDescription(text), `${'a'.repeat(150)} bb…`);
});

test('whitespace and newlines collapse', () => {
  assert.equal(metaDescription('one\n  two'), 'one two');
});
