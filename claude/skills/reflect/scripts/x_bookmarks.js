// reflect --social: collect X bookmarks through X's own web API, one page per evaluation.
// Run it on a plain x.com page with no app code (https://x.com/robots.txt) in the user's logged-in browser.
// X's app pages (x.com/i/history, which replaced /i/bookmarks) freeze once browse attaches, and a frozen
// x.com tab blocks every other x.com tab, so never load the app or scrape the rendered feed.
// Each evaluation returns {count, done, error?}; the caller repeats until done. The last step downloads
// x-bookmarks-<date>.json (same fields social_collect.py reads). Data leaves the page only by that download.
(async () => {
  const s = window.__bmApi = window.__bmApi || {items: new Map(), cursor: null, done: false, pages: 0, qid: null, features: null};
  if (s.done) return {count: s.items.size, done: true, file: s.file};
  const BEARER = 'AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA';
  if (!s.qid) {
    // The Bookmarks query lives in a lazily loaded webpack chunk; find it from the page's chunk map.
    const html = await (await fetch('/i/history', {credentials: 'include'})).text();
    const names = {}, hashes = {};
    for (const m of html.matchAll(/(\d+):"((?:shared~)?[\w.~-]*bundle\.Bookmarks[\w.~-]*)"/g)) names[m[1]] = m[2];
    for (const id of Object.keys(names)) { const h = html.match(new RegExp('[,{]' + id + ':"([0-9a-f]{8,})"')); if (h) hashes[id] = h[1]; }
    for (const id of Object.keys(hashes)) {
      const js = await (await fetch('https://abs.twimg.com/responsive-web/client-web/' + names[id] + '.' + hashes[id] + 'a.js')).text();
      const at = js.indexOf('operationName:"Bookmarks"');
      if (at < 0) continue;
      const q = js.slice(Math.max(0, at - 60), at).match(/queryId:"([^"]+)",$/);
      const fs = js.slice(at, at + 4000).match(/featureSwitches:\[([^\]]*)\]/);
      if (!q || !fs) continue;
      s.qid = q[1];
      s.features = Object.fromEntries(fs[1].split(',').map(f => [f.replace(/"/g, ''), true]).filter(([k]) => k));
      break;
    }
    if (!s.qid) return {count: 0, done: false, error: 'Bookmarks query not found in chunks ' + JSON.stringify(names)};
  }
  const ct0 = (document.cookie.match(/(?:^|; )ct0=([^;]+)/) || [])[1];
  if (!ct0) return {count: 0, done: false, error: 'not logged in (no ct0 cookie)'};
  const vars = {count: 100, includePromotedContent: false};
  if (s.cursor) vars.cursor = s.cursor;
  const url = '/i/api/graphql/' + s.qid + '/Bookmarks?variables=' + encodeURIComponent(JSON.stringify(vars)) +
    '&features=' + encodeURIComponent(JSON.stringify(s.features));
  const r = await fetch(url, {credentials: 'include', headers: {authorization: 'Bearer ' + BEARER, 'x-csrf-token': ct0,
    'x-twitter-auth-type': 'OAuth2Session', 'x-twitter-active-user': 'yes', 'content-type': 'application/json'}});
  if (!r.ok) return {count: s.items.size, done: false, error: 'HTTP ' + r.status + ' ' + (await r.text()).slice(0, 300)};
  const data = await r.json();
  const instr = data?.data?.bookmark_timeline_v2?.timeline?.instructions || [];
  const entries = instr.flatMap(i => i.entries || []);
  let added = 0, next = null;
  const unwrap = t => t?.__typename === 'TweetWithVisibilityResults' ? t.tweet : t;
  const textOf = t => t?.note_tweet?.note_tweet_results?.result?.text || t?.legacy?.full_text || '';
  for (const e of entries) {
    if (e.content?.cursorType === 'Bottom') next = e.content.value;
    const t = unwrap(e.content?.itemContent?.tweet_results?.result);
    if (!t?.legacy) continue;
    const u = t.core?.user_results?.result;
    const sn = u?.core?.screen_name || u?.legacy?.screen_name || 'i';
    const name = u?.core?.name || u?.legacy?.name || '';
    const url = 'https://x.com/' + sn + '/status/' + t.rest_id;
    if (s.items.has(url)) continue;
    const q = unwrap(t.quoted_status_result?.result);
    const links = (t.legacy.entities?.urls || []).map(x => x.expanded_url).filter(h => h && !/x\.com|twitter\.com/.test(h));
    const bv = Object.fromEntries((t.card?.legacy?.binding_values || []).map(b => [b.key, b.value?.string_value]));
    s.items.set(url, {url, user: (name + ' @' + sn).trim(), time: new Date(t.legacy.created_at).toISOString(),
      text: textOf(t) + (q ? '\n---QUOTED---\n' + textOf(q) : ''), links: [...new Set(links)],
      card: [bv.title, bv.description].filter(Boolean).join(' ') || undefined, article: t.article ? 'X-ARTICLE' : ''});
    added++;
  }
  s.pages++;
  if (added && next && next !== s.cursor && s.pages < 100) { s.cursor = next; return {count: s.items.size, done: false}; }
  const blob = new Blob([JSON.stringify([...s.items.values()], null, 1)], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'x-bookmarks-' + new Date().toISOString().slice(0, 10) + '.json';
  (document.body || document.documentElement).appendChild(a); a.click(); a.remove();
  s.done = true; s.file = a.download;
  return {count: s.items.size, done: true, file: s.file};
})()
