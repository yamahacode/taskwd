// Fails the build when initial-load assets exceed explicit budgets (gzip bytes).
// Budgets guard the route-level code splitting: the entry must not pull in the Apollo canvas or builders.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const dist = fileURLToPath(new URL('../dist/', import.meta.url));
const assets = join(dist, 'assets');
const gz = file => gzipSync(readFileSync(file)).length;
const html = readFileSync(join(dist, 'index.html'), 'utf8');
const initial = [...html.matchAll(/(?:src|href)="\/(assets\/[^"]+)"/g)].map(m => m[1]);
const entryJs = initial.filter(f => f.endsWith('.js'));
const entryCss = initial.filter(f => f.endsWith('.css'));

const KB = 1024;
const budgets = {
  initialJsGzip: 150 * KB,      // entry + eagerly imported chunks referenced by index.html
  initialCssGzip: 430 * KB,     // Apollo Core/Wind styles (canvas CSS lives in the lazy canvas chunk)
  lazyViewGzip: 20 * KB,        // any ordinary route chunk
  canvasChunkGzip: 650 * KB,    // Apollo React canvas, loaded only by Process Studio / Workflow Builder
};
const report = { initialJs: {}, initialCss: {}, lazy: {}, budgets };
let failed = [];
const sum = (files, bucket) => files.reduce((n, f) => (bucket[f] = gz(join(dist, f)), n + bucket[f]), 0);
const initialJs = sum(entryJs, report.initialJs);
const initialCss = sum(entryCss, report.initialCss);
if (initialJs > budgets.initialJsGzip) failed.push(`initial JS ${initialJs} > ${budgets.initialJsGzip}`);
if (initialCss > budgets.initialCssGzip) failed.push(`initial CSS ${initialCss} > ${budgets.initialCssGzip}`);

const canvas = [];
for (const name of readdirSync(assets)) {
  const rel = 'assets/' + name;
  if (!/\.(js|css)$/.test(name) || initial.includes(rel)) continue;
  const size = gz(join(assets, name));
  report.lazy[rel] = size;
  const text = name.endsWith('.js') ? readFileSync(join(assets, name), 'utf8') : '';
  const isCanvas = /^StageNode/.test(name) || /xyflow/i.test(text.slice(0, 4000));
  if (isCanvas) { canvas.push([rel, size]); continue; }
  if (name.endsWith('.js') && size > budgets.lazyViewGzip + 0 && !/^(FormStudio)/.test(name)) failed.push(`lazy chunk ${rel} ${size} > ${budgets.lazyViewGzip}`);
}
const canvasJs = canvas.filter(([f]) => f.endsWith('.js')).reduce((n, [, s]) => n + s, 0);
if (canvasJs > budgets.canvasChunkGzip) failed.push(`canvas chunk ${canvasJs} > ${budgets.canvasChunkGzip}`);
if (entryJs.some(f => /StageNode|apollo-react/i.test(f))) failed.push('entry references the canvas chunk');
report.summary = { initialJsGzip: initialJs, initialCssGzip: initialCss, canvasJsGzip: canvasJs };
writeFileSync(join(dist, 'bundle-budget.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report.summary));
if (failed.length) { console.error('Bundle budget failures:\n - ' + failed.join('\n - ')); process.exit(1); }
