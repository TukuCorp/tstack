// Saves a finished Gemini Deep Research report as Markdown. Run inside the chat's tab:
//   browse execute --tab <id> --file gemini_report.js
// Returns the temp file's path; copy it from there. Selectors checked on 2026-12-15.
const toggle = page.locator('deep-research-immersive-panel deep-research-source-lists collapsible-button button', { hasText: 'Sources used in the report' });
if (await toggle.count() && await toggle.first().getAttribute('aria-expanded') === 'false') {
  await toggle.first().click();
  await page.waitForTimeout(2500);
}

const total = await page.evaluate(() => {
  const panel = document.querySelector('deep-research-immersive-panel');
  if (!panel) return '';
  const body = panel.querySelector('#extended-response-markdown-content');
  if (!body) return '';

  const escLink = (s) => String(s).replace(/\s+/g, ' ').trim().replace(/\[/g, '\\[').replace(/\]/g, '\\]');
  const unwrapUrl = (href) => {
    if (!href) return '';
    try {
      const u = new URL(href, location.origin);
      if ((u.hostname === 'google.com' || u.hostname === 'www.google.com') && u.pathname === '/url') {
        const q = u.searchParams.get('q') || u.searchParams.get('url');
        if (q) return q;
      }
      return u.href;
    } catch (e) {
      return href;
    }
  };

  const inline = (node) => {
    if (node.nodeType === 3) return node.data.replace(/\s+/g, ' ');
    if (node.nodeType !== 1) return '';
    const tag = node.tagName;
    if (tag === 'SOURCE-FOOTNOTE') {
      const sup = node.querySelector('sup');
      const idx = sup && sup.getAttribute('data-turn-source-index');
      return idx ? '[' + idx + ']' : '';
    }
    if (['SOURCES-CAROUSEL-INLINE', 'SOURCES-CAROUSEL', 'BUTTON', 'MAT-ICON', 'GEM-ICON', 'IMMERSIVE-CONTENT-ACTIONS', 'WEB-PREVIEW', 'IFRAME', 'SCRIPT', 'STYLE'].includes(tag)) return '';
    if (tag === 'BR') return ' ';
    let inner = Array.from(node.childNodes).map(inline).join('');
    if (tag === 'CODE') {
      let t = inner.replace(/\s+/g, ' ').trim();
      if (!t) return '';
      const bt = t.includes('`') ? '``' : '`';
      return bt + t + bt;
    }
    if (tag === 'B' || tag === 'STRONG') {
      const t = inner.trim();
      return t ? '**' + t + '**' : inner;
    }
    if (tag === 'I' || tag === 'EM') {
      const t = inner.trim();
      return t ? '*' + t + '*' : inner;
    }
    if (tag === 'A') {
      const href = node.getAttribute('href') || '';
      const t = inner.replace(/\s+/g, ' ').trim();
      if (!t) return '';
      return '[' + escLink(t) + '](' + unwrapUrl(href) + ')';
    }
    return inner;
  };

  const clean = (s) => s.replace(/[ \t]+/g, ' ').replace(/\s+([.,;:!?])/g, '$1').trim();

  const renderTable = (table) => {
    const rows = Array.from(table.querySelectorAll('tr'));
    if (!rows.length) return '';
    const matrix = rows.map(tr => Array.from(tr.children).map(cell => {
      let s = inline(cell);
      s = s.replace(/\s+/g, ' ').replace(/\|/g, '\\|').trim();
      return s;
    }));
    const cols = Math.max(...matrix.map(r => r.length));
    const pad = (r) => { const c = r.slice(); while (c.length < cols) c.push(''); return c; };
    const header = pad(matrix[0]);
    const sep = header.map(() => '---');
    const lines = ['| ' + header.join(' | ') + ' |', '| ' + sep.join(' | ') + ' |'];
    for (let i = 1; i < matrix.length; i++) lines.push('| ' + pad(matrix[i]).join(' | ') + ' |');
    return lines.join('\n');
  };

  const renderCode = (el) => {
    const pre = el.tagName === 'PRE' ? el : el.querySelector('pre');
    const code = pre ? (pre.querySelector('code') || pre) : el.querySelector('code');
    if (!code) return '';
    let lang = code.getAttribute('data-code-language') || '';
    if (!lang) {
      const m = (code.className || '').toString().match(/language-([a-z0-9+#-]+)/i);
      if (m) lang = m[1];
    }
    let text = (code.textContent || '').replace(/\r\n/g, '\n').replace(/\n+$/, '');
    const fence = text.includes('```') ? '````' : '```';
    return fence + lang + '\n' + text + '\n' + fence;
  };

  const renderList = (el) => {
    const ordered = el.tagName === 'OL';
    const items = Array.from(el.children).filter(c => c.tagName === 'LI');
    const start = ordered ? parseInt(el.getAttribute('start') || '1', 10) || 1 : 1;
    return items.map((li, i) => {
      let content;
      const hasBlocks = Array.from(li.children).some(c => ['P', 'DIV', 'OL', 'UL', 'TABLE', 'PRE', 'RESPONSE-ELEMENT'].includes(c.tagName));
      if (hasBlocks) {
        content = Array.from(li.children).map(c => renderBlock(c)).filter(s => s && s.trim()).join('\n\n');
      } else {
        content = clean(inline(li));
      }
      const marker = ordered ? (start + i) + '. ' : '- ';
      const lines = content.split('\n');
      return marker + lines[0] + (lines.length > 1 ? '\n' + lines.slice(1).map(l => ' '.repeat(marker.length) + l).join('\n') : '');
    }).join('\n');
  };

  const renderBlock = (el) => {
    if (el.nodeType === 3) return el.data.trim();
    if (el.nodeType !== 1) return '';
    const tag = el.tagName;
    if (/^H[1-6]$/.test(tag)) {
      return '#'.repeat(parseInt(tag[1], 10)) + ' ' + clean(inline(el));
    }
    if (tag === 'P') return clean(inline(el));
    if (tag === 'TABLE') return renderTable(el);
    if (tag === 'PRE') return renderCode(el);
    if (tag === 'OL' || tag === 'UL') return renderList(el);
    if (tag === 'CODE-BLOCK') return renderCode(el);
    if (tag === 'BLOCKQUOTE') {
      return Array.from(el.children).map(renderBlock).filter(Boolean).join('\n\n').split('\n').map(l => '> ' + l).join('\n');
    }
    if (tag === 'HR') return '---';
    if (['SOURCES-CAROUSEL-INLINE', 'SOURCES-CAROUSEL', 'WEB-PREVIEW', 'IFRAME', 'BUTTON', 'MAT-ICON'].includes(tag)) return '';
    if (tag === 'RESPONSE-ELEMENT') {
      const cb = el.querySelector('code-block');
      if (cb) return renderCode(cb);
      if (el.querySelector('web-preview, iframe') && !(el.innerText || '').trim()) return '';
      const blocks = Array.from(el.children).map(renderBlock).filter(s => s && s.trim());
      return blocks.length ? blocks.join('\n\n') : clean(inline(el));
    }
    if (tag === 'DIV') {
      if (el.classList.contains('horizontal-scroll-wrapper')) {
        const tbl = el.querySelector('table');
        if (tbl) return renderTable(tbl);
      }
      if (el.classList.contains('attachment-container') && !(el.innerText || '').trim()) return '';
      const hasBlockKids = Array.from(el.children).some(c => /^(H[1-6]|P|DIV|OL|UL|TABLE|PRE|CODE-BLOCK|RESPONSE-ELEMENT|BLOCKQUOTE)$/.test(c.tagName));
      if (hasBlockKids) {
        const blocks = Array.from(el.childNodes).map(n => n.nodeType === 1 ? renderBlock(n) : '').filter(s => s && s.trim());
        return blocks.join('\n\n');
      }
      return clean(inline(el));
    }
    if (el.children.length && Array.from(el.children).some(c => /^(P|DIV|OL|UL|TABLE|PRE|H[1-6])$/.test(c.tagName))) {
      const blocks = Array.from(el.children).map(renderBlock).filter(s => s && s.trim());
      if (blocks.length) return blocks.join('\n\n');
    }
    return clean(inline(el));
  };

  const parts = [];
  for (const child of Array.from(body.childNodes)) {
    if (child.nodeType === 3) {
      const t = child.data.trim();
      if (t) parts.push(t);
    } else if (child.nodeType === 1) {
      const r = renderBlock(child);
      if (r && r.trim()) parts.push(r);
    }
  }

  // The page's [N] markers are positions in this list, so number every entry, including ones without a link.
  const used = Array.from(panel.querySelectorAll('.source-list.used-sources browse-web-item'));
  const text = (el, id) => (el.querySelector('[data-test-id="' + id + '"]')?.innerText || '').replace(/\s+/g, ' ').trim();
  const sources = used.map((it, i) => {
    const a = it.querySelector('a[href]');
    if (!a) return (i + 1) + '. (no link on the page)';
    const label = [text(it, 'domain-name'), text(it, 'sub-title')].filter(Boolean).join(' — ') || a.href;
    return (i + 1) + '. [' + escLink(label) + '](' + unwrapUrl(a.getAttribute('href')) + ')';
  });
  if (!sources.length && body.querySelector('source-footnote')) throw new Error('The report has citations but its source list is empty');
  if (sources.length) parts.push('## Sources used in the report\n\n' + sources.join('\n'));

  let md = parts.join('\n\n');
  md = md.replace(/\n{3,}/g, '\n\n').replace(/[ \t]+\n/g, '\n').trim() + '\n';
  window.__geminiReport = md;
  return md.length;
});
if (!total) throw new Error('No finished Deep Research report in this tab');
let md = '';
// page.evaluate refuses results over about 130,000 characters, so read the text in slices.
const chunk = 30000;
for (let i = 0; i < total; i += chunk) {
  md += await page.evaluate(([start, end]) => window.__geminiReport.slice(start, end), [i, i + chunk]);
}
const p = await files.write('gemini-dr.md', md);
return { path: String(p).replace(/^\\\\\?\\/, ''), chars: md.length };
