(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const source = () => $("#plan-source").textContent.replace(/^\n/, "")
    // Built from parts: this file is inlined in an HTML script element, where those literals would end or alter it.
    .replace(/<\\\/script/g, "<" + "/script").replace(/<\\!--/g, "<" + "!--");

  // Task ticks persist per plan in this browser only; the plan file is never changed.
  const key = "plan-ticks:" + document.body.dataset.planKey;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem(key) || "{}"); } catch (e) { saved = {}; }
  const boxes = $$("input[data-task]");
  boxes.forEach((b) => { if (b.dataset.task in saved) b.checked = saved[b.dataset.task]; });

  function progress() {
    $$("[data-progress-for]").forEach((el) => {
      const phase = el.closest("details");
      const tasks = $$("input[data-task^='TASK-']", phase);
      const done = tasks.filter((b) => b.checked).length;
      el.textContent = done + "/" + tasks.length;
      el.classList.toggle("done", tasks.length > 0 && done === tasks.length);
    });
    const all = $$("details.phase input[data-task^='TASK-']");
    const d = $("[data-done]");
    if (d) d.textContent = all.filter((b) => b.checked).length;
  }
  boxes.forEach((b) => b.addEventListener("change", () => {
    saved[b.dataset.task] = b.checked;
    try { localStorage.setItem(key, JSON.stringify(saved)); } catch (e) { /* storage blocked: ticks last for this visit */ }
    progress();
  }));
  progress();

  // Files filter
  const filter = $("[data-file-filter]");
  if (filter) filter.addEventListener("input", () => {
    const q = filter.value.trim().toLowerCase();
    $$("table.files tbody tr").forEach((tr) => tr.classList.toggle("hide", q && !tr.dataset.path.includes(q)));
  });

  // Header and phase buttons (hidden without JS)
  $$(".actions, .phase-tools").forEach((el) => { el.hidden = false; });
  const copy = $("[data-copy]");
  if (copy) copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(source()); copy.textContent = "Copied"; }
    catch (e) { copy.textContent = "Copy blocked"; }
    setTimeout(() => { copy.textContent = "Copy Markdown"; }, 1600);
  });
  const dl = $("[data-download]");
  if (dl) dl.addEventListener("click", () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([source()], { type: "text/markdown" }));
    a.download = (location.pathname.split("/").pop() || "plan.html").replace(/\.html?$/, "") + ".md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const setAll = (open) => $$("details.phase").forEach((d) => { d.open = open; });
  const ex = $("[data-expand]"), co = $("[data-collapse]");
  if (ex) ex.addEventListener("click", () => setAll(true));
  if (co) co.addEventListener("click", () => setAll(false));

  // Opening a phase from the graph or a link expands it
  function openTarget() {
    const t = location.hash && document.getElementById(location.hash.slice(1));
    if (t && t.tagName === "DETAILS") t.open = true;
  }
  window.addEventListener("hashchange", openTarget);
  openTarget();

  // Highlight the section in view
  const links = new Map($$(".toc a").map((a) => [a.getAttribute("href").slice(1), a]));
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (!e.isIntersecting) return;
      links.forEach((a) => a.classList.remove("on"));
      const a = links.get(e.target.id);
      if (a) { a.classList.add("on"); a.parentElement.scrollTo({ left: a.offsetLeft - 16 }); }
    }), { rootMargin: "-20% 0px -70% 0px" });
    $$("main section[id]").forEach((s) => io.observe(s));
  }
})();
