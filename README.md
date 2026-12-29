# Read Receipts

A Claude skill that reads an entire one-on-one chat and writes a long, funny, honest report about the two people in it. You get a web page with stats, charts and the real messages as chat bubbles.

![The top of a sample report: a title, a calendar with one square per day, and coloured stat cards](docs/sample.png)

The couple in the sample is invented. To see the whole report, download [`example/sample-report.html`](example/sample-report.html) and open it in a browser.

## What you get

- **The report:** what this relationship runs on, the role you think you play and the one the messages show, the fight you keep having, what never gets said, the tender parts, a leaderboard, star ratings and a dictionary of your private words.
- **The stats:** a calendar of every day you talked, who talks and who starts, reply times, busiest hours, streaks and silences, top words and emojis, apologies and love yous.
- **Real quotes:** code copies every message bubble from the chat, so those can't be misquoted. A separate fact-check looks for claims the messages don't support.

It reads the whole chat, including the oldest messages. It works for partners, crushes, exes, best friends, friends, family and work. Group chats aren't supported.

## Install

You need [Claude Code](https://claude.com/claude-code), in the terminal or in the desktop app's Code tab, and Python 3.9 or newer. There is nothing else to install.

```bash
git clone https://github.com/imsudip/read-receipts.git ~/.claude/skills/read-receipts
```

Or with the GitHub CLI:

```bash
gh repo clone imsudip/read-receipts ~/.claude/skills/read-receipts
```

Then start a new Claude Code session.

To update later:

```bash
git -C ~/.claude/skills/read-receipts pull
```

To uninstall, delete the `~/.claude/skills/read-receipts` folder.

## Export your chat

| App | How |
|---|---|
| WhatsApp | Open the chat, tap the name or the ⋮ menu, **Export chat**, **Without media** |
| Telegram Desktop | Open the chat, ⋮, **Export chat history**, format **JSON** |
| Instagram | Accounts Center, **Download your information**, Messages, format **JSON** |

iMessage isn't supported yet.

## Use it

Open a session in a folder where you're happy to keep the results, and type:

```
/read-receipts
```

Claude asks a few questions: which chat, the backstory, which one is you, how deep to read, and where the report should go. The results are saved in `chat-reports/` inside that folder.

### Choosing the depth

The chat is split into parts and each part gets its own reader. Smaller parts mean closer reading, but also more time and more of your plan's usage. For a chat of 126,000 messages:

| Depth | Readers |
|---|---|
| Quick | 41 |
| Standard | 77 |
| Deep | 151 |

Shorter chats need far fewer, and Claude shows you the real number before it starts. In testing, each reader used roughly 90,000 to 105,000 tokens, so start a big chat with Quick and Haiku readers.

Neighbouring parts overlap by 60 messages, and readers note what was still unsettled. That way a fight in one part can be matched with its make-up in the next.

## Privacy

- Claude reads the chat, so its text goes to Anthropic like anything else in a Claude Code session.
- Counting, splitting and building the page happen on your computer.
- A report published as a web page is private until you share it. You can also choose to keep it as a file only.
- The report contains the other person's real messages. Think about that before you share it.
- At the end, Claude offers to delete its working copy of the chat.
- `.gitignore` leaves out `chat-reports/` and the usual export file names. Check before you commit anything all the same.

## How it works

1. `scripts/chat.py` reads the export, counts everything and splits it into overlapping parts.
2. Haiku or Sonnet readers each take notes on one part.
3. `chat.py` checks every quote in the notes against the real message and joins the notes in date order.
4. Claude writes the report, following the guides in `references/`.
5. A Sonnet reader fact-checks it against the original messages.
6. `scripts/page.py` builds the page.

Run the tests with:

```bash
python3 tests/test_chat.py
```

## Tested so far

The full process has been run on an invented WhatsApp chat of 2,602 messages with Haiku readers. Counting and splitting were tested on 126,006 messages. Telegram and Instagram have only been tested with small made-up files, not real exports.

## Credits

All code and text here were written from scratch for this skill. Ideas and design were inspired by:

- [dr-jean-app](https://github.com/lucianoahlemeier-ux/dr-jean-app) — onboarding flow, report section structure, relationship lenses, and the split-read-then-write approach.
- [kabir](https://github.com/AvyanshKatiyar/kabir) — numbered messages, `happened`/`claimed`/`joke` labels, directional notes, and checking claims against the raw messages.
- [WhatBrendonThinks](https://github.com/GilsaMedia/WhatBrendonThinks) — fun chat statistics and counts.

The narrator is called Walt. This project isn't affiliated with What Brandon Thinks; none of its prompts are public or used here.
