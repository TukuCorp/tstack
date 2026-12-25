# Personal site

Source of [tukucorp.github.io](https://tukucorp.github.io): static HTML, CSS and vanilla JavaScript. The `TukuCorp/tukucorp.github.io` repo holds only the built files, because GitHub serves that address from a repo with that name.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset=".github/assets/architecture-light.svg">
  <img alt="Architecture diagram" src=".github/assets/architecture-light.svg">
</picture>

| Path | Contents |
|---|---|
| `index.html`, `assets/` | Page, styles and scripts, one file per job |
| `media/`, `fonts/` | Photos, clips and font subsets |
| `build.py` | Writes `dist/`: one inlined page, compressed photos and 640px phone copies |
| `tests/` | Browser checks; `check_weight.py` fails above 190 KB on a phone or 285 KB on a desktop |
| `publish.py` | Builds and runs every check; `--push` also publishes |
| `scripts/update_contributions.py` | Refreshes the contribution calendar; `--push` also publishes |

```powershell
python -X utf8 site/build.py            # needs Python with fonttools, brotli, Pillow, and Node.js
python -X utf8 site/publish.py          # build and check
python -X utf8 site/publish.py --push   # build, check and publish
```

A space loads when it is opened, and a picture or clip when it comes near the screen (`assets/lazy.js`).
