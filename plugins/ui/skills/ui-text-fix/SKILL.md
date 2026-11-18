---
name: ui-text-fix
description: >
  Find and cut useless UI text in an app: explanations, teaching, repetition,
  long labels, toasts and empty states. Shows the list first, applies only what
  the user approves, removing the element, the translation keys, dead code and
  the tests that asserted it. Use when the user says the screens explain too
  much, the copy eats space, or asks to trim the app's microcopy.
disable-model-invocation: true
argument-hint: "[a screen, a folder or a strings file; omit for the whole app]"
license: MIT
---

# UI text fix

Good UI is intuitive and quiet, not a page of explanations. Every line of text on a screen costs space and attention;
it stays only if the user would make a mistake without it. Find the rest, propose a cut for each, and change nothing
until the user picks.

Reply in the user's language. Judge the text in the app's main language; the other languages follow it.

## First: who reads it

The rules below are written for a **working tool**: staff or professionals who open the app every day and know their
job (an internal app, a back office, an admin console). Decide which kind each screen is before judging its text:

- **Working tool.** Apply the rules as written.
- **Public or first-use screens** (a customer's checkout, a patient's form, sign-up, onboarding, a first run). The
  reader comes once and knows nothing. A short line that prevents abandonment, a wrong entry or distrust stays: what
  happens next, when they pay, what is optional, that their data is safe. Rules 2 and 8 apply only to text that is
  always visible and long; the other rules apply as written.
- **Marketing pages and editorial content** (landing, pricing, articles). Out of scope: there the text is the product.
  Say so and stop, or limit the pass to the app-like parts (forms, buttons, toasts) if the user wants.

## What goes

1. **Explaining how the app works or why something is as it is.** „Nu e lista de lucru: semnalele de rezolvat sunt în
   Semnale.” „Codul îl face aplicația din denumire.” „Dacă pacientul are un semnal deschis, programarea îl închide
   singură.”
2. **Teaching people their job.** „Nu scrie în text medicul…: mesajul apare pe ecranul blocat.” „Pune cheia în setările
   sistemului care trimite.” The users are professionals; the app does not train them.
3. **Saying what the screen already shows.** A line under a badge that repeats the badge, a card line that repeats the
   summary above, a tooltip that restates a tab or button name, „Nicio modificare nesalvată” beside disabled buttons.
4. **Ledes, greetings, happy talk.** A sentence under the page title about what the page is for.
5. **Badges, chips and examples nobody acts on.** „Textul nostru”, suggested names, „De exemplu:” chips, placeholder
   essays.
6. **Hints for standard keys or gestures.** „↑ ↓ alegi · Enter deschizi”, „apasă ca să adaugi”.
7. **Guessing why something is missing.** „Poate a fost șters, sau linkul e greșit.” Say that it is missing; stop.
8. **Reassurance nobody asked for.** „Testul doar citește; nu trimite nimic.”

## What gets shorter

9. **Labels and buttons: the verb and its object, one to three words.** „Trimite la Meta spre aprobare” → „Trimite la
   aprobare”; „Așa îl primește pacientul” → „Previzualizare”; „Vezi pașii și harta fluxului” → „Vezi fluxul”.
10. **No parentheticals or trailing qualifiers.** „(apasă ca să adaugi în text)”, „Până la (inclusiv)”,
    „· fără diacritice (le scoatem noi)”.
11. **Toasts state the result.** „Trimis la aprobare.” „Programarea e făcută.” Not the next steps, not the details the
    user just saw.
12. **Empty states: one line, at most one action.** „Încă nimic primit.” and, only for whoever can fix it, one button
    „Generează o cheie API”.
13. **Errors: the reason; drop the instruction only when the fix is obvious from it.** „Parola nu e corectă.”, not
    „… Scrie-o din nou.” Keep a tail that is the fix: „Sesiunea a expirat. Autentifică-te din nou.”, „Fișierul e prea
    mare. Maxim 10 MB.”
14. **Warnings before an irreversible action: the consequence and „Nu se poate anula.”** Keep them, short.
15. **One precise verb per act, everywhere.** If a key is „generated”, the button, the toast, the metadata under it and
    the permission's description all say „generează”. When the user corrects a word, search every string for it in
    every language before saying done.

## What stays

Page and section names, field labels, column heads, states, numbers, a confirmation's question, a refusal's reason, a
short warning before an irreversible action, a privacy or audit consequence („rămâne scris în jurnalul de audit”), a
clinical or safety caution, text that is vague on purpose for security („Dacă adresa are un cont, v-am trimis un link”),
validation ranges, the „(opțional)” field marker. Accessible names stay too: `aria-label`, `sr-only` text, `alt`, and
any text that is a control's only label (an icon-only button's tooltip, a placeholder standing in for a field label);
rule 3 does not apply to them. Text the server sends can only be hidden by the client, not shortened:
list it as a server change.

## Process

1. **Scope.** `$ARGUMENTS` names a screen, folder or strings file; empty means the whole app. Find where the UI text
   lives (string dictionaries, `t("key")` calls, hard-coded text in components) and skip pages the user excluded.
2. **Calibrate.** Decide who reads each area (above). Read the user's earlier remarks on text if the project keeps them
   (a feedback file, review comments); their own corrections outrank these rules. Then read
   [examples.md](references/examples.md) for how hard to cut, not for what to write: its examples come from one
   Romanian clinic staff tool, so take their strictness, never their words, language or domain.
3. **Find.** For each string, look up where and how it renders: help under a field, a section's subtitle, tooltip,
   placeholder, toast, empty state, dialog body, badge. The same words weigh differently as a tooltip and as a line that
   is always visible. For a large app, split by area and run read-only subagents in parallel, each given these rules and
   the user's examples, each returning the table below.
4. **Show the list before any edit.** A table, most valuable first, near-identical cases grouped in one row:

   | # | Where (screen › part) | Key(s) | Text now (verbatim) | Proposal: Delete or → new text | Why (≤ 10 words) |

   Write the headers and „Delete” in the user's language.

   Then the borderline cases left out on purpose, one line each. Point out a row that changes layout, not only words
   (a sentence under every row of a grid, a column of hints), and anything found by the way (unused keys, a wrong
   text). Save the list as a file when it is long, and ask: all, all except some rows, or one area at a time.
5. **Apply only what was approved.**
   - „→ new text”: change it in every language, keeping the placeholders; when a placeholder goes, fix the call that
     fills it so nothing prints raw. A translation you wrote into a language the user did not review is marked as such
     in the report, per language.
   - Delete: remove the element that renders it, the key in every language, and whatever becomes dead (props, helpers,
     CSS, imports). Keep code comments true.
   - In tests that asserted a removed text, drop that assertion and keep their other checks; delete a test only when
     nothing else is left in it. Do not add assertions that the text is absent.
6. **Verify.** Type check, lint and the test suite. Then open the screens where an element was removed: a shorter text
   or a missing line can make a bar wrap, leave an empty box or shift a layout. If no browser or screenshot tool is
   available, list the screens that were not checked visually instead of skipping silently. Report what changed per
   row, and any row that could not be applied as written.
