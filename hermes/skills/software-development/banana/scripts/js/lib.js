// Shared helpers. banana builds each browser step as: const job = {...}; + lib.js + <step file>.
async function bodyText() { try { return await page.locator("body").innerText(); } catch (e) { return ""; } }
async function snapText() {
  // within:"body" matters: the default snapshot scopes to the open dialog and hides the prompt box.
  try { const s = await snapshot({ within: "body" }); return typeof s === "string" ? s : JSON.stringify(s); } catch (e) { return ""; }
}
async function visible(loc) { return await loc.first().isVisible().catch(() => false); }
async function waitFor(fn, timeoutMs, intervalMs, what) {
  const t0 = Date.now(); let last;
  while (Date.now() - t0 < timeoutMs) {
    try { const v = await fn(); if (v) return v; } catch (e) { if (String(e).includes("STOP:")) throw e; last = e; }
    await page.waitForTimeout(intervalMs || 2000);
  }
  throw new Error("timeout waiting for " + (what || "page") + "; last=" + String(last).slice(0, 200));
}
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const base = (p) => p.split("/").pop().split("\\").pop();
// Role clicks fail when another layer covers the button, so fall back to the snapshot ref, then an in-page click.
async function clickSmart(name) {
  try { await page.getByRole("button", { name }).first().click({ timeout: 10000 }); return "role"; } catch (e) {}
  try {
    const m = (await snapText()).match(new RegExp(esc(name) + '"[^\\n]{0,40}\\[ref=(e\\d+)'));
    if (m) { await ref(m[1]).click({ timeout: 10000 }); return "ref"; }
  } catch (e) {}
  const ok = await page.evaluate((n) => {
    const el = Array.from(document.querySelectorAll("button")).find((b) => ((b.getAttribute("aria-label") || "") + " " + (b.innerText || "")).includes(n));
    if (!el) return false;
    el.scrollIntoView({ block: "center" }); el.click(); return true;
  }, name);
  if (!ok) throw new Error("could not click " + name);
  return "evaluate";
}
async function wall() {
  const t = await bodyText();
  if (/verify it.s you|unusual activity|captcha|choose an account|2-step verification/i.test(t) || /accounts\.google\.com/.test(page.url()))
    throw new Error("STOP: sign-in or captcha page; the user has to clear it");
}
// In a background tab the loading layer's fade-out never plays, so it keeps covering the page. A screenshot forces a frame; then drop it.
async function unveil() {
  await page.screenshot().catch(() => {});
  await page.evaluate(() => document.querySelectorAll(".loading-page-fade-out").forEach((e) => e.remove()));
}
const promptBox = () => page.getByRole("textbox", { name: "What do you want to create?" });
// The side panel slides in, and clicks land on whatever is under it until it stops.
async function waitPrompt() {
  let last = "";
  await waitFor(async () => {
    await wall();
    await unveil();
    if (!(await visible(promptBox()))) return false;
    const b = await promptBox().first().boundingBox();
    const now = b ? [b.x, b.y, b.width].map(Math.round).join() : "", still = now && now === last;
    last = now;
    return still;
  }, 60000, 1200, "the Flow prompt box");
}
async function ingredientCount() { const m = (await snapText()).match(/button "(?:Image i|Video i|I)ngredient"/g); return m ? m.length : 0; }
async function newProject() {
  await page.goto(job.home, { timeout: 60000 });
  await page.waitForTimeout(2500); // let the Flow home shell settle; checking too early can click Projects mid-load and land in a project
  // Since Dec 2026 the home page opens on "Quick flows"; New project sits under the "Projects" tab.
  await waitFor(async () => {
    await wall();
    if (await visible(page.getByRole("button", { name: "New project" }))) return true;
    await page.getByRole("tab", { name: "Projects" }).first().click({ timeout: 5000 }).catch(() => {});
    return false;
  }, 45000, 2000, "New project");
  // The footer or a lazy grid can cover the button after a scroll, and the click then lands nowhere: centre it and click in-page.
  for (let i = 0; i < 3 && !page.url().includes("/project/"); i++) {
    await page.evaluate(() => { const b = Array.from(document.querySelectorAll("button")).find((e) => /New project/.test(e.innerText)); if (b) { b.scrollIntoView({ block: "center" }); b.click(); } });
    await page.waitForTimeout(7000);
  }
  await waitPrompt();
}
async function backToPrompt() {
  for (let i = 0; i < 3 && !(await visible(promptBox())); i++) {
    await page.getByRole("button", { name: "Back" }).first().click({ timeout: 10000 }).catch(() => {});
    await page.waitForTimeout(1200);
  }
  if (!(await visible(promptBox()))) await page.keyboard.press("Escape");
  await waitPrompt();
}
// Uploads do not attach themselves: each file is an option to click, sometimes followed by "Add to prompt".
// Attached images carry no file name, so the prompt has to call them "image 1", "image 2" in this order.
async function attach(paths) {
  const shown = (p) => base(p).replace(/\.mp4$/i, ""); // Flow drops .mp4 from a clip's name once it has processed it
  if (!paths.length) return 0;
  const start = await ingredientCount();
  await clickSmart("Add ingredients to the prompt box");
  await page.waitForTimeout(1500);
  try { await page.getByRole("button", { name: "Upload media" }).first().setInputFiles(paths, { timeout: 60000 }); }
  catch (e) { await page.locator('input[type="file"]').first().setInputFiles(paths, { timeout: 60000 }); }
  await page.waitForTimeout(1500);
  const agree = page.getByRole("button", { name: "I agree" });
  if (await visible(agree)) await agree.first().click({ timeout: 8000 });
  await waitFor(async () => { const t = await bodyText(); return paths.every((p) => t.includes(shown(p))) && !t.includes("Uploading"); }, 300000, 3000, "uploads");
  await page.waitForTimeout(4000);
  for (const p of paths) {
    const before = await ingredientCount();
    for (let i = 0; i < 3 && (await ingredientCount()) <= before; i++) {
      if (!(await visible(page.getByRole("button", { name: "Upload media" })))) { await clickSmart("Add ingredients to the prompt box"); await page.waitForTimeout(1500); }
      await page.getByRole("option", { name: shown(p) }).first().click({ timeout: 15000 });
      await page.waitForTimeout(1500);
      const add = page.getByRole("button", { name: "Add to prompt" });
      if (await visible(add)) { await add.first().click({ timeout: 10000 }); await page.waitForTimeout(2000); }
    }
  }
  await page.keyboard.press("Escape");
  await page.waitForTimeout(1000);
  return (await ingredientCount()) - start;
}
async function submit(text) { await promptBox().first().fill(text, { timeout: 20000 }); await page.keyboard.press("Enter"); await page.waitForTimeout(3000); }
async function decide(label) {
  if (label !== "Approve" && label !== "Reject") throw new Error("STOP: refusing decision " + label);
  const m = (await snapText()).match(new RegExp('radio "' + label + '"[^\\n]{0,40}\\[ref=(e\\d+)'));
  if (m) await ref(m[1]).click({ timeout: 10000 });
  else await page.getByRole("radio", { name: label, exact: true }).first().click({ timeout: 15000 });
  await page.waitForTimeout(2500);
  return label;
}
// Since Dec 2026 an edit is filed as a new version of the uploaded file, and the editor opens on version 1: the upload.
async function pickNewest() {
  await page.screenshot().catch(() => {}); // a background tab stops drawing; a screenshot wakes it
  const steps = page.locator(".history-step img.thumbnail"), n = await steps.count().catch(() => 0);
  if (n < 2) return n;
  await steps.nth(n - 1).scrollIntoViewIfNeeded().catch(() => {});
  await steps.nth(n - 1).click({ timeout: 15000 });
  await page.waitForTimeout(5000);
  await page.screenshot().catch(() => {});
  return n;
}
async function downloadFromEditor(labels) {
  await waitFor(async () => { const b = page.getByRole("button", { name: "Download media" }).first(); return (await b.isVisible().catch(() => false)) && (await b.isEnabled().catch(() => false)); }, 300000, 3000, "Download media");
  await pickNewest();
  await page.getByRole("button", { name: "Download media" }).first().click({ timeout: 15000 });
  await page.waitForTimeout(2500);
  for (const lab of labels) {
    const it = page.getByRole("menuitem", { name: lab });
    if (await visible(it)) { await it.first().click({ timeout: 10000 }); await page.waitForTimeout(4000); return lab; }
  }
  throw new Error("none of these download sizes are offered: " + labels.join(", "));
}
