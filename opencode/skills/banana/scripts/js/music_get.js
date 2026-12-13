// A generation can return one track, or two with a "which do you prefer" screen.
const more = page.getByRole("button", { name: "More options for " + job.title });
await waitFor(async () => {
  await wall();
  const pref = page.getByRole("button", { name: /No preference/i });
  if (await visible(pref)) { await pref.first().click({ timeout: 8000 }); await page.waitForTimeout(1500); const sk = page.getByRole("button", { name: /Skip/i }); if (await visible(sk)) await sk.first().click({ timeout: 8000 }); }
  return await visible(more);
}, 420000, 5000, "the track");
const n = await more.count();
const open = async () => { await page.keyboard.press("Escape"); await page.waitForTimeout(500); await more.nth(Math.min(job.index || 0, n - 1)).click({ timeout: 10000 }); await page.waitForTimeout(1200); };
// Download stays off or missing until the audio is final.
await waitFor(async () => {
  await open();
  const d = page.getByRole("menuitem", { name: /^Download/ });
  if (!(await visible(d)) || (await d.first().getAttribute("aria-disabled")) === "true") return null;
  await d.first().hover().catch(() => {});
  await page.waitForTimeout(700);
  if (!(await visible(page.getByRole("menuitem", { name: /WAV/ })))) { await d.first().click({ timeout: 5000 }); await page.waitForTimeout(1000); }
  const w = page.getByRole("menuitem", { name: /WAV/ });
  if (!(await visible(w))) { console.log("menu: " + (await page.getByRole("menuitem").allTextContents()).join(" | ")); return null; }
  await w.first().click({ timeout: 8000 });
  return true;
}, 300000, 6000, "the WAV download");
await page.waitForTimeout(4000);
return { copies: n, url: page.url() };
