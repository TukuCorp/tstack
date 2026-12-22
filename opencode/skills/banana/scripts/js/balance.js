await page.goto(job.home, { timeout: 60000 });
await page.waitForTimeout(7000); // a fading loading layer eats earlier clicks
await wall();
let balance = null;
const read = async () => {
  let all = await bodyText();
  for (const f of page.frames()) { try { all += "\n" + (await f.locator("body").innerText()); } catch (e) {} }
  const m = all.match(/([0-9][0-9,]*)\s*(?:Google Flow credits|AI credits)/);
  return m ? parseInt(m[1].replace(/,/g, ""), 10) : null;
};
for (let i = 0; i < 4 && balance == null; i++) {
  await unveil();
  await page.evaluate(() => scrollTo(0, 0));
  if (i % 2 === 0) await page.locator(".header-user-button").first().click({ timeout: 8000 }).catch(() => {});
  else await page.getByRole("button", { name: "Account details" }).first().click({ timeout: 8000 }).catch(() => {});
  for (let k = 0; k < 6 && balance == null; k++) { await page.waitForTimeout(1200); await unveil(); balance = await read(); }
}
await page.keyboard.press("Escape");
return { balance };
