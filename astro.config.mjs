import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import mdx from '@astrojs/mdx';
import tailwindcss from '@tailwindcss/vite';
import { rehypeTrailingSlash } from './src/scripts/internal-href.js';

export default defineConfig({
  site: 'https://concretecomeback.com',

  markdown: {
    // Internal links in posts point at the trailing-slash canonical URL.
    rehypePlugins: [rehypeTrailingSlash],
  },

  integrations: [
    mdx(),
    sitemap({
      changefreq: 'weekly',
      priority: 0.7,
      // Keep noindex confirmation/outcome pages out of the sitemap.
      filter: (page) =>
        !page.includes('/thank-you') &&
        !page.includes('/submit/') &&
        !page.includes('/newsletter/') &&
        !page.includes('/draft/'),
    }),
  ],

  vite: {
    plugins: [tailwindcss()],
  },

  output: 'static',

  // pre-skate-warm-up-routine duplicated warm-up-routine-for-adult-skaters (same
  // author, same routine, four days apart) and was consolidated into it; keep the
  // old URL alive rather than 404 anyone who bookmarked or shared it.
  redirects: {
    '/blog/pre-skate-warm-up-routine/': '/blog/warm-up-routine-for-adult-skaters/',

    // 2026-12-31: 25 overlapping posts folded into 17 stronger ones after a content
    // audit. Never reuse these slugs for new posts.
    '/blog/steph-gilmore-return-lessons-for-adult-skaters/': '/blog/stephanie-gilmore-comeback-because-she-missed-it/',
    '/blog/how-to-fall-safely-after-40/': '/blog/how-to-fall-skateboarding-adults/',
    '/blog/how-to-fall-safely-skateboarding/': '/blog/how-to-fall-skateboarding-adults/',
    '/blog/how-to-fall-without-breaking-your-wrist/': '/blog/how-to-fall-skateboarding-adults/',
    '/blog/skating-with-arthritis-chronic-joint-pain/': '/blog/skating-with-arthritis-or-an-old-injury/',
    '/blog/cupsole-vs-vulcanized-skate-shoes-older-skaters/': '/blog/skate-shoes-for-adults-over-40/',
    '/blog/skate-shoe-outsole-rubber-tread-durability-guide/': '/blog/skate-shoes-for-adults-over-40/',
    '/blog/sleep-most-underrated-skate-recovery-tool/': '/blog/sleep-for-older-skaters/',
    '/blog/connective-tissue-gap-older-skaters/': '/blog/millennial-joints-at-40/',
    '/blog/nutrition-for-older-skaters/': '/blog/what-to-eat-the-day-you-skate/',
    '/blog/skateboarding-zone-2-heart-rate-training/': '/blog/skateboarding-counts-as-real-exercise/',
    '/blog/does-skateboarding-build-your-vo2-max/': '/blog/skateboarding-counts-as-real-exercise/',
    '/blog/menopause-mood-why-skateboarding-helps/': '/blog/perimenopause-joints-and-skateboarding/',
    '/blog/lessons-from-surfing-and-cycling-comebacks/': '/blog/crossover-athletes-cycling-surfing-to-skateboarding/',
    '/blog/skate-dad-drop-off-routine/': '/blog/skate-dad-identity-shift/',
    '/blog/skate-dad-vs-soccer-dad/': '/blog/skate-dad-identity-shift/',
    '/blog/watching-your-kids-lessons-leads-to-your-own-comeback/': '/blog/skate-dad-identity-shift/',
    '/blog/why-adult-skaters-quit-at-six-months/': '/blog/first-six-months-back-what-to-expect/',
    '/blog/october-reset-building-your-skating-base/': '/blog/year-round-skating-guide-for-adults/',
    '/blog/september-is-the-best-month-to-get-back-on-a-board/': '/blog/year-round-skating-guide-for-adults/',
    '/blog/late-autumn-skate-planning-older-skaters/': '/blog/year-round-skating-guide-for-adults/',
    '/blog/prehab-for-adult-skaters/': '/blog/orthopedic-checklist-for-skaters-over-40/',
    '/blog/in-session-joint-management-guide/': '/blog/knee-braces-for-adult-skaters/',
    '/blog/finding-skate-time-with-a-family-at-home/': '/blog/skating-when-your-partner-doesnt/',
    '/blog/why-skaters-skip-gear-even-when-they-know-better/': '/blog/safety-gear-guide/',
  },

  build: {
    format: 'directory',
    assets: '_assets',
  },
});
