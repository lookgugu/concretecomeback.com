// Build-time helpers for <title> and meta description text. Imported by
// SEOHead.astro and the directory detail pages; covered by seo-text.test.js.

export const SITE_TITLE = 'Concrete Comeback';
const SUFFIX = ` | ${SITE_TITLE}`;

// Google shows roughly 60 characters of a title. The brand suffix is appended
// only while the whole title stays within TITLE_MAX; past that it would push
// the page's own words out of the snippet, and og:site_name already carries
// the brand for social cards.
export const TITLE_MAX = 65;

export function documentTitle(title) {
  if (title === SITE_TITLE || title.endsWith(SUFFIX)) return title;
  return title.length + SUFFIX.length <= TITLE_MAX ? `${title}${SUFFIX}` : title;
}

// Search snippets cut off around 155–160 characters; the blog schema caps its
// own descriptions at 165, so the generated ones stay inside the same limit.
export const DESCRIPTION_MAX = 160;

// Shortens text to at most `max` characters at a word boundary, adding an
// ellipsis only when something was actually cut.
export function metaDescription(text, max = DESCRIPTION_MAX) {
  const clean = String(text).replace(/\s+/g, ' ').trim();
  if (clean.length <= max) return clean;
  const room = clean.slice(0, max - 1);
  const lastSpace = room.lastIndexOf(' ');
  const cut = lastSpace > max * 0.6 ? room.slice(0, lastSpace) : room;
  return `${cut.replace(/[\s,;:.—–-]+$/, '')}…`;
}
