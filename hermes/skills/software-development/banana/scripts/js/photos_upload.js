// Uploads inside the album ("Select from computer"), so the user's own photos are never picked from or selected.
const chip = async () => ((await page.evaluate(() => document.querySelector('[aria-label^="Google Account:"]')?.getAttribute("aria-label") || "")).match(/[\w.+-]+@[\w.-]+/) || [""])[0].toLowerCase();
const tiles = () => page.evaluate(() => Array.from(document.querySelectorAll('a[href*="/album/"]')).map((a) => ({ href: a.href, text: (a.innerText || "").trim() })));
const title = (t) => t.text.split("\n")[0].trim();
// The list is virtual: only what is near the screen exists, so walk down and collect.
async function collect() {
  const seen = new Set();
  for (let i = 0, still = 0; i < 200 && still < 3; i++) {
    const r = await page.evaluate(() => {
      const links = Array.from(document.querySelectorAll('a[href*="/photo/"]'));
      const hrefs = links.map((a) => a.href.split("/photo/")[1].split("?")[0]);
      let el = links.length ? links[links.length - 1].parentElement : null;
      while (el && !(el.scrollHeight > el.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(el).overflowY))) el = el.parentElement;
      el = el || document.scrollingElement;
      el.scrollTop += el.clientHeight * 0.7;
      return hrefs;
    });
    const n = seen.size;
    r.forEach((h) => seen.add(h));
    still = seen.size === n ? still + 1 : 0;
    await page.waitForTimeout(900);
  }
  return seen;
}
await page.goto(job.home + "albums", { timeout: 60000 });
await waitFor(async () => { await wall(); return await chip(); }, 45000, 1500, "the Google account button");
if ((await chip()) !== job.email.toLowerCase()) throw new Error("STOP: this browser slot is not the review account set in config.json; nothing uploaded");
await page.waitForTimeout(3000);
// An existing album says "Add photos", an empty one "Select photos".
const add = page.getByRole("button", { name: /^(Add|Select) photos$/ });
async function open(href) {
  await page.goto(href, { timeout: 60000 });
  return await waitFor(async () => visible(add), 20000, 1000, "the album").catch(() => false);
}
let url = job.url && (await open(job.url)) ? job.url : null;  // the log knows our albums; the list leaves out empty ones
if (!url) {
  await page.goto(job.home + "albums", { timeout: 60000 });
  await page.waitForTimeout(4000);
  for (let i = 0; i < 12 && !url; i++) {
    const hit = (await tiles()).find((t) => title(t) === job.album);
    if (hit) url = hit.href;
    else { await page.mouse.wheel(0, 1500); await page.waitForTimeout(1000); }
  }
  if (url && !(await open(url))) throw new Error("STOP: album '" + job.album + "' is there but does not take uploads; nothing uploaded");
}
const created = !url;
if (created) {
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByRole("button", { name: "Create album" }).first().click({ timeout: 15000 });
  await waitFor(async () => page.url().includes("/album/"), 30000, 1000, "the new album");
  const box = page.getByRole("textbox", { name: "Edit album name" });
  await waitFor(async () => visible(box), 20000, 1000, "the album name box");
  await box.first().fill(job.album, { timeout: 10000 });
  await page.waitForTimeout(1500);
  url = page.url().split("?")[0];
}
const before = created ? new Set() : await collect();
if (!created) await open(url);
await page.waitForTimeout(1500);
// Photos can ignore a mouse click here, so fall back to a click from inside the page.
const tap = (re) => page.evaluate((s) => Array.from(document.querySelectorAll("button,[role=button]")).find((b) => new RegExp(s).test((b.getAttribute("aria-label") || b.innerText || "").trim()))?.click(), re);
await add.first().click({ timeout: 15000 });
const pick = page.getByRole("button", { name: "Select from computer" });
await waitFor(async () => visible(pick), 8000, 1000, "Select from computer").catch(async () => {
  await page.screenshot().catch(() => {}); // a background tab may not draw the dialog until something asks for a frame
  if (await visible(pick)) return;
  await tap("^(Add|Select) photos$");
  await page.waitForTimeout(3000);
  await page.screenshot().catch(() => {});
  await waitFor(async () => visible(pick), 30000, 1000, "Select from computer");
});
// The file input does not exist before the click, and a click while the dialog is still filling in does nothing.
const input = page.locator('input[type="file"]');
const inputs = () => page.evaluate(() => document.querySelectorAll('input[type="file"]').length);
for (let i = 0; i < 4 && !(await inputs()); i++) {
  await page.waitForTimeout(3000);
  if (i % 2) await tap("^Select from computer$"); else await pick.first().click({ timeout: 15000 });
  await page.waitForTimeout(2000);
}
if (!(await inputs())) throw new Error("no file input after 'Select from computer'; nothing uploaded. Page: " + (await snapText()).slice(0, 600));
await input.last().setInputFiles(job.files, { timeout: 120000 });
const said = await waitFor(async () => (await bodyText()).split("\n").find((l) => /added to album|items? added|backed up (one|\d+) items?|already/i.test(l)), 480000, 2000, "the backed-up message").catch(async (e) => "none: " + (await bodyText()).slice(-300));
await page.waitForTimeout(2000);
const done = page.getByRole("button", { name: "Done" });
if (created && (await visible(done))) { await done.first().click({ timeout: 10000 }).catch(() => {}); await page.waitForTimeout(2000); }
let fresh = 0, total = 0;
for (let i = 0; i < 4 && fresh < job.files.length; i++) {  // new items can take a moment to show
  await page.goto(url, { timeout: 60000 });
  await page.waitForTimeout(4000);
  const now = await collect();
  total = now.size;
  fresh = [...now].filter((h) => !before.has(h)).length;
}
return { url, created, added: fresh, total, said };
