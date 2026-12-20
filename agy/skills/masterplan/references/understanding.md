# Understanding the code

## Ask the map

`python -X utf8 <skill_dir>/scripts/cli.py map <question> --repo <root>` reads the current code, needs no earlier run and writes nothing.

| Question | Command |
| --- | --- |
| What are the parts, and how do they connect? | `map overview` |
| What is in this, what does it use, what uses it? | `map show <file or module>` |
| What could break if I change this? | `map impact <file or module>` |
| How does this reach that? | `map path <from> <to>` |
| Where do we handle refunds? | `map find "refund"` |

It follows Python and JavaScript/TypeScript imports. It does not see web requests, dynamic imports, config or other languages. Use it to choose files, then read them. Cite the files, never the map.

## Names

Describe each part by what it does for the user: "Takes card payments at checkout", not "Stripe wrapper". When one part hides a trap or a rule that is easy to break, say so in its summary.

## Flows

Write 1-3 `flows` for what matters most in this project, titled as questions ("What happens when an order is refunded"). Trace each in the code and give 3-7 steps with a short `label` and the real `file`. Include requests, queues and outside services that the map cannot see. On an update, recheck only flows whose files changed.

When the user asks "how does X work", answer in chat with the same numbered steps and offer to add the flow to the page.

## Recent work

From the commits since the last run, write up to 5 `recent_work` items: `what` changed, `why` it serves what the user wanted, and the `files`. Replace the old list. If the reason is not in a commit or task, write "reason not recorded".

## Health check

Read the code for the mistakes that hurt most. Skip what does not apply to this project.

- Keys or passwords in code, in git history or sent to the browser.
- Database tables or storage anyone can read or write (for example Supabase row-level security off, open Firebase rules).
- Webhooks that do not verify the sender's signature.
- Endpoints that read or change private data with no sign-in or ownership check.
- User input reaching SQL, a shell, a file path or HTML unescaped.

Confirm each in the file before listing it. Record `title`, `severity` (high, medium, low), `file` with line, `problem` and `fix`, and set `health_checked` to today's date, also when nothing was found. Never copy a secret's value to the page, the state or the chat. Tell the user about a high item right away. This is a check, not a security audit.

When an item is fixed, set `status: "resolved"` with a `reason` and `date`.
