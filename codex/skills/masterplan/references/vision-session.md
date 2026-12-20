# Vision session

The goal is a vision someone can use to accept or refuse a real change without asking the user. The user owns it: you draft and challenge, they decide. Silence is not approval.

## 1. Gather evidence

- Read 30-100 titles of the user's merged PRs (`gh pr list --state merged`) or, without PRs, commits on the default branch. Read 8-15 in full, spread over the whole period.
- Note what keeps getting built, what gets refused or reverted, which bugs get fixed at the root, and what the README, `lessons.md` and `STRATEGY.md` claim.
- Keep a private list: value -> the commits, PRs or files that show it. Every drafted line must trace to this list or to something the user said. Leave out generic virtues ("we value quality") unless the history shows them.
- No readable history: say so and rely on the user's answers. Never invent evidence.

## 2. Ask about direction

Ask up to 3 questions in your harness's question tool (one call, up to 4 questions, recommended option first and labelled so); in chat only when there is no such tool, each with a recommended answer and its evidence. Skip what is settled.

- Who is it for, and what does it do for them in a year?
- What is the one thing it owns, and what must it never become?
- What comes next, and what would make the user stop working on it?

## 3. Draft

Show the draft in chat. Map it to `vision_draft`:

- `identity`: why the project exists, who it serves, the one thing it owns.
- `principles`: 3-6 present-tense commitments or refusals, each testable.
- `non_goals`: named concretely ("not a CI system").
- `accept_when` and `resist_when`: full sentences starting "A change aligns when ..." and "A change should be resisted when ...".

Plain words, no marketing, no roadmap, no feature list.

## 4. Test it with hard cases

Put 4-5 concrete change proposals to the user in the same question tool, up to 4 per call. Use 8-12 when they ask to go deeper or the project has outside contributors. Aim at the weak spots of the draft:

- a tempting feature that is off-mission;
- two principles that collide (simple or capable, safe or fast, general or focused, cheap or good);
- a reasonable step that makes the next, worse one normal;
- new users, hosts or content types;
- a question about identity the draft leaves open.

For each case give the proposal in 2-4 sentences, the draft line it tests, the best argument for yes, and the best argument for no. Say which way you lean. If you can predict the answer, replace the case.

After each answer, change the draft and say what changed: "No to cloud sync -> non-goals now refuse hosted state." Put the user's reasoning into the vision text itself. Do not turn the text into a list of questions and answers.

## 5. Approve

Show the final text and ask for a yes. Before asking, check that each line has evidence or an answer behind it, and that a stranger could judge a change from the text alone. Then set `approved_date`.

## Later changes

Treat the approved vision as the baseline. Propose numbered line edits, each with evidence newer than the approval date, and let the user take or leave each one. Do not redraft the whole text unless asked.

## Optional: save it as a policy file

The page is enough for most projects. Offer a file once, when agents or contributors need to judge changes by it, and write it only after a yes.

- `VISION.md` exists: update that file. Otherwise use the `## Vision` section of `STRATEGY.md`, creating the file if needed.
- In `STRATEGY.md`, change only the Vision section, from `## Vision` to the next `#` or `##` heading. A new section goes right after the title. Two Vision headings: ask which one counts.
- If another section repeats the vision, propose the cut and apply it only after a yes. Never edit a section that carries another tool's approval marker.
- Refresh the date in the marker at each approval. Keep the file to a page or two, one sentence per line.

```markdown
# {project} Strategy

## Vision

<!-- vision: author-approved YYYY-MM-DD -->

{project} exists so that {reason}. It serves {user}. It owns one thing: {thing}.

### {Principle as a short statement}

{Testable lines: what is welcome, what is refused, and why.}

### Scope

It is not {named non-goal}.

A change aligns when {test}.
A change should be resisted when {test}.
```

In `VISION.md`, use the same text one heading level higher, without the Strategy title.
