// "Video has been deleted" can flash while a clip renders, so only a lasting warning counts.
let gone = 0;
if (job.reopened) {
  // A reopened project starts an empty chat; its clips are in the media grid, under Videos.
  await waitPrompt();
  await page.getByRole("button", { name: "Videos", exact: true }).first().click({ timeout: 15000 });
  await page.waitForTimeout(3000);
  const box = await page.evaluate(() => {
    const el = Array.from(document.querySelectorAll("[role=group]")).find((e) => { const r = e.getBoundingClientRect(); return r.width > 180 && r.height > 100; });
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return [r.x + r.width / 2, r.y + Math.min(r.height, innerHeight - r.y) / 2];
  });
  if (!box) throw new Error("STOP: no clip in this project yet");
  await page.mouse.click(box[0], box[1]);
  await waitFor(async () => page.url().includes("/edit/"), 30000, 1500, "the video editor");
} else await waitFor(async () => {
  gone = /Video has been deleted/.test(await bodyText()) ? gone + 1 : 0;
  if (gone >= 4) throw new Error("STOP: FLOW_DELETED, the content filter removed the clip (credits are normally refunded)");
  if (/video failed to generate/i.test(await bodyText())) throw new Error("STOP: FLOW_FAILED, Flow could not make this clip" + (/no credits were charged/i.test(await bodyText()) ? "; no credits were charged" : ""));
  return await visible(page.getByRole("button", { name: "Open video in editor" }));
}, 420000, 5000, "the clip");
if (!job.reopened) await page.getByRole("button", { name: "Open video in editor" }).first().click({ timeout: 20000 });
await page.waitForTimeout(3000);
return { label: await downloadFromEditor(job.labels) };
