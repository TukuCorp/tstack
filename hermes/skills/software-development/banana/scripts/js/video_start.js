await newProject();
let model = null;
try {
  await page.getByRole("button", { name: "Agent settings" }).first().click({ timeout: 15000 });
  await page.waitForTimeout(1500);
  await page.getByRole("button", { name: /Video defaults/ }).first().click({ timeout: 15000 });
  await page.waitForTimeout(1500);
  model = await page.evaluate((want) => {
    const el = Array.from(document.querySelectorAll("label.radio-option, .radio-option")).find((e) => (e.innerText || "").includes(want));
    if (!el) return null;
    (el.querySelector(".radio-option-label") || el).click(); el.click();
    return (el.innerText || "").trim().slice(0, 60);
  }, job.model);
  await page.waitForTimeout(1000);
} catch (e) { console.log("model not set: " + String(e).slice(0, 200)); }
await backToPrompt();
const attached = await attach(job.inputs);
if (attached !== job.inputs.length) return { attached, want: job.inputs.length, submitted: false };
await submit(job.prompt);
return { attached, model, submitted: true, url: page.url() };
