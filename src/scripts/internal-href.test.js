import { test } from 'node:test';
import assert from 'node:assert/strict';
import { withTrailingSlash, rehypeTrailingSlash } from './internal-href.js';

test('adds the slash to internal page links', () => {
  assert.equal(withTrailingSlash('/about'), '/about/');
  assert.equal(withTrailingSlash('/directory/parks/us/some-park'), '/directory/parks/us/some-park/');
});

test('keeps query strings and fragments after the slash', () => {
  assert.equal(withTrailingSlash('/blog?tag=gear'), '/blog/?tag=gear');
  assert.equal(withTrailingSlash('/faq#gear'), '/faq/#gear');
});

test('leaves links that are already right, or are not pages, alone', () => {
  for (const href of ['/', '/blog/', '/blog/?tag=x', '/feed.xml', '/og-default.jpg', 'https://example.com/a', '//cdn.example.com/a', '#top', 'mailto:a@b.c']) {
    assert.equal(withTrailingSlash(href), href);
  }
});

test('rehype plugin rewrites anchors anywhere in the tree', () => {
  const tree = {
    type: 'root',
    children: [{ type: 'element', tagName: 'p', properties: {}, children: [
      { type: 'element', tagName: 'a', properties: { href: '/directory/parks' }, children: [] },
      { type: 'element', tagName: 'a', properties: { href: 'https://example.com' }, children: [] },
    ] }],
  };
  rehypeTrailingSlash()(tree);
  const [a, b] = tree.children[0].children;
  assert.equal(a.properties.href, '/directory/parks/');
  assert.equal(b.properties.href, 'https://example.com');
});
