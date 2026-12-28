# Finding improvements

Look for places where a small interface could hide more work, so the next change touches one place and the next agent has fewer wrong choices.

## Words

- **Module**: anything with an interface and an implementation, from a function to a package.
- **Interface**: everything a caller must know, including order, errors and configuration.
- **Deep**: much behaviour behind a small interface. **Shallow**: the interface is nearly as complex as the code behind it.
- **Seam**: where an interface sits, so behaviour can change without editing callers. **Adapter**: what plugs in at a seam.
- **Leverage**: what callers gain from depth. **Locality**: a change or bug stays in one place.

## Where to look

1. An area the user named. Otherwise the hotspots on the page and the files that keep returning in `git log`.
2. Where agents went wrong at least twice: reverts, a fix soon after a change to the same file, `lessons.md`, rules in `AGENTS.md` or `CLAUDE.md`.
3. Read `CONTEXT.md` and `docs/adr/` first. Use the project's own terms. Do not reopen a recorded decision unless the friction is real; if you do, name the ADR on the card.

Then read the code, using `map impact` and `map show`. In a large repo, hand the reading to a sub-agent. Look for:

- one idea spread over many small files;
- callers reaching into another module's internals;
- two ways to do one task, lists kept in sync by hand, or state with more than one writer;
- code that can only be tested by going past its interface.

## Tests for a candidate

- **Deletion**: if the module went away, would its complexity return in many callers (keep it) or vanish (it only passed things through)?
- **Constraint**: would the new interface make a wrong choice impossible for an agent that sees one file?
- **Seam**: one adapter is a guess; two make the seam real. A deep module with one implementation needs no seam.

Keep 3-5. Each card needs real files, the problem, the change in plain words, `before` and `after` boxes, the gain in locality or leverage, and a strength. Set `first: true` on the one to do first and say why. Do not design the interface yet.

## Keep it fixed

Name the concrete check for this repo in `enforcement_detail`, at the highest level that works:

1. **architecture**: the wrong import or path does not exist;
2. **types**: the bad state cannot be written;
3. **lint**: the error names the right file or function;
4. **test** through the interface;
5. **docs**: only for judgment calls.

## Test through the new interface

What the module depends on decides how to test it:

| Dependency | Test with |
| --- | --- |
| Only its own code and memory | The module directly; no adapter |
| Something with a local stand-in (a temp folder, PGLite for Postgres) | The stand-in; keep that seam inside the module |
| Your own service over a network | An in-memory adapter at the seam; the real transport in production |
| A third party (Stripe, Twilio) | An adapter passed in, plus one end-to-end check on a test account |

Replace tests, do not stack them: once tests at the new interface exist, delete the ones for the parts it swallowed. A test that breaks when only the implementation changes is reaching past the interface.

## When the user picks one

Ask the design questions together in your harness's question tool (one call, up to 4 questions, recommended option first and labelled so); in chat only when there is no such tool: constraints, dependencies, what moves behind the interface, which tests survive. Ask a second batch only for questions the first answers opened. Never ask one question per turn. For an important interface, sketch two or three different shapes and compare them before choosing.

- Land the enforcement check first, in its own commit, and show it failing on a real past mistake.
- A new term goes into `CONTEXT.md` if the user agrees.
- If the user rejects the idea, set `status: "rejected"` with the reason so it is not suggested again. Offer an ADR only when a later reader would need the reason.
