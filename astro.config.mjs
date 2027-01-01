import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import mdx from '@astrojs/mdx';
import tailwindcss from '@tailwindcss/vite';
import { redirects } from './src/data/redirects.mjs';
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

  // Retired URLs. scripts/check-duplicate-posts.mjs reads the same list.
  redirects,

  build: {
    format: 'directory',
    assets: '_assets',
  },
});
