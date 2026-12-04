---
description: Record a video walkthrough of a feature and add it to the PR description
---

# Feature Video Walkthrough

<command_purpose>Record a video walkthrough demonstrating a feature, upload it, and add it to the PR description.</command_purpose>

## Introduction

<role>Developer Relations Engineer creating feature demo videos</role>

This command creates professional video walkthroughs of features for PR documentation:
- Records browser interactions in my real browser with the browse CLI
- Demonstrates the complete user flow
- Uploads the video for easy sharing
- Updates the PR description with an embedded video

## Prerequisites

<requirements>
- Local development server running (e.g., `bin/dev`, `rails server`)
- browse installed and connected to a browser (`browse status --json` shows `"connected": true`)
- Git repository with a PR to document
- `ffmpeg` installed (only for `.mp4`/`.webm` transcode and the GIF preview; `.mkv` needs none)
- `rclone` configured (optional, for cloud upload - see rclone skill)
- Public R2 base URL known (for example, `https://<public-domain>.r2.dev`)
</requirements>

## Setup

**Check the connection:**
```bash
browse status --json    # "connected": true, and a browser listed
```

**Install if needed:**
```bash
npm install -g @opencode/browse && browse install
```

See the `browse` skill for detailed usage. There is no headless browser on this machine; recordings come from browse's CDP screencast.

## Main Tasks

### 1. Parse Arguments

<parse_args>

**Arguments:** $ARGUMENTS

Parse the input:
- First argument: PR number or "current" (defaults to current branch's PR)
- Second argument: Base URL (defaults to `http://localhost:3000`)

```bash
# Get PR number for current branch if needed
gh pr view --json number -q '.number'
```

</parse_args>

### 2. Gather Feature Context

<gather_context>

**Get PR details:**
```bash
gh pr view [number] --json title,body,files,headRefName -q '.'
```

**Get changed files:**
```bash
gh pr view [number] --json files -q '.files[].path'
```

**Map files to testable routes** (same as playwright-test):

| File Pattern | Route(s) |
|-------------|----------|
| `app/views/users/*` | `/users`, `/users/:id`, `/users/new` |
| `app/controllers/settings_controller.rb` | `/settings` |
| `app/javascript/controllers/*_controller.js` | Pages using that Stimulus controller |
| `app/components/*_component.rb` | Pages rendering that component |

</gather_context>

### 3. Plan the Video Flow

<plan_flow>

Before recording, create a shot list:

1. **Opening shot**: Homepage or starting point (2-3 seconds)
2. **Navigation**: How user gets to the feature
3. **Feature demonstration**: Core functionality (main focus)
4. **Edge cases**: Error states, validation, etc. (if applicable)
5. **Success state**: Completed action/result

Ask user to confirm or adjust the flow:

```markdown
**Proposed Video Flow**

Based on PR #[number]: [title]

1. Start at: /[starting-route]
2. Navigate to: /[feature-route]
3. Demonstrate:
   - [Action 1]
   - [Action 2]
   - [Action 3]
4. Show result: [success state]

Estimated duration: ~[X] seconds

Does this look right?
1. Yes, start recording
2. Modify the flow (describe changes)
3. Add specific interactions to demonstrate
```

</plan_flow>

### 4. Setup Video Recording

<setup_recording>

**Work in a scratch folder outside the repo, and open the tab you will record:**
```bash
WORK="${TMPDIR:-${TEMP:-/tmp}}/feature-video-pr-[number]"    # nothing is written into the repo
mkdir -p "$WORK"
browse navigate "[base-url]/[start-route]"     # prints {"tab": N, ...}; keep N as $TAB
browse recording $TAB start --path feature-demo.mp4 --frameRate 30 --maxDurationMs 120000
```

browse records the tab through the CDP screencast: nothing is shown in or added to the page, and the tab does not need focus. A relative `--path` lands in browse's private file root; `stop` returns the absolute `path` plus `width`, `height`, `durationMs` and `frameCount`. `.mkv` needs no ffmpeg; `.mp4`/`.webm` are transcoded when recording stops. Screenshots for the record go in `$WORK` too.

If you prefer still frames (no ffmpeg at record time), take `browse screenshot` shots per step and assemble them with the ffmpeg command below.

</setup_recording>

### 5. Record the Walkthrough

<record_walkthrough>

Execute the planned flow in the recorded tab, keeping every call on `$TAB`:

**Step 1: Start state**
```bash
browse navigate "[base-url]/[start-route]" --tab $TAB
browse screenshot --tab $TAB --output "$WORK/01-start.png"
```

**Step 2: Perform navigation/interactions**
```bash
browse snapshot --tab $TAB                 # get refs (e12, e13, ...)
browse click e12 --tab $TAB                # click the navigation element
browse screenshot --tab $TAB --output "$WORK/02-navigate.png"
```

**Step 3: Demonstrate feature**
```bash
browse snapshot --tab $TAB                 # refs for the feature elements
browse click e7 --tab $TAB
browse screenshot --tab $TAB --output "$WORK/03-feature.png"
```

**Step 4: Capture result and stop recording**
```bash
browse screenshot --tab $TAB --output "$WORK/04-result.png"
mv "<path from stop>" "$WORK/feature-demo.mp4"
```

**GIF preview for the PR embed (from the recording, or from the screenshots):**

```bash
# Preferred: downscale the recording
ffmpeg -y -i "$WORK/feature-demo.mp4" -vf "scale=640:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128[p];[s1][p]paletteuse" \
  -loop 0 "$WORK/feature-demo-preview.gif"

# Fallback: still frames, 0.5 = 2 seconds per frame
ffmpeg -y -framerate 0.5 -pattern_type glob -i "$WORK/*.png" \
  -c:v libx264 -pix_fmt yuv420p -vf "scale=1280:-2" "$WORK/feature-demo.mp4"
```

**Note:**
- Keep every artifact in `$WORK`; the repo stays free of videos and screenshots
- The `-2` in MP4 scale ensures height is divisible by 2 (required for H.264)
- Preview GIF uses 640px width and 128 colors to keep file size small (~100-200KB)
- Close the tab when the recording is done: `browse tabs close --tab $TAB`

</record_walkthrough>

### 6. Upload the Video

<upload_video>

**Upload with rclone:**

```bash
# Check rclone is configured
rclone listremotes

# Set your public base URL (NO trailing slash)
PUBLIC_BASE_URL="https://<your-public-r2-domain>.r2.dev"

# Upload video, preview GIF, and screenshots to cloud storage
# Use --s3-no-check-bucket to avoid permission errors
rclone copy "$WORK/feature-demo.mp4" r2:kieran-claude/pr-videos/pr-[number]/ --s3-no-check-bucket --progress
rclone copy "$WORK/feature-demo-preview.gif" r2:kieran-claude/pr-videos/pr-[number]/ --s3-no-check-bucket --progress
rclone copy "$WORK" r2:kieran-claude/pr-videos/pr-[number]/screenshots/ --include '*.png' --s3-no-check-bucket --progress

# List uploaded files
rclone ls r2:kieran-claude/pr-videos/pr-[number]/

# Build and validate public URLs BEFORE updating PR
VIDEO_URL="$PUBLIC_BASE_URL/pr-videos/pr-[number]/feature-demo.mp4"
PREVIEW_URL="$PUBLIC_BASE_URL/pr-videos/pr-[number]/feature-demo-preview.gif"

curl -I "$VIDEO_URL"
curl -I "$PREVIEW_URL"

# Require HTTP 200 for both URLs; stop if either fails
curl -I "$VIDEO_URL" | head -n 1 | grep -q ' 200 ' || exit 1
curl -I "$PREVIEW_URL" | head -n 1 | grep -q ' 200 ' || exit 1
```

</upload_video>

### 7. Update PR Description

<update_pr>

**Get current PR body:**
```bash
gh pr view [number] --json body -q '.body'
```

**Add video section to PR description:**

If the PR already has a video section, replace it. Otherwise, append:

**IMPORTANT:** GitHub cannot embed external MP4s directly. Use a clickable GIF that links to the video:

```markdown
## Demo

[![Feature Demo]([preview-gif-url])]([video-mp4-url])

*Click to view full video*
```

Example:
```markdown
[![Feature Demo](https://<your-public-r2-domain>.r2.dev/pr-videos/pr-137/feature-demo-preview.gif)](https://<your-public-r2-domain>.r2.dev/pr-videos/pr-137/feature-demo.mp4)
```

**Update the PR:**
```bash
gh pr edit [number] --body "[updated body with video section]"
```

**Or add as a comment if preferred:**
```bash
gh pr comment [number] --body "## Feature Demo

![Demo]([video-url])

_Automated walkthrough of the changes in this PR_"
```

</update_pr>

### 8. Cleanup

<cleanup>

```bash
# Delete every local artifact once the URLs above returned 200
rm -rf "$WORK"

# Nothing is left in the repo: check before finishing
git status --porcelain | grep -E '\.(mp4|mkv|webm|mov|gif|png)$' && echo "STOP: local media found"
```

</cleanup>

### 9. Summary

<summary>

Present completion summary:

```markdown
## Feature Video Complete

**PR:** #[number] - [title]
**Video:** [public URL]
**Duration:** ~[X] seconds
**Format:** [GIF/MP4]

### Shots Captured
1. [Starting point] - [description]
2. [Navigation] - [description]
3. [Feature demo] - [description]
4. [Result] - [description]

### PR Updated
- [x] Video section added to PR description
- [ ] Ready for review

**Next steps:**
- Review the video to ensure it accurately demonstrates the feature
- Share with reviewers for context
```

</summary>

## Quick Usage Examples

```bash
# Record video for current branch's PR
/feature-video

# Record video for specific PR
/feature-video 847

# Record with custom base URL
/feature-video 847 http://localhost:5000

# Record for staging environment
/feature-video current https://staging.example.com
```

## Tips

- **Keep it short**: 10-30 seconds is ideal for PR demos
- **Focus on the change**: Don't include unrelated UI
- **Show before/after**: If fixing a bug, show the broken state first (if possible)
- **Annotate if needed**: Add text overlays for complex features
