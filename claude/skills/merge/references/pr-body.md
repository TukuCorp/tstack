# PR title and body

**Title:** follow the repo's recent merged PRs. Say why it matters, not what you edited: `fix(sync): stop dropping files with spaces in the name`. It becomes the squash commit.

**Body:** under about 40 lines. Drop a section that has nothing to say.

```markdown
<The problem, in the user's terms, then the fix. Two to four sentences. Include decisions the user made that
would look odd in the diff: the reviewer reads this as the intent.>

## What changed
<The smallest view that shows it: a diff sketch, call tree, file tree or Mermaid diagram. Not a file-by-file list.>

## Proof
- Before: <failing test, output or screenshot>
- After: <command and its result>

## Merge danger
- Undo: <two-way: revert the commit | one-way: what can't be taken back>
- Could break: <who or what is affected, or "nothing outside this module">

Created with <model> in <harness>.
```

Use the model name the harness reports, not a guess. Screenshots beat output for anything visual.
