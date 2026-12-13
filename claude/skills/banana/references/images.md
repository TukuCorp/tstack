# Images (Nano Banana 3)

## Prompt order
1. "Generate ONE image with Nano Banana 3 (free)."
2. What each reference is for, by position: "Image 1 is the style only. Image 2 is the character's face, hair and clothes." Attached files carry no name, so position is all the model has.
3. Camera and framing, then light (one source, named direction), then background, middle and foreground, then the action.
4. Style, with hex colours for anything that must match. End with "No text, no letters" unless you want text.

Say what should be there. Long lists of "no X" work poorly.

## What goes wrong
- **Characters come out larger than asked.** "40 percent of frame height" gave about 60. Ask for the size, then shrink with an edit.
- **One long prompt with no style image drifts to a generic fantasy-game look.** A style image fixes it better than more adjectives.
- **Pasting a cut-out character onto a painted background looks flat.** For a scene, generate the character inside it, in the same light. Keep separate layers for games, parallax, effects and labels.
- **Text in images** is fine for a word or two. Set anything longer in code.

## Edits
Use `--continue` with the chat URL from the last result. One change per turn, then say what stays: "change only the cloak to royal blue; keep the poses, line work and transparent background". Chats close after a while; the tool says so, and then you pass the image as `--ref` with the same wording. Regenerating loses the parts you liked. After two failed edits, change the prompt and start fresh.

When the daily Nano Banana 3 quota runs out the tool stops. `--fallback` uses Nano Banana 2.1, still free, but its edits can redraw the scene or duplicate the subject, so keep it for new images.

## Sprites and cutouts
- Ask for a strict grid: "3x3 grid, equal cells, frames 1 to 8 left to right then top to bottom, last cell empty, same size and proportions, feet on the same line, wide empty margins, transparent background (PNG with a real alpha channel), no checkerboard, no grid lines". The empty last cell takes Flow's sparkle mark.
- `check` should report `transparent` above 0.5 and `corners_clear: true`.
- `sprites --grid 3x3 --count 8` cuts equal frames on one foot line and writes a PNG plus a JSON atlas that Phaser and Pixi load. `cut_edges` lists frames that touch a cell border: regenerate with wider margins.
- If the background came out solid, `cutout in.png out.png` removes it. Ask for flat #00FF00, or #FF00FF when the subject is green.
- Pixel art: generate large, then reduce with nearest-neighbour to the real grid. The model does not respect a pixel grid itself.

## Textures and backgrounds
- Tiles: "seamless tileable texture, flat even light, no focal point". Check by placing it 2x2, and fix a visible seam with an edit.
- Parallax: make the full scene, then edit it into layers: "keep only the foreground trees, everything else transparent".
- Page or slide art: leave the area where the text goes empty and say where it is.
