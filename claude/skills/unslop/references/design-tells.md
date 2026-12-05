# Design tells on pages and artifacts

Rule 46 in SKILL.md. The prose rules cover the words on a page; this file covers how it looks. `scripts/design_scan.py <file>` checks the static patterns below in HTML, CSS or JSX. The design skill's gates run the same scan on every mockup.

A hit is a prompt to look, not proof. One warning on a page made for a brand that asked for it is fine: waive it in the file with `<!-- unslop-disable <rule>: reason -->` so the next reader sees why. A cluster of different hits is the AI default showing through, and the fix is a decision taken from the brief, the house style or the content, not a different default.

## What the scan checks

| Rule | What fires it | Instead |
|---|---|---|
| purple-gradient (fail) | A gradient in indigo, violet or purple | One brand hue, flat fill |
| filler-content (fail) | Lorem ipsum, "Acme", "John Doe", placeholder image hosts | Real content from the brief |
| emoji-icons (fail) | An emoji opening a heading, button or list item | Inline SVG icons or plain text |
| big-radius-everywhere (fail) | Four or more radii of 16px or more, or three `rounded-2xl`/`3xl` | One radius scale, applied by role |
| conic-beam (fail) | A rotating `conic-gradient` border | A plain 1px border |
| curved-accent-stripe (fail) | One coloured left border on a box whose left corners are rounded, so the stripe bends around them. Fires on a single box | A full hairline border, a heading, or nothing. A stripe with square left corners (`border-radius: 0 4px 4px 0`) passes |
| glass-panels | `backdrop-filter: blur` | Solid surfaces; blur only for overlays |
| gradient-text | `background-clip: text` | Solid text colour |
| serif-accent-word | One italic serif word in a sans headline, or Instrument Serif | One heading family |
| ambient-orbs | `filter: blur` of 40px or more | A flat background |
| grid-bg | A 1px grid-line background | A plain background |
| logo-marquee | Keyframes sliding a row left | A static list of real, sourced customers |
| pulse-dot | `@keyframes pulse`, `ping` or `blink` | Live status only from a real source |
| count-up | Numbers that count up on scroll | The number as text, with its source |
| hype-badge | "AI-POWERED", "MOST POPULAR", "Now Live" and similar | Cut, or state the sourced fact |
| accent-left-border | A 3 to 6px coloured left border on three or more blocks | A heading, or a full hairline border |
| font-trio | Inter, a display serif and JetBrains Mono together | The fonts the brief names |
| fake-terminal | macOS window dots on a code block | A plain code block |
| shadow-everything | Five or more distinct shadows | Elevation only where layering is real |
| overused-font | Inter, Roboto, Poppins, Space Grotesk, Geist, Fraunces and other template defaults as the first family | A face chosen for the subject or the house style |
| cream-background | A beige or cream page colour, often beside a terracotta accent | The page colour from the brief or the house palette |
| oversized-display | An `h1` of 6rem or more | A headline that fits the content |
| tight-tracking | Letter-spacing of -0.06em or tighter | No tighter than -0.04em |
| flat-type-scale | `h2` and `h3` less than 1.2 times the body size | Headings at least 1.25 times the body size |
| eyebrow | A small tracked uppercase label right above a heading | Delete it; the heading names the section |
| numbered-section-labels | 01, 02, 03 markers beside section headings | Keep only for a real sequence |
| neon-glow | A coloured `0 0 Npx` shadow | Neutral elevation shadows |
| radial-halo | A coloured `radial-gradient` fading to transparent | A solid ground |
| border-plus-wide-shadow | A 1px border plus a shadow blurred 32px or more | An edge or a shadow, not both |
| hard-offset-shadow | A hard `6px 6px 0` shadow | A soft neutral shadow, unless the brief asks for neobrutalism |
| repeating-stripes | `repeating-linear-gradient` decoration | A plain surface |
| bounce-easing | A `cubic-bezier` that overshoots, or `animate-bounce` | Ease-out curves |
| transition-all | Two or more `transition: all` | Transition the properties that change |
| scale-from-zero | Entering from `scale(0)` | `scale(0.95)` with opacity |
| uniform-reveal | The same fade-up on four or more sections | One load moment; motion that answers an action |
| headline-accent-word | One word of an `h1` or `h2` in its own span, colour or weight | The whole headline in one style |
| arrow-chrome | A `→` at the end of two or more links or buttons | Plain verb labels |
| monotonous-spacing | One spacing value in over 60% of ten or more paddings, margins and gaps | Tight inside groups, more between them |

## What only a look catches

Check these in the screenshot, since a regex cannot see them:

- **The stock hero.** A big headline, a subline, two buttons, then three equal feature cards. Order the page by the content instead.
- **The hero-metric template.** A large number, a small label and three supporting stats, used whatever the subject. Open with the thing most specific to the subject.
- **Icon tiles.** A rounded square or circle holding an icon above every card heading. Put the icon beside the heading or drop it.
- **Nested cards and identical rows.** A card inside a card, or every item in the same box whatever its weight. Flatten and use spacing and rules.
- **Filler visuals.** Sparklines, progress rings or illustrations assembled from circles and rectangles that show no real data. Use real content or nothing.
- **A borrowed look.** Broadsheet hairlines, dark mode with one neon accent, or monospace on small labels when nothing in the subject calls for it.
- **Unthemed browser parts.** Default text selection, focus ring and scrollbar on an otherwise styled page, and numbers in tables without `tabular-nums`.

## Sources

The rules from overused-font down, and the look-only list, draw on:

- pbakaus/impeccable at fd00b34 (Apache-2.0): `crates/live/assets/antipatterns.json` and `reference/craft-floor.md`. Its thresholds informed ours; no code was copied.
- anthropics/claude-plugins-official at 0222014 (Apache-2.0): `plugins/frontend-design/skills/frontend-design/SKILL.md`.
- emilkowalski/skills at f2a50de (MIT): `skills/emil-design-eng/SKILL.md`, for easing and scale-from-zero.
- addyosmani/agent-skills at 57d90c8 (MIT): `skills/frontend-ui-engineering/SKILL.md`.

All read 2026-12-05. curved-accent-stripe comes from a post by dex (@dexhorthy) on X, sent in by a user on 2026-12-05. It asked whether there is "a more obvious way to tell your reader/viewer that you don't give a crap about them" about a dark card with exactly this stripe. In a pilot on 30 pages it showed up on 6 agent-made reports and on no page built by a person. The rows above them come from the design skill's earlier lint and from Slopstrap (slopstrap.mikelacher.com, read 2026-11-28).
