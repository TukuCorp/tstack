// Reads the price question. Clicks nothing.
const text = await waitFor(async () => { await wall(); const t = await bodyText(); return t.includes("Approve") && t.includes("Reject") ? t : null; }, 240000, 3000, "the price question");
const at = text.lastIndexOf("Approve");
return { question: text.slice(Math.max(0, at - 700), at + 120), url: page.url() };
