await page.goto("https://www.flowmusic.app/session?t=true", { timeout: 60000 });
await page.waitForTimeout(5000);
await wall();
if (await visible(page.getByRole("button", { name: /^(Sign in|Log in|Get started)/ }))) throw new Error("STOP: Flow Music is signed out; the user has to sign in once at flowmusic.app");
const sound = page.getByRole("textbox", { name: "Sound description" });
const flip = async (name, on) => {
  const s = page.getByRole("switch", { name }).first();
  if (((await s.getAttribute("aria-checked")) === "true") !== on) await s.click({ timeout: 8000 });
  if (((await s.getAttribute("aria-checked")) === "true") !== on) throw new Error(name + " did not change");
};
// The panel can be in the page but collapsed, so test it by using it.
let ready = false;
for (let i = 0; i < 4 && !ready; i++) {
  try { await flip("Toggle advanced sound mode", true); ready = true; }
  catch (e) {
    await page.getByRole("button", { name: /(Open|Toggle) compose panel/ }).first().click({ timeout: 8000 });
    await page.waitForTimeout(3000);
  }
}
if (!ready) throw new Error("the Compose panel did not open");
await flip("Toggle instrumental mode", !job.lyrics);
if (job.lyrics) await page.getByRole("textbox", { name: "Lyrics" }).first().fill(job.lyrics);
await sound.first().fill(job.prompt);
// BPM, Length and Seed share the placeholder "Auto" and drop it once filled, so mark them while they are empty.
await page.evaluate(() => Array.from(document.querySelectorAll('input[placeholder="Auto"]')).forEach((e, i) => e.setAttribute("data-banana", ["bpm", "length", "seed"][i])));
const field = (n) => page.locator('input[data-banana="' + n + '"]');
const put = async (n, v) => { await field(n).fill(String(v)); await page.keyboard.press("Tab"); await page.waitForTimeout(400); };
if (job.bpm) await put("bpm", job.bpm);
if (job.length) await put("length", job.length);
// The title box has no name or placeholder, only an overlay label, so mark it first.
const markTitle = () => page.evaluate(() => {
  const el = Array.from(document.querySelectorAll("textarea")).find((e) => e.offsetParent && /^Add title/.test(e.parentElement.parentElement.innerText || ""));
  if (el) el.setAttribute("data-banana", "title");
  return !!el;
});
if (!(await markTitle())) {
  await page.getByRole("button", { name: "Expand Details section" }).first().click({ timeout: 8000 });
  await page.waitForTimeout(1000);
  if (!(await markTitle())) throw new Error("no title box");
}
const title = page.locator('textarea[data-banana="title"]');
await title.first().fill(job.title);
const set = { sound: await sound.first().inputValue(), bpm: await field("bpm").inputValue(), length: await field("length").inputValue(), title: await title.first().inputValue() };
if (set.sound.length !== job.prompt.length) throw new Error("the sound description was cut to " + set.sound.length + " of " + job.prompt.length + " characters");
if (job.dryRun) return { set, generated: false };
await page.getByRole("button", { name: "Generate", exact: true }).last().click({ timeout: 10000 });
await page.waitForTimeout(4000);
const t = await bodyText();
if (/buy credits|upgrade to continue|out of credits|not enough credits/i.test(t)) throw new Error("STOP: Flow Music asked for payment");
return { set, generated: true, url: page.url() };
