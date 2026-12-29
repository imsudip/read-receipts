# Writing the report

Read `voice.md` first. It decides how this sounds; this file decides what goes where.

People share these because they feel seen. The jokes earn trust; the insight is the product.

## Before writing, decide

1. **The thesis.** What they think the problem or the story is, and what it really is.
2. **One structural image** for the relationship, to come back to.
3. **The loop.** The recurring fight, misunderstanding or dance, as steps, with an early and a late example years apart. A pattern that turns up in many parts of the dossier beats any single great incident.
4. **The open threads.** The dossier lists what crossed from one part to the next. Follow each to its end: made up, dropped, or came back years later. That is often where the story is.
5. **What goes unsaid.** One or two topics they raise and drop.
6. **The serious thing**, and whether it is heavy (see below).
7. **Which incident goes where.** Use each once, and use all the years, not only the recent ones. If the reader asked a question, decide where it gets answered, straight.

## Flavour

- **classic**: funny and honest in equal parts. 2,200 to 3,000 words.
- **deep**: fewer jokes, more on how the pattern formed and changed. 3,500 to 4,500 words.
- **mirror**: about the person who asked: how they come across, what they do to the other person, what they cannot see. Fair, not flattering. 2,200 to 3,000 words.

## Format

Write `report.md` in the run folder. The page builder reads these exact markers. Each heading has a key, one emoji that suits it, and a title-case heading of your own:

```
# The Title: a Time Span, a Count, and What Keeps Happening

The opening, four to six paragraphs, with the exact message count from facts.md.

## [metaphor 🏗️] What You Two Are, Structurally
## [roles 🪞] The Role You Think You Play, and the One in the Messages
## [tension 🔁] The One Fight, or Dance, You Keep Having
1. The first step of the loop
2. The next one
## [unsaid 🤐] What Neither of You Finishes Saying
## [tender 🕯️] One True, Quiet Thing
## [leaderboard 🏆] The Leaderboard
- **who wins at X:** Name, with a one-line verdict
## [stars ⭐] The Star Review
- 4/5 **Dimension:** one line grounded in something real
**The overall verdict line.**
## [glossary 📖] A Dictionary, for the Historians
- **phrase:** what it means here
## [right 🌱] What You're Doing Right That You Can't See
## [wrong 🪓] What You're Doing Wrong That Nobody Loves You Enough to Say
> The one serious request, in two or three sentences: something they can do this week.
## [closer 🚪] ...
**One short last line that calls back to their own joke.**
```

Keep that order and all eleven sections, plus the title and opening. The first four are the heart: give them well over half the words, and make tension the longest. Each of the four is a proper chapter: several full paragraphs, two to four sets of bubbles from both people, and a short list where it helps. The leaderboard, stars and glossary are quick relief. Translate the headings if the report is in another language, and keep the keys in English.

**Quotes.** Give ids only, one per line. Code fills in the sender, the time and the exact words, so a quote cannot be wrong:

````
```chat
R1042
A1043
```
````

One to six messages per block. Choose lines that land without context, or set them up in one clause with the date. Use 20 or more across the report, from different years.

A few words quoted inside a sentence go in *“curly quotes, in italics”*, copied exactly. The checker looks for them in the chat, so do not use curly quotes for anything else.

**Sources.** After a factual claim that no quote block beside it proves, add its id: `Arjun has missed three birthdays. [R1042, R8810]`. These are removed from the page and used by the fact check.

**Charts.** Put one where it proves the point beside it, on its own line, with a headline that states the finding in their terms:

`[[chart:tug | Riya starts it. Arjun finishes it.]]`

| name | shows |
|---|---|
| tug | who does more: starts, texts, words, writing again with no answer, apologies, "love you"s, laughs |
| months | messages per month, one person up and the other down |
| mood | warmth and tension across the whole chat, as the readers scored it |
| replies | median reply time for each, by year |
| clock | when they talk, by weekday and hour |
| words | each person's signature words and emojis |

The page opens with a stats section: a calendar of every day, then cards for who talks and starts, rhythm, words, and telling details (first messages, love yous, apologies, laughs), so do not retell those numbers in the opening. Charts you leave out are added near the end, so place the ones that matter: `tug` near roles, `mood` in tension.

## Heavy things

Heavy means self-harm or threats of it, violence, coercive control, abuse, or someone in real danger or despair.

- **In the past, and they came through it:** talk about it in the opening, before any joke. Say what the messages show without quoting the worst lines, say that a threat like that is always a real safety matter however it was meant, and say who can help if it comes back (a local crisis line or emergency number, a doctor, someone they trust). Then turn, and write the rest of the report.
- **Recent or ongoing:** set `"serious_mode": true` in setup.json. No comedy, no leaderboard, no stars. Say plainly what the messages show and point to real help. Tell the user in chat before building the page.
- Never assign blame for someone's distress, and never tell a person that staying keeps someone else alive.
- If crisis numbers are needed, look up the current ones for their country. Do not write one from memory.

If nothing is heavy, the serious note is the one in [wrong].

## Rules

- **Transplant test.** If a line could be about another pair, cut it.
- Take every number, including years and time spans, from facts.md. Do not estimate, and do not turn a keyword count into a feeling.
- Respect the labels: a `joke` is not an event, a `claimed` is what someone said, and one incident is not a habit. Any "always", "usually", "never" or "your answer to that is" needs a count from `chat.py phrase` first.
- Do not diagnose real people. No attachment styles or disorders stated as fact.
- Be even-handed. The other person is not here to answer, so say where their side would differ.
- Say what texts cannot show when it matters (calls, time together, voice notes).
- Leave out anyone's health, sexuality or money trouble, and secrets about third parties, unless the report is pointless without it; then be gentle. No names of people outside the chat: "a friend", "your sister".
- If the chat shows slurs or bigotry, name it plainly without repeating the words.
