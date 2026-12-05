// reflect --social: run in the user's logged-in x.com/i/bookmarks tab (async page script).
// Scrolls until no new posts load for 6 rounds (or MAX_ROUNDS), then downloads
// x-bookmarks-<date>.json through the browser. Collect with scripts/social_collect.py --x-json.
// If the tool call times out mid-scroll, the loop keeps running in the page: rerun this script
// and it resumes from window.__bm, or read window.__bm.size to watch progress.
const MAX_ROUNDS = 120;
window.__bm = window.__bm || new Map();
const grab = () => document.querySelectorAll('article[data-testid="tweet"]').forEach(a => {
  const link = [...a.querySelectorAll('a[href*="/status/"]')].find(x => x.querySelector('time'));
  const url = link ? link.href : null;
  if (!url || window.__bm.has(url)) return;
  const text = [...a.querySelectorAll('[data-testid="tweetText"]')].map(t => t.innerText).join('\n---QUOTED---\n');
  const user = a.querySelector('[data-testid="User-Name"]')?.innerText.replace(/\n/g, ' ');
  const time = a.querySelector('time')?.getAttribute('datetime');
  const links = [...a.querySelectorAll('a[href]')].map(x => x.href).filter(h => !/x\.com|twitter\.com/.test(h));
  const card = a.querySelector('[data-testid="card.wrapper"]')?.innerText.replace(/\n/g, ' ');
  const article = a.querySelector('[data-testid*="article"]') ? 'X-ARTICLE' : '';
  window.__bm.set(url, {url, user, time, text, links: [...new Set(links)], card, article});
});
let stale = 0, last = window.__bm.size;
for (let i = 0; i < MAX_ROUNDS && stale < 6; i++) {
  grab(); window.scrollBy(0, 2500); await new Promise(r => setTimeout(r, 1200));
  if (window.__bm.size === last) stale++; else { stale = 0; last = window.__bm.size; }
}
grab();
const blob = new Blob([JSON.stringify([...window.__bm.values()], null, 1)], {type: 'application/json'});
const a = document.createElement('a');
a.href = URL.createObjectURL(blob);
a.download = `x-bookmarks-${new Date().toISOString().slice(0, 10)}.json`;
document.body.appendChild(a); a.click(); a.remove();
({count: window.__bm.size, file: a.download});
