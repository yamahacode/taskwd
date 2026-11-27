// Client-side appearance preference only. Shares the legacy storage key so the choice carries
// across both frontends. No backend API is involved or invented.
export const THEME_KEY = 'taskafdy_theme';
export const normalizeTheme = (value) => (value === 'dark' ? 'dark' : 'light');
export function readTheme(storage) {
  try { const target = storage === undefined ? window.localStorage : storage;
    return normalizeTheme(target?.getItem(THEME_KEY)); } catch { return 'light'; }
}
export function saveTheme(storage, value) {
  const theme = normalizeTheme(value);
  try { const target = storage === undefined ? window.localStorage : storage;
    target?.setItem(THEME_KEY, theme); } catch { /* storage unavailable: preference lasts for this page only */ }
  return theme;
}
// Apollo Core scopes its dark tokens to `body.dark` (specificity beats the :root defaults),
// so the class must be set on every element passed in (document.documentElement and document.body).
export function applyTheme(root, value, ...others) {
  const theme = normalizeTheme(value);
  for (const el of [root, ...others].filter(Boolean)) {
    // Apollo Wind also stamps `future-light` on <body>, which outranks plain `.dark`, so both families are kept in sync.
    for (const name of ['dark', 'future-dark']) el.classList.toggle(name, theme === 'dark');
    for (const name of ['light', 'future-light']) el.classList.toggle(name, theme !== 'dark');
    el.dataset.theme = theme;
  }
  return theme;
}
