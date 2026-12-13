// New image, or a follow-up edit in an existing chat (job.projectUrl).
if (job.projectUrl) { await page.goto(job.projectUrl, { timeout: 60000 }); await waitPrompt(); await page.waitForTimeout(4000);
  if (!(await visible(page.getByRole("button", { name: "Open image in editor" })))) throw new Error("STOP: that chat has closed, so Flow no longer sees the image. Start a new one with the image as --ref");
}
else {
  await newProject();
  try { // one output per prompt
    await page.getByRole("button", { name: "Agent settings" }).first().click({ timeout: 10000 });
    await page.getByRole("button", { name: /Image defaults/ }).first().click({ timeout: 10000 });
    await page.getByRole("radio", { name: "x1" }).first().click({ timeout: 10000 });
    await page.waitForTimeout(800);
  } catch (e) { console.log("x1 not set: " + String(e).slice(0, 150)); }
  await backToPrompt();
}
const attached = await attach(job.inputs || []);
const want = (job.inputs || []).length;
if (attached !== want) return { attached, want, submitted: false };
const tiles = page.getByRole("button", { name: "Open image in editor" });
const before = await tiles.count().catch(() => 0);
const textLen = (await bodyText()).length;
await submit(job.prompt);
return { attached, want, submitted: true, before, textLen, url: page.url() };
