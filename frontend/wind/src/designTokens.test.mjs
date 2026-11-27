import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css=readFileSync(new URL('./app.css',import.meta.url),'utf8');
const entry=readFileSync(new URL('./main.tsx',import.meta.url),'utf8');
test('application CSS resolves palette via Apollo semantic tokens instead of hex values',()=>{
 assert.doesNotMatch(css, /#[0-9a-fA-F]{3,8}\b/);
 assert.doesNotMatch(css, /var\(--[\w-]+\)[0-9a-zA-Z]+/, 'malformed CSS variable followed by literal suffix');
 assert.match(css, /var\(--surface\)/);
 assert.match(css, /var\(--foreground\)/);
});
test('Apollo Core/Wind and native canvas styles are bundled under the Future Light theme',()=>{
 assert.match(entry, /@uipath\/apollo-core\/tokens\/css\/theme-variables\.css/);
 assert.match(entry, /@uipath\/apollo-wind\/styles\.css/);
 const canvas=readFileSync(new URL('./canvasStyles.ts',import.meta.url),'utf8');
 assert.match(canvas, /@uipath\/apollo-react\/canvas\/xyflow\/style\.css/);
 assert.match(canvas, /tailwind\.canvas\.css/);
 assert.doesNotMatch(entry, /apollo-react/, 'canvas styles must stay out of the entry chunk');
 assert.match(entry, /applyTheme\(document\.documentElement, readTheme\(\), document\.body\)/);
 assert.match(readFileSync(new URL('./themePreference.mjs',import.meta.url),'utf8'), /future-light/);
});

test('Future Light contrast fixes use Apollo semantic tokens without custom palette values',()=>{
 assert.match(css, /html\.future-light\s+body\.future-light\s*\{[^}]*--primary:\s*var\(--color-primary-darker\)/s);
 assert.match(css, /body\.future-light\s+\.wind-surface,[^{]*\{[^}]*--foreground-muted:\s*var\(--color-foreground-secondary\)/s);
});

test('M5 acceptance: muted text surfaces, accent text, logo and control boundaries use official tokens',()=>{
 for (const selector of ['.wind-sidebar', '.wind-topbar']) {
  assert.match(css, new RegExp('body\\.future-light\\s+' + selector.replace('.', '\\.') + '[,\\s{][^{]*\\{[^}]*--foreground-muted:\\s*var\\(--color-foreground-secondary\\)', 's'), selector);
 }
 assert.match(css, /--muted-foreground:\s*var\(--color-foreground-secondary\)/, 'Wind resolves --muted-foreground at <body>; it must be re-declared with --foreground-muted');
 assert.match(css, /html\.future-light\s+body\.future-light\s*\{[^}]*--foreground-accent:\s*var\(--color-primary-darker\)/s);
 assert.match(css, /html\.future-dark\s+body\.future-dark\s*\{[^}]*--foreground-accent:\s*var\(--color-foreground-link\)/s);
 assert.match(css, /html\.future-light\s+body\.future-light,\s*html\.future-dark\s+body\.future-dark\s*\{[^}]*--input:\s*var\(--color-foreground-de-emp\)/s);
 assert.match(css, /\.wind-logo\s*\{[^}]*background:var\(--primary\)/s);
});

test('--border is a full "1px solid <colour>" shorthand in Future themes, so it must never follow "1px solid"',()=>{
 assert.doesNotMatch(css, /solid\s+var\(--border\)/, '"1px solid var(--border)" is an invalid declaration that silently drops the border');
});

test('WCAG 1.4.12: task titles and user names wrap instead of being clipped with an ellipsis',()=>{
 for (const rule of css.match(/\.wind-(?:mini-task|user)[^{]*\{[^}]*\}/g) || []) {
  assert.doesNotMatch(rule, /text-overflow:\s*ellipsis/, rule);
 }
});

test('WCAG 1.4.11: Wind Future input/textarea/select-trigger get a token-based boundary and the workspace switcher uses it',()=>{
 assert.match(css, /\[data-slot="input"\][^{]*\{[^}]*border:\s*1px solid var\(--input\)/s);
 assert.match(css, /\.workspace-switch select\s*\{[^}]*border:1px solid var\(--input\)/s);
});

test('native selects without a component class still receive a token-based boundary',()=>{
 assert.match(css, /:where\(html\.future-light body\.future-light, html\.future-dark body\.future-dark\)\s+select\s*\{[^}]*border:1px solid var\(--input\)/s);
});

test('placeholders use official tokens (not the browser default) and stay distinguishable from entered text',()=>{
 assert.match(css, /html\.future-light body\.future-light ::placeholder\s*\{[^}]*color:\s*var\(--color-foreground-hover\)/s);
 assert.match(css, /html\.future-dark body\.future-dark ::placeholder\s*\{[^}]*color:\s*var\(--color-foreground-de-emp\)/s);
});
