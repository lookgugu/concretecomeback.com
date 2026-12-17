// Every page is built as /path/index.html (build.format 'directory'), so each
// canonical URL, sitemap entry and JSON-LD URL ends in a slash. Internal links
// written without one point at a different URL than the canonical, which the
// host answers with a redirect. withTrailingSlash puts the slash back on a
// site-relative page link and leaves everything else (external URLs, anchors,
// files with an extension, the root) untouched. Covered by internal-href.test.js.
export function withTrailingSlash(href) {
  if (typeof href !== 'string' || !href.startsWith('/') || href.startsWith('//')) return href;
  const match = href.match(/^([^?#]*)(.*)$/);
  const path = match[1];
  const rest = match[2];
  if (path.endsWith('/')) return href;
  const last = path.slice(path.lastIndexOf('/') + 1);
  if (last.includes('.')) return href;
  return `${path}/${rest}`;
}

// rehype plugin: applies withTrailingSlash to <a href> in Markdown/MDX content.
export function rehypeTrailingSlash() {
  const visit = (node) => {
    if (node.type === 'element' && node.tagName === 'a' && node.properties && typeof node.properties.href === 'string') {
      node.properties.href = withTrailingSlash(node.properties.href);
    }
    if (node.children) node.children.forEach(visit);
  };
  return (tree) => visit(tree);
}
