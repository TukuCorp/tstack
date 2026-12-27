---
name: banana
description: "Generate image, video and music assets for any project with Nano Banana 3, Google Flow (Veo) and Flow Music, through my own logged-in browser. Makes illustrations, keyframes, character sheets, transparent sprites and sprite sheets with a game-ready atlas, textures, backgrounds, short clips, music beds and loops. Use for \"/banana\", \"generate an image/sprite/background/clip/theme\", \"nano banana this\", \"make a Veo clip\", \"make music for this\", or when a video, game, page, deck or visualization needs generated art or sound. Not for charts or anything that shows exact numbers or long text (draw those in code), and not for editing or assembling a finished film."
version: 1.0.0
author: tukum (TukuCorp)
license: MIT
platforms: [windows, macos, linux]
metadata:
  hermes:
    tags: [images, video, music, sprites, game-assets, nano-banana, veo, flow]
    related_skills: [browse]
---

# Banana

One tool makes the assets: `scripts/banana.py` next to this file. Run it with `python -X utf8`. It drives Google Flow and Flow Music in the user's browser through the `browse` CLI, downloads the result, checks it and prints one JSON line. `--help` lists every flag.

| Need | Command | Cost |
|---|---|---|
| Illustration, keyframe, background, texture | `image --prompt @p.txt --out a.png --size 1920x1080` | free, daily quota |
| Same character or style again | add `--ref sheet.png style.png` (up to 12) | free |
| Fix or vary an image | `image --continue <chat URL from the last result>` | free |
| Transparent cutout or sprite sheet | ask for "transparent background (PNG with a real alpha channel)" | free |
| Sheet to game frames | `sprites sheet.png --grid 3x3 --count 8 --out-dir d --name walk` | local |
| Clip, 8 s 720p | `video --start a.png [--end b.png] --budget N` | 10 credits each |
| Music bed, theme, loop | `music --prompt @p.txt --bpm 80 --length 90` | free |
| Exact length and loudness | `trim in.wav out.wav --start 5 --length 60` | local |
| User reviews on their phone | `review a.png b.mp4 c.wav [--album "x review"]` | free |

## Steps

1. **Settle the look first.** Read the project's own style notes and existing assets. For more than three assets, make one style image and one sheet per recurring character, show them to the user, and pass them as `--ref` from then on.
2. **Write the prompt to a file** using the matching reference below. Keep prompt files beside the assets so they can be rerun.
3. **Pilot.** Make one to three assets, open them, then run the rest.
4. **Look at every result** before using it: open the image, the `.strip.png` that `video` writes, and the sprite sheet on a loud background colour. You cannot hear audio: report the measured numbers and ask the user to listen.
5. **Review with the user.** See below. Wait for the verdict at each gate: the style image and character sheets, the pilot, then the final set.
6. **Hand over** the files, the prompts, and the credits spent (`banana.py ledger`). Send the finished piece with `review` too, without waiting to be asked, and give the album name.

Read only what you need: `references/images.md` (prompts, edits, sprites, textures), `references/video.md` (clips that move well), `references/music.md` (scores and loops).

## Review on the phone

`review` puts the files you name into a private Google Photos album ("<project> review" unless you pass `--album`), where the user looks at them on their phone.

- Drop your own rejects first. Send the candidates worth choosing between, and for a fix say which number it replaces.
- Every file gets a number that stays unique in that album, and the first picture of each batch is a sheet showing the numbers and names. Audio arrives as a video with its waveform, since Photos takes no sound files.
- Tell the user the album name, what each number is, and the one question you need answered. They can reply "2 yes, 5 darker". `~/.banana/reviews.jsonl` maps numbers back to files, also in a later session.
- A fixed file gets a new number. The same file is never sent twice. Files over 50 MB need a smaller review copy.
- It uploads only to the account in `review_email` in `~/.banana/config.json`. If that is missing, ask which account. Never share the album and never send client material.

## Rules

- **Credits are the user's money.** Ask for a credit budget before the first clip of a project and pass it as `--budget`. The tool reads the live price, refuses anything over the budget and counts every clip in `~/.banana/ledger.jsonl`. Use `--dry-run` to see the price for nothing. Never raise the budget yourself, and never change `--project` to get a fresh one.
- Images and music must be free. The tool rejects any price it is shown.
- A `stopped` result (exit 2) is a decision to make, not an error to retry. If it names a sign-in, 2FA or captcha, the user has to clear it. If a clip is already paid, use `fetch`, never `video` again.
- One browser run at a time on this machine. The tool queues by itself, so do not start parallel runs to go faster.
- A run takes 1 to 5 minutes. Give the shell call a 20 minute limit.
- Flow puts a small sparkle mark near the bottom right of images (about 91% across, 84% down), and clips carry a visible mark. Keep faces, text and sprite cells clear of it. Do not remove it.
- Upload only files the user would put in their own Google account. No client material without asking.

## When the page changes

Steps live in `scripts/js/`, one file per action, with shared helpers in `lib.js`. If a step stops working, open the page with `browse`, take a snapshot, and fix the label in that one file. Then run `tests/test_banana.py` and one free live run (`image`, or `video --dry-run`).
