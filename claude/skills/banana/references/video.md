# Clips (Veo 3.1 Lite in Flow)

8 seconds, 1280x720, 10 credits. Get the frames right first: they are free, and no prompt repairs a bad frame.

## Frames
- `--start` alone: the clip leaves the frame and goes where the prompt says. Use it when the ending is a different composition.
- `--start` and `--end`: make the end frame as an edit of the start (`image --continue`), showing the **result** of the action. If the two are nearly the same, Veo plays the action and then drifts back to the opening pose.
- Both frames at 1920x1080, same camera, same light.

## Prompt
```
LOCK: <the style sentence used for the frames>. Keep the camera and the character's design.
MOTION: 0-2 s <wind-up>. 2-4 s <one main hit, with its direction on screen>. 4-8 s <what falls, settles, reacts>.
```
- Give every body in the frame something to do, or it stands like a statue. Cloth, hair, smoke and water keep moving between actions.
- Use physical words (weight shifts forward, debris arcs and falls). "Epic", "dynamic" and "smooth" do nothing.
- Leave out details a wide shot cannot show, or Veo pushes in to show them.
- Ask for "no warping or heat-haze" on painted styles.

## Judge
Open the `.strip.png` (three frames a second). Note the usable seconds: most clips have 4 to 6 good ones, and the last second is the one that slips back. Cut to those rather than paying again. Two paid takes per shot at most, then simplify the action.

Accounts are tried in order, free daily credits first. If the filter deletes a clip, Flow normally refunds it, but the ledger still counts it: check `balance` and tell the user.
