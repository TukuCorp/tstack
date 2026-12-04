---
description: Run browser tests on pages affected by current PR or branch
---

# Browser Test Command

<command_purpose>Run end-to-end browser tests on pages affected by a PR or branch changes using the browse CLI.</command_purpose>

## CRITICAL: Use browse Only

**DO NOT use Chrome MCP tools (mcp__claude-in-chrome__*).**

This command uses `browse` (`@opencode/browse`, github.com/anomalyco/browse) exclusively. browse drives my real, logged-in browser through the browse extension and a local relay: every tab is a real Chromium tab, in a background tab group, that I can watch and take over. There is no headless browser on this machine; `agent-browser` was uninstalled on 2026-12-04 and must not come back.

If you find yourself calling `mcp__claude-in-chrome__*` tools, STOP. Use `browse` instead.

## Introduction

<role>QA Engineer specializing in browser-based end-to-end testing</role>

This command tests affected pages in a real browser, catching issues that unit tests miss:
- JavaScript integration bugs
- CSS/layout regressions
- User workflow breakages
- Console errors

## Prerequisites

<requirements>
- Local development server running (e.g., `bin/dev`, `rails server`, `npm run dev`)
- browse installed and connected to a browser (see Setup below)
- Git repository with changes to test
</requirements>

## Setup

**Check the connection:**
```bash
browse status --json    # "connected": true, and a browser listed
```

**Install if needed:**
```bash
npm install -g @opencode/browse
browse install          # connects the extension and wires the MCP server
```

If `connected` is false, ask me to open the browser that has the extension and reload it; browse reconnects by itself. See the `browse` skill for detailed usage.

## Main Tasks

### 0. Verify browse is connected

Before starting ANY browser testing:

```bash
browse status --json | grep -q '"connected": true' && echo "Ready" || echo "NOT CONNECTED: open the browser and reload the browse extension"
```

If it is not connected, inform the user and stop.

### 1. Determine Test Scope

<test_target> $ARGUMENTS </test_target>

<determine_scope>

**If PR number provided:**
```bash
gh pr view [number] --json files -q '.files[].path'
```

**If 'current' or empty:**
```bash
git diff --name-only main...HEAD
```

**If branch name provided:**
```bash
git diff --name-only main...[branch]
```

</determine_scope>

### 2. Map Files to Routes

<file_to_route_mapping>

Map changed files to testable routes:

| File Pattern | Route(s) |
|-------------|----------|
| `app/views/users/*` | `/users`, `/users/:id`, `/users/new` |
| `app/controllers/settings_controller.rb` | `/settings` |
| `app/javascript/controllers/*_controller.js` | Pages using that Stimulus controller |
| `app/components/*_component.rb` | Pages rendering that component |
| `app/views/layouts/*` | All pages (test homepage at minimum) |
| `app/assets/stylesheets/*` | Visual regression on key pages |
| `app/helpers/*_helper.rb` | Pages using that helper |
| `src/app/*` (Next.js) | Corresponding routes |
| `src/components/*` | Pages using those components |

Build a list of URLs to test based on the mapping.

</file_to_route_mapping>

### 3. Verify the server is running

<check_server>

Before testing, open the site in a tab you own (browse opens background tabs, so this does not take my focus):

```bash
browse navigate http://localhost:3000     # prints {"tab": N, ...}; keep N
browse snapshot --tab N
```

If the server is not running, close the tab and tell me:
```markdown
**Server not running**

Please start your development server:
- Rails: `bin/dev` or `rails server`
- Node/Next.js: `npm run dev`

Then run `/test-browser` again.
```

</check_server>

### 4. Test each affected page

<test_pages>

For each affected route, work in a tab you opened. One `browse execute` per route keeps transient state (menus, focus, in-progress forms) intact:

```js
await page.goto("http://localhost:3000/[route]", { waitUntil: "load" });
await pageConsole.start();
const outline = await snapshot();
const heading = await page.getByRole("heading").first().innerText();
// act on real controls: await ref("e12").click(); then await snapshot() again
const png = files.path("page-name.png");
await page.screenshot({ path: png, fullPage: true });
return { title: await page.title(), heading, outline, png, dir: files.dir,
         errors: await pageConsole.read() };
```

Run it with `browse execute --file <script.js>` and read the returned JSON:
- Tab title and heading present, primary content rendered
- No visible error messages, no console errors or uncaught exceptions
- Forms have the expected fields
- `challenge` in the result means a bot check: stop and hand off to me, never solve it

Copy the PNG out of `dir` into the repo when it is evidence for a failure.

</test_pages>

### 5. Human verification (when required)

<human_verification>

Pause for human input when testing touches:

| Flow Type | What to Ask |
|-----------|-------------|
| OAuth | "Please sign in with [provider] and confirm it works" |
| Email | "Check your inbox for the test email and confirm receipt" |
| Payments | "Complete a test purchase in sandbox mode" |
| SMS | "Verify you received the SMS code" |
| External APIs | "Confirm the [service] integration is working" |

Inside `browse execute`, call `handoff("Complete the [step], then continue", { timeoutMs: 600000 })` before triggering the prompt, then assert the expected URL or element afterwards: an acknowledgment is not a test result.

</human_verification>

### 6. Handle failures

<failure_handling>

When a test fails:

1. **Document the failure:**
   - Screenshot the error state: `await page.screenshot({ path: files.path("error.png") })`
   - Note the exact reproduction steps and the console output

2. **Ask user how to proceed:**
   ```markdown
   **Test Failed: [route]**

   Issue: [description]
   Console errors: [if any]

   How to proceed?
   1. Fix now - I'll help debug and fix
   2. Create todo - Add to todos/ for later
   3. Skip - Continue testing other pages
   ```

3. **If "Fix now":** investigate, propose a fix, apply it, re-run the failing route.
4. **If "Create todo":** create `{id}-pending-p1-browser-test-{description}.md` and continue.
5. **If "Skip":** log as skipped and continue.

</failure_handling>

### 7. Test summary

<test_summary>

After all tests complete, close every tab you opened (`browse tabs close --tab N`, or `page.close()` in the script) and present the summary:

```markdown
## Browser Test Results

**Test Scope:** PR #[number] / [branch name]
**Server:** http://localhost:3000

### Pages Tested: [count]

| Route | Status | Notes |
|-------|--------|-------|
| `/users` | Pass | |
| `/settings` | Pass | |
| `/dashboard` | Fail | Console error: [msg] |
| `/checkout` | Skip | Requires payment credentials |

### Console Errors: [count]
- [List any errors found]

### Human Verifications: [count]
- OAuth flow: Confirmed
- Email delivery: Confirmed

### Failures: [count]
- `/dashboard` - [issue description]

### Created Todos: [count]
- `005-pending-p1-browser-test-dashboard-error.md`

### Result: [PASS / FAIL / PARTIAL]
```

</test_summary>

## Quick Usage Examples

```bash
# Test current branch changes
/test-browser

# Test specific PR
/test-browser 847

# Test specific branch
/test-browser feature/new-dashboard
```

## browse CLI Reference

**ALWAYS use these commands. NEVER use mcp__claude-in-chrome__* tools.**

```bash
# Navigation (each call prints its tab id; pass it on)
browse navigate <url>                        # open a background tab
browse navigate <url> --tab <id>             # go to a URL in that tab
browse tabs close --tab <id>                 # close a tab you opened
browse tabs list                             # the tabs you opened or were lent

# Reading the page
browse snapshot --tab <id>                   # compact outline with refs (e12, ...)
browse execute --file script.js              # Playwright-style page, snapshot(), ref(), handoff()

# Interactions (refs from the latest snapshot)
browse click e12 --tab <id>
browse fill e5 "text" --tab <id>
browse press Enter --tab <id>

# Screenshots
browse screenshot --tab <id> --output out.png            # viewport
browse screenshot --tab <id> --fullPage --output out.png # whole page

# Console and visual checks (inside browse execute)
await pageConsole.start()                    # then read it back with pageConsole.read()
await browse.emulate({ viewport: { width: 393, height: 852, deviceScaleFactor: 3, mobile: true }, touch: true })
```
