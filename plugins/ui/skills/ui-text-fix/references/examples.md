# Examples: how hard to cut

**Use these to calibrate strictness, not content.** They come from one product: a clinic staff tool in Romanian, used
daily by staff who know their job, corrected screen by screen by its product owner. Do not copy their words, their
language or their medical domain into another product. Copy the bar: a whole sentence goes when it only explains, not
just a word of it.

The owner's rule: „Un design bun e intuitiv și discret, nu cu explicații kilometrice. Mănâncă spațiu.” (*Good design is
intuitive and quiet, not miles of explanation. It eats space.*) On a writing rule shown to the users: „Nu îi învățăm noi
să-și facă treaba.” (*We don't teach them their job.*)

## What the owner cut (a working tool)

| Where | Before | After | Rule |
|---|---|---|---|
| Home, under the title | „Bună ziua, Dr. … Aici urmărești…” (*Good day, Dr. … Here you follow…*) | removed | 4 |
| API inbox, empty page | „Niciun sistem al clinicii n-a trimis încă nimic prin API.” + „Nu e lista de lucru: semnalele de rezolvat sunt în Semnale. Acum sunt 45 active.” + „De ce e gol: clinica nu are nicio cheie API, deci niciun sistem nu poate trimite aici. Generează o cheie în Chei API” (*Not the work list: the signals are in Signals, 45 active. Why it is empty: the clinic has no API key, so…*) | „Încă nimic primit.” (*Nothing received yet.*) + button „Generează o cheie API” (*Generate an API key*), only for who manages keys | 1, 12 |
| Message texts, above the editors | „Nu scrie în text medicul, specialitatea, serviciul sau locul: mesajul apare pe ecranul blocat al telefonului…” (*Do not name the doctor… the message shows on the lock screen…*) | removed; the server still refuses a bad text with its reason | 2 |
| Message texts, per card | „SMS e oprit acum: textul se folosește când pornești canalul.” (*SMS is off now: the text is used once you turn it on.*) | removed: the summary above says it | 3 |
| Message texts, card badge | „Textul nostru” / „Textul clinicii” (*Our text / The clinic's text*) | removed | 5 |
| Message texts, chips label | „Poți folosi (apasă ca să adaugi în text)” (*You can use (press to add to the text)*) | „Adaugă în text” (*Add to the text*) | 9, 10 |
| Message texts, preview head | „Așa îl primește pacientul (cu cele mai lungi valori)” (*How the patient gets it (with the longest values)*) | „Previzualizare” (*Preview*) | 9, 10 |
| SMS count | „249 de caractere · 2 SMS-uri din cel mult 2 · fără diacritice (le scoatem noi)” (*… · no diacritics (we remove them)*) | „249 de caractere · 2 SMS-uri din cel mult 2” | 10 |
| WhatsApp text, button and toast | „Trimite la Meta spre aprobare” / „Textul a plecat la Meta spre aprobare; până o aprobă, se trimite cel de acum.” (*Send to Meta for approval / The text went to Meta; until approved, the current one is sent.*) | „Trimite la aprobare” / „Trimis la aprobare.” (*Send for approval / Sent for approval.*) | 9, 11 |
| New API key | three suggested-name chips + „Numele te ajută doar pe tine să o recunoști în listă.” (*The name only helps you recognise it.*) | all removed („La ce ajută asta?”, *What is this for?*) | 1, 5 |
| API key verb, then everywhere | „Fă cheia” (*Make the key*); then a link and a permission still saying „fă/fac” | „Generează” (*Generate*) in every place (the owner: „Mai e și aici.”, *It's here too.*) | 15 |
| Next step, when an AI handles it | „Se ocupă asistentul AI · nu e nevoie de tine” (*The AI assistant handles it · you are not needed*) | „Se ocupă asistentul AI” („sounds very bad”) | 1 |

Kept on purpose in the same tool: the warning before regenerating the demo from scratch, „rămâne scris în jurnalul de
audit” (*it stays in the audit log*) beside revealing a national ID, every refusal's reason, clinical cautions on
AI-proposed findings.

## What stays on a public or first-use screen

Generic illustrations of the other side of the bar. On these screens the reader comes once; a short line that prevents
abandonment, a wrong entry or distrust earns its space.

| Where | Text | Why it stays |
|---|---|---|
| Checkout, beside the pay button | "You won't be charged until we confirm your booking." | Prevents abandonment at the payment step |
| Sign-up, under the email field | "We only use it to send your confirmation." | Distrust is the reason people leave a form |
| A patient's appointment form | "Bring your ID and referral." | The reader cannot know it, and a missing paper costs a visit |
| Onboarding, first empty dashboard | "Connect your calendar to see your bookings here." + one button | A first run with no next step looks broken |

Even here, rules 3, 7, 9, 10, 11 and 15 hold as written: no repetition, no guessing, short buttons and toasts, one verb.
