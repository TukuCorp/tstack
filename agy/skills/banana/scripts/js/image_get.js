// New tiles are added last. Falling back to "the biggest picture on the page" used to download old images.
await page.waitForTimeout(2500);
const tiles = page.getByRole("button", { name: "Open image in editor" });
const n = await tiles.count();
await tiles.nth(n - 1).click({ timeout: 15000 });
await waitFor(async () => page.url().includes("/edit/"), 60000, 2000, "the image editor");
await page.waitForTimeout(2500);
return { label: await downloadFromEditor(job.labels), tiles: n };
