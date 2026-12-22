---
name: present
description: "Turn any content into a polished presentation. Use when asked to `/present`, make slides, build a deck, create a presentation, present data, visualize material, or turn notes, research, data, or documents into a shareable visual format. Two modes: `html` for an interactive browser deck and `pptx` for a PowerPoint file. Infer mode from context when not specified."
---

# present

Convert any content — notes, data, research, documents — into a polished presentation.

## Mode Selection

| Situation | Mode |
|-----------|------|
| Allotrope work output | Follow "Allotrope Decks" in the global rules (`AGENTS.md`): the house template. Those rules win over **apdeck**, which you can still use for its build and QA steps. Never for personal or other non-work decks |
| Formal deliverable, client-facing, needs a file | **pptx** |
| Internal review, browser-shareable, data/interactive | **html** |
| User says "html", "interactive", "browser" | **html** |
| User says "pptx", "powerpoint", "deck", "slides file" | **pptx** |
| Ambiguous | Ask: "HTML (interactive browser) or PowerPoint file?" |

---

## HTML Mode

Read `references/html-mode.md` for full instructions.

Single self-contained `.html` file with inline CSS/JS. Keyboard/click navigation, Chart.js for data, Mermaid for diagrams, CSS Grid layouts.

---

## PowerPoint Mode

Read `references/pptx-allotrope.md` for full instructions.

`.pptx` via pptxgenjs. The reference's palette, fonts, logo and confidentiality footer are Allotrope branding: leave them out of any non-work deck and take colors and fonts from the project or brief instead.

---

## Before Generating

Identify:
1. **Content source** — raw text, uploaded file, data tables, research?
2. **Audience** — internal Allotrope team, external partners, client?
3. **Length** — quick 5-slide overview or full 15-slide deck?
4. **Key message** — what should the audience walk away knowing?

Make reasonable defaults if unspecified; ask one focused question only if truly ambiguous.

---

## Output

Save the output file to the current working directory or a location the user specifies. Use a descriptive filename (e.g. `vida_wg_overview.html`, `vietnam_update.pptx`).
