# Music (Flow Music)

Free in past runs. It needs the user signed in once at flowmusic.app.

## Prompt
Start with "Instrumental only, no vocals." Then length and tempo, the instruments by name, the mood, and the shape in numbered parts with what changes in each. End with what to leave out ("no rap, no trap beat, no synth lead"). The box holds about 1,000 characters, and the tool stops if text is cut.

- To blend two ideas, write **one** prompt with both as sections. Crossfading two tracks in different keys sounds wrong.
- Set `--bpm` so cuts and loops land on beats. At 80 BPM a bar of four is 3 seconds.
- `--length` is a hint between 60 and 180 seconds, and times inside the prompt are followed loosely. The result gives the true length, and `length_set` shows what the page accepted.
- Lyrics go in `--lyrics`; drop the "instrumental only" line when you use them.

## Pick and finish
1. Make two to four candidates with the same prompt. Some runs return two takes.
2. Compare loudness over time against the shape you need, and send the user the best two to hear.
3. `trim --start S --length L` cuts to the exact length at -14 LUFS, with short fades. Use `--lufs -18` for a bed under speech.
4. For a game loop, pick a length that is a whole number of bars, and let the engine crossfade the ends.

Sound effects: Flow Music is poor at single hits. Use CC0 files from Freesound and keep a licence list beside them.
