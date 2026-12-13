// Images must be free. Any positive price or Approve/Reject question is rejected, never approved.
let switched = null, switchedAt = 0;
const found = await waitFor(async () => {
  await wall();
  const t = (await bodyText());
  const fresh = t.slice(Math.max(0, job.textLen - 200));
  const quota = page.getByRole("radio", { name: /Nano Banana 2\.1/ });
  if (!switched && (await visible(quota))) {
    if (!job.fallback) return { quota: true };
    await quota.first().click({ timeout: 10000 });
    switched = "Nano Banana 2.1"; switchedAt = Date.now();
    return null;
  }
  for (const re of [/cost(?:ing|s)?(?:\s+is)?\s*[:\-]?\s*([0-9][0-9,]*)\s*credits/i, /charg\w*\s+([0-9][0-9,]*)\s*credits/i, /([0-9][0-9,]*)\s*credits?\s*(?:to generate|will be deducted|per generation)/i]) {
    const m = fresh.match(re);
    if (m && parseInt(m[1].replace(/,/g, ""), 10) > 0) return { cost: parseInt(m[1].replace(/,/g, ""), 10) };
  }
  if (await visible(page.getByRole("radio", { name: "Approve", exact: true }))) return { cost: "unknown" };
  const busy = await visible(page.getByRole("button", { name: "Stop" }));
  const n = await page.getByRole("button", { name: "Open image in editor" }).count().catch(() => 0);
  if (!busy && n > job.before) return { ready: true };
  if (!busy && /unable to generate|cannot generate|can'?t generate|generation failed|has been deleted/i.test(fresh)) return { failed: fresh.slice(-600) };
  // The switch turn makes no image itself; the caller sends the prompt again.
  if (switched && !busy && Date.now() - switchedAt > 75000) return { resend: true };
  return null;
}, job.timeoutMs || 600000, 3000, "the image");
if (found.cost) { const r = await decide("Reject").catch((e) => "not clicked: " + e); return { ...found, rejected: r, url: page.url() }; }
return { ...found, switched, url: page.url() };
