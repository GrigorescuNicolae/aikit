---
name: unslop
disable-model-invocation: true
description: Rewrite prose to remove the tells that make text read as machine-generated (em dashes, emoji headings, emphasis spray, filler, hedging), then verify nothing but wording changed. Use when the user wants text cleaned up, mentions slop, or asks to unslop a document, a diff, or a branch.
argument-hint: "[what to clean: a path, a glob, or nothing for the branch's changes]"
allowed-tools: ["Bash(git diff:*)", "Bash(git status:*)", "Bash(git log:*)", "Bash(git show:*)", "Bash(grep:*)", "Read", "Edit", "Glob", "Grep"]
---

# Unslop

Strip the patterns that mark text as machine-written, keeping the meaning intact.

Adapted from the `unslop` skill in [cursor/plugins](https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md).

## Scope

`$ARGUMENTS` names what to clean. With no argument, take everything the branch
touches: `git diff --name-only <base>...HEAD`, plus uncommitted changes. Ask for the
base branch if it is not obvious.

Clean prose wherever it lives: Markdown, HTML, XML doc comments, code comments,
commit-message drafts, and the message strings a script prints. Never touch
identifiers, string keys, SQL, or anything a machine parses.

## Steps

1. **Count the tells first.** Grep for each pattern and report the counts before
   editing. It scopes the work and gives you a before/after number.
2. **Rewrite, one occurrence at a time.** Judgement per sentence, not a global
   find-and-replace. A regex is fine only for a shape that repeats identically.
3. **Self-audit.** Re-grep. Then read the result and ask what still reads as
   generated, and fix that too.
4. **Verify structure.** Markdown table column counts, HTML tag balance, and code
   lines must be identical to before. Say so in the report.

## The patterns

**Content**

1. Puffery: "pivotal moment", "testament to", "evolving landscape". Report the event.
2. Name-dropping with no substance. Pick one source, quote what it said.
3. Trailing participles: "highlighting...", "ensuring...", "showcasing...". Cut them.
4. Brochure adjectives: "nestled", "vibrant", "renowned", "must-visit".
5. Vague attribution: "experts believe", "critics argue". Name them or cut.
6. The "despite challenges, X continues to thrive" template. Give the facts.

**Language**

7. Stock vocabulary: delve, crucial, intricate, pivotal, tapestry, underscore.
8. Elaborate ways to say *is*: "serves as", "stands as", "boasts", "features".
9. "Not just X, but Y." Make the point outright.
10. Padding an idea into a triplet. Use however many you actually have.
11. Cycling synonyms for one thing. Pick a term, reuse it.
12. False ranges: "from X to Y" where the endpoints share no scale.

**Style**

13. **Em dashes: none.** Periods, commas, colons, semicolons. Swapping in
    parentheses trades one tell for another, so vary the replacement.
14. Colons as a mid-sentence hinge. Fine ahead of a list or an example.
15. Bold on ordinary adjectives and adverbs. Keep it for labels and real warnings.
16. Inline-header lists whose bold label just restates the sentence. A bold lead-in
    ending in a period that introduces new information is fine.
17. Title Case Headings. Sentence case.
18. Decorative emoji in headings and bullets.
19. Curly quotes. See the language note below before applying this one.

**Communication artifacts**

20. Chatbot pleasantries: "I hope this helps", "Certainly", "Found it".
21. Knowledge-cutoff disclaimers: "while specific details are limited".
22. Sycophancy: "great question", "you're absolutely right".

**Filler**

23. "In order to" is "to". "Due to the fact that" is "because". "It is important to
    note that" is nothing.
24. Stacked hedges. "could potentially possibly be argued that it might" is "may".
25. Generic forward-looking closers: "the future looks bright".

**Jargon**

26. Abstract metaphor nouns hiding a simpler word: substrate (base), wedge in (add),
    vector (way), harness, surface, bedrock, scaffolding, paradigm, gold-plating
    (more than the job needs), ratchet, evacuate (move out), endgame (last phase),
    north star, flywheel.

**Plain speech**

27. Say what it does, not how it feels. "SQL you can read" becomes "a column rename
    fails the build". **Test: a sentence that would fit unchanged in another
    project's docs says nothing about this project. Delete it.**
28. Split a sentence the reader has to re-read. One idea per sentence.
29. Passive voice. Name the actor: "the compiler validates queries".
30. Adverbs propping up a weak verb. "runs quickly" is "is fast", or a number.
31. The plain word: use, not utilize; help, not facilitate; many, not numerous.
32. Mannered prose: aphorisms ("wire it or delete it"), rhetorical fragments, personified
    code ("the plan holds it"), figurative verbs ("rides along", "stands on"). Say the
    literal thing: "a dial worth turning" is "a parameter worth varying".
33. Over-compression: dropped articles, verbless fragments, arrows and abbreviations the
    reader has to decode. "bad date → exit 2, no write" is "The parser rejects a bad
    date, exits with code 2, and writes nothing."

## Voice

Pattern removal alone leaves something equally recognisable, because voiceless prose
is its own tell. Hold an opinion instead of listing balanced pros and cons. Vary
sentence length. Admit complexity. First person is allowed. Perfect parallel
structure reads as machine output, so let some asymmetry stand.

**Match the register of the document.** An operational runbook, a legal notice, or a
release note does not want personality; a README, a design doc, or a post-mortem
does. Adding voice to a document read at 3am under pressure makes it worse.

## Language

Patterns 1 to 12, 26, 31 and 32 are English vocabulary rules. They do not transfer.
When the text is Romanian, or any language other than English, apply only the
structural patterns: 13 to 18, 20 to 25, 27 to 30, and 33.

Pattern 19 is wrong outside English. Romanian low-high quotation marks are correct
typography, not a tell. Leave the convention of the language alone.

## Leave alone

- **Legended symbols.** A glyph defined in the document's own key is a data value in
  a column, not decoration. The rule is about ornament.
- **Empty-cell dashes** in tables. That is typography, not the em-dash construction.
- **Quoted material**, error text copied from a tool, and anything attributed to
  someone else.
- **Anything the reader greps for.** Renaming a heading that other files link to, or
  a message string a runbook tells the operator to look for, breaks a reference.
  Check first, then rename in both places or not at all.
- **Terminology.** Pattern 11 says pick one word and reuse it; that is the opposite
  of replacing a domain term with a synonym. Never rename a concept.

## Report

Finish with:

- A table: pattern, count before, count after.
- One before/after pair that shows the typical rewrite.
- **Every rule you deliberately skipped, and why.** A skipped rule is a judgement
  call the user needs to see, not a silent omission.
- The structural verification result: tables, tags, code lines unchanged.

## Rules

- **This is a wording pass.** Any change to code, data, structure, or meaning is a
  bug in the pass. Verify, do not assume.
- **Correct the pattern, do not launder it.** Replacing every em dash with a
  semicolon is the same tell wearing a different hat.
- **Do not shorten for the sake of it.** A dense technical sentence that survives
  every pattern above is finished. Leave it.
- **Report a typo you find, do not silently fold it into the pass.** It is a
  different kind of change and belongs in its own line of the report.
