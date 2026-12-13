await page.goto(job.home, { timeout: 60000 });
await page.waitForTimeout(4000);
await wall();
let balance = null;
for (let i = 0; i < 3 && balance == null; i++) {
  await page.keyboard.press("Escape");
  try { await page.getByRole("button", { name: "Account details" }).first().click({ timeout: 5000 }); }
  catch (e) { await page.locator(".header-user-button").first().click({ timeout: 15000 }); }
  await page.waitForTimeout(2500);
  const m = (await bodyText()).match(/([0-9][0-9,]*)\s*(?:Google Flow credits|AI credits)/);
  if (m) balance = parseInt(m[1].replace(/,/g, ""), 10);
  await page.getByRole("button", { name: "Close account panel" }).first().click({ timeout: 5000 }).catch(() => {});
}
return { balance };
