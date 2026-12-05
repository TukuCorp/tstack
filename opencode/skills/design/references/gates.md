# Gates and the state toggle

`gates.py <run>` checks every `options/*/index.html` (or a single file passed with `--only <name>`) and writes `<run>/gates.json` and `<run>/shots/<option>/*.png`. It exits 1 if any option fails. Look at the PNGs yourself afterwards: the gates catch defects, not blandness.

| Gate | What fails it | How it runs |
|---|---|---|
| slop | The AI-default patterns in unslop's design scan | Static scan of the HTML and CSS, no browser |
| layout | Horizontal overflow, or visible controls off-screen, on phone (iPhone 15) or desktop (1440) | Bundled `shot.py` driving browse with device emulation |
| a11y | axe-core violations of impact `serious` or `critical` | browse loads axe-core 4.10.2 from cdnjs. If the network is down or browse is not connected, the result is `skipped`, never `pass` |

Use `--skip layout,a11y` for a quick slop-only pass while drafting. Run the full gates before the picker.

## Slop patterns

The slop gate runs the unslop skill's `scripts/design_scan.py`, the same scan unslop's rule 46 uses on any page. Its rules and fixes are in unslop's `references/design-tells.md`: the AI-default look (purple gradients, cream backgrounds, template fonts, eyebrow labels, glows, big radii, glass panels, fade-up on every section and more). `python -X utf8 <unslop>/scripts/design_scan.py --rules` prints the list. FAIL rules fail the option; the rest warn. The gate adds two mockup-only checks: `external-assets` (fail: anything loaded from outside the file except Google Fonts) and the missing state toggle (warn). Copy-level chrome ("AI Insight:" callouts, "Trusted by" lines) is unslop rule 44.

The lint is a smoke test. An option can pass it and still be generic, and the rubric and the user's eye handle that. When the user rejects something the lint missed in two separate runs, add a rule to unslop's `design_scan.py` (`RULES`), a case to its golden fixture, and a row to `design-tells.md`.

## State toggle (in every option)

Each option carries a small fixed toggle in its bottom corner, marked `data-design-dev`. The gates and the picker know about it, so it is not a design element. It switches the page between these states:

- **Demo:** the real sample content.
- **Empty:** no items. Show the empty state the contract specifies.
- **One:** a single item.
- **Many:** about 1,000 rows, or about 40 cards. Generate them in JS, don't hand-write them.
- **Long text:** names three times longer than usual, a 60-character unbroken token, and RTL in one field.

Inject each state at the data boundary: one `render(data)` function called with different arrays, not separate markup per state. The layout gate checks only Demo. Open Many and Long text in the picker yourself before showing the options, because overflow there is the most common thing found too late.
