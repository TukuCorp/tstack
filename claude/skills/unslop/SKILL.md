---
name: unslop
description: Use whenever the user says "unslop" (or typos like "unslip"), "unslop text", "de-slop", "in my own voice", "reads like AI slop", or "have agy/neon rewrite" the text. Also use unasked, before first delivery, on any email, report, workbook text, deck or page copy you wrote for other people. Cuts AI tells from prose meant for human readers (docs, reports, emails, slides, chat replies) and AI-default design from HTML pages and artifacts. Skip code, identifiers, quoted or reviewer text, and a skill's or domain's defined vocabulary.
---

# Unslop

Edit text to remove AI patterns and add human voice. This applies to prose meant for human readers. Leave code, identifiers, commands, quoted text and reviewer comments as they are.

These patterns are tells, not proof. One hit means little. A cluster of different kinds means a lot. Fixing a tell means putting back the missing specific, not swapping a synonym: the model's habit is to replace a precise fact with a generic one, and a new word over the same empty sentence still reads as slop. Surface marks (em dashes, curly quotes, boldface, emoji, Title Case, Markdown) are the weakest signals alone, since people produce them too, so rules 13 to 19 are house style first and tells second. Clean grammar, formal register and ordinary transition words are not tells.

## Rewrite with agy (Gemini Neon)

Gemini 4 Neon writes better prose than you do, so hand it the rewrite, at medium effort (`gemini-4-neon-medium`) by default, whenever you run in an hc terminal (`HC_TERMINAL_ID` set, as inside the Herdr app) and the text is a deliverable: an email, doc, report, memo, artifact or slide copy, or anything over about 80 words. Do it before the text goes to Drive, an artifact or a draft email, not after the user complains. Short chat replies stay with you.

1. You do steps 1 to 3 of the Process below and write what you found into a short brief: audience, house voice, glossary terms to keep, structure problems to fix. For Vietnamese, or text the user already called slop, brief a rewrite from the facts, not a polish (see the reference): "keep lines that are fine" lets translated-sounding sentences survive.
2. Save the draft to a file and send it to an agy agent in a pane of your own Herdr tab (an hc child), reusing a live one on Neon Medium (for example `coop-agy`) or starting `unslop-agy`. Commands and the prompt are in `references/agy-rewrite.md`.
3. agy runs its own unslop skill and writes the cleaned copy to a new file. You then run `python -X utf8 scripts/fact_guard.py <draft> <clean>` from this skill's folder: every number, date, URL, code span and footnote marker must survive, and nothing new may appear. Put back any missing fact and cut any added one, unless the source supports it.
4. Finish with step 8 (mechanical check) yourself, and keep the Output rules.

If `HC_TERMINAL_ID` is empty, agy will not start, or `quota-axi --provider agy` shows its Gemini window nearly spent, do the whole Process yourself and say so in one line.

## Process

1. Find the house voice. If the text belongs to an organization or a series, such as a training deck, a client report or a docs site, read that organization's existing documents of the same kind first. Note how they title things, how long headings run and what register the body uses. Where the house style contradicts a rule below, the house style wins.
2. Respect defined vocabulary. A domain glossary (such as a project's `CONTEXT.md`) or a skill's glossary overrides the rules below. If codebase-design defines "leverage" and "surface" as terms, keep them, even though rules 26 and 31 would cut them.
3. Check structure before words. Read `references/overcompletion.md`. Where notes, transcripts or research exist, compare the draft against them for added details, inflated certainty and false closure. On every draft, cut argument self-commentary, ration voice moves and check the ending.
4. Scan for the patterns below.
5. Rewrite. Preserve meaning, match intended tone.
6. Add soul (see next section), within the register the house voice allows.
7. Self-audit: "What makes this obviously AI generated?" Fix remaining tells.
8. Mechanical check last. Grep the draft for em dashes, curly quotes, bracketed placeholders, self-commentary, page chrome (rule 44) and the flagged words from rules 7, 23, 26, 31, 36 to 38, 41 and 42, then fix each hit unless a glossary or quoted text covers it:

```bash
grep -nE '—|[“”‘’]' draft.md
grep -niwE 'additionally|crucial|delve|enduring|enhance|fostering|garner|interplay|intricate|landscape|pivotal|showcase|tapestry|testament|underscore|vibrant|substrate|wedge|vector|locus|vantage|nexus|primitive|harness|surface|bedrock|scaffolding|modality|paradigm|gold-plating|ratchet|evacuate|endgame|north star|flywheel|gate|gates|gated|gating|utilize|leverage|facilitate|numerous|in the event that|bolstered|boasts|meticulous|meticulously|robust|multifaceted|deep dive|worth noting|important to note|associated with|plays a role|finds you well|fast-paced|ever-evolving|in the realm of|at its core|when it comes to|the truth is|at the end of the day|moving forward|problem space|solution space|pain points|actionable insights|move the needle|low-hanging fruit|both sides|pros and cons|firstly|treasure trove|double-edged sword|tip of the iceberg|at a crossroads' draft.md
grep -niE '\b(the|this) (read|picture|takeaway|open question)\b|put it best|then there.s the|stay provisional|without \w+ (is|are) just' draft.md
grep -nE '\[(Your|Insert|Describe|Name)[^]]*\]' draft.md
grep -niE 'all systems operational|ai[- ]powered|10x faster|most popular|now live|ai insight|pro tip|ask ai anything|generate with ai|trusted by|99\.9+% uptime|[0-9.]+[KM]\+ users' draft.md
```

Then run the lexicon scan from this skill's folder: `python -X utf8 scripts/lexicon_scan.py draft.md`. It matches the draft against `references/ai-tells-lexicon.csv` (about 290 phrases and templates with a suggested fix each) and skips code. Fix every `FIX` hit unless a glossary, the house style or quoted text covers it, and judge each `JUDGE` hit in context. The lexicon cannot see rhythm, so rule 43 still needs a read.

For an HTML page, artifact or component (`.html`, `.css`, `.jsx`, `.tsx`), also run `python -X utf8 scripts/design_scan.py <file>` and work through rule 46.

For text that isn't in a file, write it to a temp file first or run the same check by eye, word by word.

## Output

When asked to clean a text, give the cleaned copy first, then a short list of changes in document order, each with the quoted original, the revision and a reason of a few words. Skip categories and severity labels. When asked only for a diagnosis, don't rewrite: list each quoted problem with a suggested fix. When unslop runs as part of another task, such as drafting a reply, apply it silently and show only the finished text.

When revising a deliverable against reviewer feedback, also follow `references/review-feedback.md`.

## Adding soul

Removing patterns is half the job. Sterile, voiceless writing is just as obvious.

- **Have opinions.** React to facts instead of neutrally listing pros and cons.
- **Vary rhythm.** Short sentences. Then longer ones that take their time. Mix it up.
- **Acknowledge complexity.** "Impressive but also kind of unsettling" beats "impressive."
- **Use "I" when it fits.** First person isn't unprofessional.
- **Let structure follow the material.** Sections of equal length and identical shape look machine-made. Never add disorder or errors as camouflage.
- **Be specific, from the source.** Not "this is concerning" but the actual detail that concerns you. Every specific must come from the source or the writer. An invented vivid detail is a worse tell than a vague one.
- **Ration voice moves.** One joke, aside, coinage or fragment per paragraph is usually plenty. A punchline closing every paragraph is performed voice.
- **Write the way people do.** Plain "is" and "has", "wrote" and "used" over "authored" and "utilized", "one of the best" or "was the first" when true, and an occasional "perhaps" or "very".

Calibrate this to the audience. Opinions, first person and deliberate mess suit essays, posts and internal notes. Institutional deliverables such as training slides, client reports and proposals get their personality from specifics and accurate framing, not from a quippy narrator. Reviewers of those read punchy one-liners and fragments as machine-made.

## Patterns to detect and fix

### Content

1. **Puffery.** "pivotal moment", "testament to", "evolving landscape", "setting the stage for", "indelible mark", "deeply rooted", "key turning point", "focal point", "reflects broader", "symbolizing its enduring", "plays a vital role", "a significant shift". Cut puffery, state what happened.
2. **Name-dropping.** Listing media outlets without context. Pick one, say what was said. Also cut "active social media presence", "featured in X and other outlets", "profiled in trade publications" and "independent coverage". Models credit their own thin analysis to the source, so check what the source actually says.
3. **Superficial -ing phrases.** "highlighting...", "ensuring...", "reflecting...", "showcasing...", "fostering...", "contributing to...", "encompassing...", "further enhancing its significance". A tacked-on participle clause that says what the fact means is the tell. Delete or expand with real sources.
4. **Promotional language.** "nestled", "vibrant", "breathtaking", "groundbreaking", "renowned", "stunning", "must-visit", "boasts a", "rich", "profound", "exemplifies", "commitment to", "diverse array", "in the heart of", "seamlessly". Newer models are subtler than "the best", and quiet positivity counts. Use neutral descriptions.
5. **Vague attributions.** "Experts believe", "Industry reports suggest", "Some critics argue", "Observers have cited", "several sources", "described in scholarship". Also plurals for a single source ("scholars" when one is cited). Name the source or delete.
6. **Formulaic challenges.** "Despite challenges... continues to thrive." Replace with specific facts. The tell is the rigid formula, not a mention of challenges. Also cut "Future Prospects" and "Future Outlook" closers.

### Language

7. **AI vocabulary.** Additionally, crucial, delve, enduring, enhance, fostering, garner, interplay, intricate, landscape (abstract), pivotal, showcase, tapestry (abstract), testament, underscore, vibrant, align with, boasts, bolstered, deep dive, emphasizing, highlight (as a verb), key (as an adjective), meticulous, multifaceted, robust, valuable, and "Additionally" opening a sentence. Replace with plain words. The list drifts by model generation (delve faded in 2025, newer models lean on multifaceted, foster, prioritize, quietly), so judge by clusters: one or two may be coincidence, many together are among the strongest tells. A synonym of a flagged word is not itself a tell, and a word in its literal sense is fine ("underscore" as a punctuation mark).
8. **Fancy ways to say "is".** "serves as", "stands as", "boasts", "features", "marks", "functions as", "represents", "holds the distinction of being", and the definition opener "X refers to...". Just say "is" or "has".
9. **"Not just X, but Y."** Also "not only... but also", "It's not X, it's Y", "Y rather than X" and "no X, no Y, just Z". State the point directly instead.
10. **Rule of three.** Forcing ideas into groups of three. Use the natural number. It makes a thin analysis look comprehensive, and it is a stronger tell where a person would not have bothered. "Firstly... Secondly... Thirdly" and "Here are 5 things to know" are the same habit.
11. **Synonym cycling.** Protagonist, main character, central figure, hero all in one paragraph. Pick one, repeat it. A weaker tell today, so judge it with other signs.
12. **False ranges.** "from X to Y" where X and Y aren't on a meaningful scale ("from the bustling streets of Dhaka to the serene beaches of Cox's Bazar"). List topics directly.

### Style

13. **Em dash overuse.** Avoid em dashes entirely. Use periods or commas only (no parentheses, no en dashes, no hyphen-as-dash substitutes). Em dashes are an AI tell, and reaching for parentheses instead just trades one tell for another. If a thought needs separation, end the sentence or use a comma.
14. **Colon overuse.** Colons are fine before a list or example. Not as mid-sentence connectors. "If you're coming from traditional automation: instead of registering event handlers, you describe conditions" adds nothing with the colon. Rewrite to let the point stand on its own without comparison framing. "Describing when the scheduler should fire works best as plain English." Same meaning, no crutch punctuation. A colon in a title that follows a house "Label: Subject" pattern, like "DPPA: The Pathway to Green Procurement", is not a tell.
15. **Boldface overuse.** Don't bold every proper noun or acronym.
16. **Inline-header lists.** The tell is a bold label and colon that restates the line: "**Performance:** Performance improved...". Convert those to prose. A bold lead-in that ends in a period, names the item, and is followed by genuinely new detail ("**Schema in TypeScript.** Tables live in one file.") is fine, not a tell.
17. **Inconsistent heading case.** Pick one case and apply it to every title and header in the file and in the files that ship with it. Slides and client or partner documents use Title Case: slide titles, card and column headers, section headings. Capitalize every word except short articles, conjunctions and prepositions ("Level of Detail", "When to Send"), and always capitalize "It", "Is" and the first and last word ("Why It Helps"). Full sentences, body text and bullets stay in sentence case. Elsewhere, such as READMEs, notes and web pages, use sentence case unless the house documents use Title Case. Before finishing, list every title and header and check them together. A reviewer said a deck that mixed "What to Show" with "Level of detail" looked AI-made (2026-12-22).
18. **Decorative emojis.** Remove from headings and bullets.
19. **Curly quotes.** Replace with straight quotes. They prove little alone, since word processors and phones add them, but keep one style.

### Communication artifacts

20. **Chatbot phrases.** "I hope this helps!", "Let me know if...", "Of course!", "Certainly!", "Found the smoking gun!", "Would you like...", "Here is a...", "Is there anything else". Remove.
21. **Cutoff and source-availability disclaimers.** "While specific details are limited...", "based on available information", "aren't widely documented", "maintains a low profile". Find sources, say plainly what you could not find, or remove.
22. **Sycophantic tone.** "Great question! You're absolutely right!" Respond directly.

### Filler

23. **Filler phrases.** "In order to" becomes "To". "Due to the fact that" becomes "Because". "It is important to note that" gets deleted. "Worth noting", "it's crucial to remember" and "may vary" go the same way: give the fact itself. Say a thing once: "completely finished", "past history", "free gift", "end result", "close proximity", "at this point in time" (now).
24. **Excessive hedging.** "could potentially possibly be argued that it might" becomes "may". Cut stacked and disclaimer-style hedges, not every qualifier: a plain "perhaps", "very" or "tends to" is how people write. Also cut false balance that dodges a judgment the evidence supports: "Both sides present valid points", "There are pros and cons", "Reasonable people may disagree". Make the strongest claim the evidence allows.
25. **Generic conclusions.** "The future looks bright." State specific plans or facts. Also "In summary", "In conclusion", "Overall", and a closing line that restates each section's point. Also an ending that settles what the body left open or turns one case into a universal lesson. End one step before the model wants to, on a decision, cost, consequence or specific open question.

### Jargon

26. **Abstract metaphor nouns.** Substrate, wedge, vector, locus, vantage, nexus, primitive (as noun), harness (as metaphor), surface (as in "API surface"), bedrock, scaffolding (as metaphor), modality, paradigm, gold-plating, ratchet (as metaphor), evacuate (for moving code), endgame, north star, flywheel, gate (as metaphor: gated, gating, quality gate, hard gate). These read as technical but usually have a plainer concrete word. "Substrate" becomes "base". "Wedge in" becomes "add". "Vector" becomes "way" or "method". "Gold-plating" becomes "more than the job needs". "Ratchet" becomes the mechanism's real name or "a limit that only tightens". "Evacuate" becomes "move out". "Endgame" becomes "the last phase". "Gate" becomes what the step does: "check", "approval", "condition", "must pass before". A skill's internal label (reflect's "edit gate", plan's "hard gate") does not exempt it under rule 2: in text a person reads, name the step plainly. Pick the concrete word.

### Plain speech

27. **Say what it does, not how it feels.** "the database stays close at hand", "SQL you can read", "types that follow your schema" name a feeling. The fix names the mechanism or a number: "`.toSQL()` returns the exact string sent to the database", "a column rename fails the build". Ask what the sentence tells the reader to do or know, then write that. If you can't restate it as a concrete instruction, fact, or number, cut it. One more check: if the sentence could appear unchanged in another project's docs, it says nothing about this one. Cut it. The model's default is to swap a precise fact for a generic one, so "inventor of the first train-coupling device" becomes "a revolutionary titan of industry". Put the specific back.
28. **Shorten or split dense sentences.** If the reader has to backtrack to parse a sentence, break it in two or drop clauses. One idea per sentence. Vary the length: a run of sentences of about the same size reads as machine-made too.
29. **Active voice.** Prefer it. Catch "is/are/was/were + past participle" and name the actor: "queries are validated" becomes "the compiler validates queries", "the file is parsed by the loader" becomes "the loader parses the file". Passive is fine only when the actor is unknown or genuinely doesn't matter.
30. **Cut adverbs, or use a stronger verb.** "runs quickly" becomes "is fast" or the number. "significantly improves" becomes the measured delta. An adverb propping up a weak verb means the verb is wrong. Keep a plain intensifier where a person would say it.
31. **Prefer the plain word.** "utilize" becomes "use", "leverage" becomes "use", "facilitate" becomes "help", "numerous" becomes "many", "in the event that" becomes "if". The fancier synonym is rarely clearer.

### Titles, slides and figures

32. **Conversational titles.** Headings written as a spoken aside, a setup or a line addressed to the reader: "So who do you actually call", "And soon it will cost you not to", "Where the cooling money is". A managing partner reviewing a training deck called the first one a weird tone that did not match the house style. A chatty time word does the same: a reviewer said "Electricity use today" looked and sounded like AI and retitled it "Current Electricity Use". A title names the topic, usually in 2 to 7 words, and follows the convention of the surrounding documents: "Efficiency Resources and Next Steps", "Refrigeration and Cooling are Key Cost Drivers". Never open a title with "So" or "And".
33. **Slogans in body copy.** Lines built to be quoted rather than to inform: "The cheapest kWh is the one you don't use", "That valve is where your money goes", "Catch the heat you already paid for before it leaves the site". A reviewer marked the last one awkward and replaced it with "Recover usable heat before it leaves through stacks, drains or ventilation." Watch for the shapes "X without Y is just Z", "X is the new Y", "What gets X gets Y" and "The best X is the one that doesn't...". The portability test: if the line could move into an unrelated keynote with only the nouns changed, its shape is doing the work. State the mechanism. In anything spoken, move the good line into the speaker notes instead of deleting it.
34. **Telegraphic fragments.** Body copy chopped into verbless pieces for punch: "Switch off what nothing is using.", "Heat. Boilers, dyeing, drying, finishing.", "Tower alone, chiller off." The first drew an "awkward" and became "Turn off idle equipment and unnecessary loads." Write full sentences. Fragments are fine in labels, table cells and chart annotations.
35. **Figures that do not reconcile.** Numbers on the same page that disagree, like "−50 kW you no longer buy" beside "−15%" and "750 kWp less"; a bar drawn at 20% for a 15% cut; a time or session number nobody confirmed; a label that contradicts its source, like "declared peak" for a peak the utility meters. Confident specifics nobody checked are slop too. Check every figure against the others on the page and against its source. If a fact is not confirmed, use a visible placeholder such as "Session X.Y" and flag it.

### Framing and register

36. **Stock correspondence.** "I hope this message finds you well", "I am writing to", "Dear [team]", and the clerk register: "apologizing for any inconvenience", "please point out any issues and I will try to resolve them". Start with the point and say what you did and what you need. Check that no bracketed placeholder such as "[Your Name]" is left.
37. **Tenuous significance.** A minor subject said to "play a role in" or "contribute to" something larger ("contributes to the broader history of early aviation"), or a fact said to have "generated debate", "prompted broader reflection" or "raised questions". Name the mechanism, or who argued what, or cut. Cut preambles that admit low importance and then claim importance.
38. **Vague connection.** "associated with", "connected to", "in connection with", "ventured into", "began his career as". State the relation: "was CEO of", "taught at", "ran for office".
39. **Section scaffolding.** Headings and blocks built from a template: "Challenges and Opportunities", "Future Outlook", "Key takeaways", "Questions to consider", a `---` rule between every section, emoji-labelled blocks, and a small table holding a handful of facts that fit in a sentence. Name each heading for its content and use prose for a few facts.
40. **Caveats that tell the reader how to read a claim.** "should be treated as X rather than Y", "does not by itself establish". State the claim at its real strength.

### Stock frames and jargon

41. **Stock openers and frames.** "In today's fast-paced world", "In the ever-evolving landscape of", "In the realm of", "At its core", "When it comes to", "The truth is", "Now more than ever", "At the end of the day", "Moving forward", "One thing is clear". Delete the frame and start with the fact, date, name or action.
42. **Business jargon.** "problem space", "solution space", "value proposition", "go-to-market motion", "operating cadence", "pain points", "actionable insights", "move the needle", "low-hanging fruit", "circle back", "frameworks for thinking about X". Name the actual problem, option, action, metric or decision. If the sentence can't be restated without the jargon, the claim underneath is vague. Keep a term that a glossary or the house documents use precisely.

### Sentence shapes

43. **Repeated sentence shapes.** The rhythm gives the draft away even when every word is plain. Watch for a three-beat run of short sentences where one would do ("It mattered. It changed things. It was real."), the "No X. No Y. Just Z." punchline, a list with its final "and" dropped for drama ("She opened the laptop, ran the script, watched it fail."), and the same mold in consecutive sentences or paragraphs, such as subject, verb, object, then a trailing "-ing" clause every time. Keep the strongest sentence of a triad and fold in anything new, put the "and" back, and vary the build so the shape follows the content. Rule 34 covers fragments in body copy; this rule covers repetition.

### Page chrome

44. **Chrome copy on pages and artifacts.** The small text around the content of an HTML page, artifact, dashboard or landing page: status labels with nothing behind them ("All Systems Operational", "AI Engine Active", a "live" dot), hype badges and pills ("AI-POWERED", "10X FASTER", "MOST POPULAR", "BETA", "Introducing v2.0, Now Live"), stock callout labels ("AI Insight:", "Pro Tip:", "Deployment Ready:", a ✨ before each subheading), stock placeholders and buttons ("Ask AI anything...", "Generate with AI", "Book a Demo"), and social proof or stats with no source ("Trusted by innovative teams at the world's leading companies", "14.8M+ users", "99.99% uptime", testimonials from people nobody can check). Rule 35 checks that figures agree with each other; this rule checks that a source exists at all. Cite the source in a footnote, state the plain fact the label stands for, or cut it. Visual tells on the same pages are rule 46.

45. **Letter voice in a deliverable.** A client workbook, guide, form or report that talks like a cover email: "This workbook answers your request of 2 Dec", "Tệp này trả lời đề nghị ngày ... của Ban", "<firm> reviewed the 108 rows", "the Department can ...", "attached to the email of ...". The email carries the conversation; the file is a reference document that outlives it. Write document voice instead: "Scope: ...", "Results: ...", "Record comments in column I". Put the brand in the logo or footer, not the title or body, and leave out internal staff names. A user called this amateurish on a bank client data list (2026-12-04).

### Page design

46. **Design tells on pages and artifacts.** The look of a generated page gives it away as fast as its words: a purple gradient, a coloured stripe bent around the rounded corner of a callout, cream background, Inter or Space Grotesk, a small tracked uppercase label above every heading, 01/02/03 section markers, neon glows, the same fade-up on every section, one word of the headline in an accent colour, an arrow on every button. Run `scripts/design_scan.py` on the file and fix each hit with a choice taken from the brief, the house style or the content. Swapping one default for the next (indigo to teal, Inter to Geist) is the same tell. Then look at a screenshot for what a regex cannot see: the stock hero over three cards, icon tiles over card headings, nested cards, filler sparklines. `references/design-tells.md` lists every rule and its fix. Where the brand really asks for a flagged pattern, keep it and waive it in the file with `<!-- unslop-disable <rule>: reason -->`.

### Controlled English

47. **Near-controlled English for instructions and technical text.** Procedures, how-tos, specs, README steps and anything a non-native or non-specialist reader acts on: aim about 80% of the way to ASD-STE100 (Simplified Technical English). On top of rules 27-31, keep sentences to 20 words or fewer, give one action per instruction in the imperative, put the condition first ("If the file is missing, run sync."), use present tense for how things work, pick one word for each thing and never swap in a synonym, break noun stacks longer than three words, and write numbers as digits with units. Relax the approved-word list where a common word is clearer; full compliance reads stiff. Rules and before/after examples: `references/plain-english.md`. Skip it for persuasive or narrative prose, where rhythm matters more than parse speed.

Rules 36 to 40 and the additions to rules 1 to 12, 19 to 25 and 27 to 30 draw on Wikipedia, "Signs of AI writing" (en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing, CC BY-SA 4.0), read 2026-10-21.

`references/overcompletion.md`, rules 41 and 42, and the additions to rules 10, 24, 25 and 33 and to "Adding soul" are adapted from EveryInc/compound-writing (github.com/EveryInc/compound-writing, MIT), skill cw-ai-check at commit 8fd0ec8, read 2026-11-11. `references/ai-tells-lexicon.csv` is copied from the same repo's cw-ai-check, except the "Page chrome" rows at the end, and rule 43 and the redundant pairs in rule 23 draw on its lexicon and cw-hemingway, at commit 90f043c, read 2026-11-21. `scripts/lexicon_scan.py` is written for this skill.

Rule 44 and the lexicon's "Page chrome" rows draw on Slopstrap (slopstrap.mikelacher.com), a parody CSS framework that ships each "vibecoded" page tell as a component, read 2026-11-28.

Rule 46, `scripts/design_scan.py` and the lexicon's "Marketing buzzword" rows draw on pbakaus/impeccable (Apache-2.0), anthropics frontend-design (Apache-2.0), emilkowalski/skills and addyosmani/agent-skills (MIT), read 2026-12-05. Commits and files are listed in `references/design-tells.md`; no code was copied.
