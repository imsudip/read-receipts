#!/usr/bin/env python3
"""Check a report and turn it into one self-contained web page.

  page.py check <run-dir>            problems to fix before building
  page.py build <run-dir> [--local]  writes index.html (--local: no web fonts, so nothing loads from the internet)
"""
import argparse, base64, collections, datetime as dt, html, json, pathlib, re, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chat import load, norm

PERSONA = "Walt"
KEYS = ["metaphor", "roles", "tension", "unsaid", "tender", "leaderboard", "stars", "glossary", "right", "wrong", "closer"]
CHARTS = ["tug", "months", "mood", "replies", "clock", "words"]
esc = lambda s: html.escape(str(s), quote=True)
CITE = r"\s*\[(?:[A-Z][a-z]?\d+)(?:,\s*[A-Z][a-z]?\d+)*\]"


def sections(md):
    parts = re.split(r"(?m)^## +", md)
    title = re.search(r"(?m)^# +(.+)$", parts[0])
    opening = re.sub(r"(?m)^# +.+$", "", parts[0], count=1).strip()
    out = []
    for p in parts[1:]:
        head, _, body = p.partition("\n")
        m = re.match(r"\[(\w+)(?:\s+([^\]\w]+))?\]\s*(.*)", head)
        out.append((m[1], m[3], body.strip(), (m[2] or "").strip()) if m else ("", head, body.strip(), ""))
    return title[1].strip() if title else "", opening, out


def check(run):
    md = (run / "report.md").read_text()
    setup = json.loads((run / "setup.json").read_text())
    stats = json.loads((run / "stats.json").read_text())
    msgs, idx = load(run)
    title, opening, secs = sections(md)
    bad, warn = [], []
    if not title:
        bad.append("no '# ' title line")
    if not re.search(rf"(?<!\d){stats['total']:,}(?!\d)|(?<!\d){stats['total']}(?!\d)", opening):
        bad.append(f"the cold open must give the exact message count, {stats['total']:,}")
    keys = [x[0] for x in secs]
    want = [k for k in KEYS if k not in ("leaderboard", "stars")] if setup.get("serious_mode") else KEYS
    if [k for k in keys if k in want] != want or set(keys) - set(KEYS):
        bad.append(f"sections are {keys}; expected {want}")
    n_quotes = 0
    who = {v: k for k, v in idx["code"].items()}
    for block in re.findall(r"```chat\n(.*?)```", md, re.S):
        for l in filter(None, map(str.strip, block.split("\n"))):
            m = re.fullmatch(r"([A-Z][a-z]?)(\d+)", l)
            if not m:
                bad.append(f"chat blocks take ids only, one per line: {l[:60]!r}")
            elif not 1 <= int(m[2]) <= len(msgs):
                bad.append(f"no such message: {l}")
            elif msgs[int(m[2]) - 1]["who"] != who.get(m[1]):
                bad.append(f"{l} was really sent by {msgs[int(m[2]) - 1]['who']}")
            else:
                n_quotes += 1
    for m in re.finditer(r"\[((?:[A-Z][a-z]?\d+)(?:,\s*[A-Z][a-z]?\d+)*)\]", md):
        for i in re.findall(r"\d+", m[1]):
            if not 1 <= int(i) <= len(msgs):
                bad.append(f"no such message: {m[0]}")
    everything = "\n".join(norm(m["text"]) for m in msgs)
    prose = re.sub(r"```chat.*?```", "", md, flags=re.S)
    for q in re.findall(r"“([^”]+)”", prose):
        if norm(q).strip(".,!? ") not in everything:
            warn.append(f"“{q}” is in quote marks but is not in the chat")
    for name in re.findall(r"\[\[chart:(\w+)", md):
        if name not in CHARTS:
            bad.append(f"unknown chart: {name}")
    if n_quotes < 12:
        warn.append(f"only {n_quotes} quoted messages; aim for 20 or more")
    if "wrong" in keys and not re.search(r"(?m)^> ", md):
        warn.append("the serious note should be a '> ' line in [wrong]")
    print(f"{len(re.sub(r'[^\w\s]', '', prose).split())} words, {n_quotes} quoted messages")
    for b in bad:
        print("FIX:", b)
    for w in warn:
        print("CHECK:", w)
    if not bad and not warn:
        print("all good")
    return not bad


# ---------------------------------------------------------------- charts

class Charts:
    def __init__(self, stats, mood, people):
        self.s, self.scores, self.people = stats, mood, people
        self.P = [stats["people"][p] for p in people]

    def legend(self):
        return '<div class="legend">' + "".join(f'<span class="{c}"><i></i>{esc(p)}</span>' for c, p in zip("ab", self.people)) + "</div>"

    def draw(self, name, headline=""):
        got = getattr(self, name)()
        if not got:
            return ""
        default, body, note = got
        return f'<figure><h3>{inline(headline or default)}</h3>{body}<p class="note">{note}</p></figure>'

    def tug(self):
        rows = []
        for key, label in (("starts", "conversations started"), ("messages", "messages"), ("words", "words"), ("double_texts", "wrote again with no answer"),
                           ("breaks_silence", "broke a day-long silence"), ("love", "messages with a “love you”"), ("sorry", "messages with an apology"), ("laughs", "laughs")):
            a, b = (p[key] for p in self.P)
            if a + b < 3:
                continue
            x = 100 * a / (a + b)
            rows.append(f'<div class="r"><span class="n">{label}</span><span class="v">{a:,}</span><span class="t">'
                        f'<i class="fa" style="width:{x:.1f}%" data-t="{esc(self.people[0])}: {a:,} ({x:.0f}%)"></i>'
                        f'<i class="fb" style="width:{100 - x:.1f}%" data-t="{esc(self.people[1])}: {b:,} ({100 - x:.0f}%)"></i></span><span class="v">{b:,}</span></div>')
        return "Who does what", self.legend() + f'<div class="tug">{"".join(rows)}</div>', "Counted over every message. A conversation starts after four quiet hours. Love, apologies and laughs are matched by keyword."

    def columns(self, data, top, up, down, ends):
        cells = "".join(f'<div data-t="{esc(t)}"><span class="u"><i class="{up}" style="height:{100 * a / top:.1f}%"></i></span>'
                        f'<span class="d"><i class="{down}" style="height:{100 * b / top:.1f}%"></i></span></div>' for t, a, b in data)
        return f'<div class="cols">{cells}</div><div class="ends"><span>{ends[0]}</span><span>{ends[1]}</span></div>'

    def months(self):
        a, b = self.people
        span = list(self.s["months"].items())
        if len(span) < 3:
            return None
        data = [(f"{month(k)}: {a} {v[a]:,}, {b} {v[b]:,}", v[a], v[b]) for k, v in span]
        top = max(max(x[1], x[2]) for x in data) or 1
        return "Every month you talked", self.legend() + self.columns(data, top, "fa", "fb", (month(span[0][0]), month(span[-1][0]))), \
            f"Messages per month. The tallest bar is {top:,}."

    def mood(self):
        m = [x for x in self.scores if x["warmth"] is not None and x["tension"] is not None]
        if len(m) < 3:
            return None
        data = [(f"{x['start']} to {x['end']}: warmth {x['warmth']}/10, tension {x['tension']}/10", x["warmth"], x["tension"]) for x in m]
        legend = '<div class="legend"><span><i class="warm"></i>warmth, up</span><span><i class="tense"></i>tension, down</span></div>'
        return "The weather between you", legend + self.columns(data, 10, "warm", "tense", (month(m[0]["start"][:7]), month(m[-1]["end"][:7]))), \
            "Scored 0 to 10 by the AI for each stretch of messages it read. A reading, not a measurement. Stretches hold similar numbers of messages, not days."

    def replies(self):
        years = sorted(set(self.P[0]["reply_by_year"]) & set(self.P[1]["reply_by_year"]))
        if not years:
            return None
        top = max(p["reply_by_year"][y] for p in self.P for y in years) or 1
        rows = "".join(f"<div><b>{y}</b><span>" + "".join(
            f'<span class="bar" data-t="{esc(n)}, {y}: {mins(p["reply_by_year"][y])}"><i class="f{c}" style="width:{100 * p["reply_by_year"][y] / top:.1f}%"></i><span>{mins(p["reply_by_year"][y])}</span></span>'
            for c, n, p in zip("ab", self.people, self.P)) + "</span></div>" for y in years)
        return "How long you make each other wait", self.legend() + f'<div class="pair">{rows}</div>', "Median time to answer, counting only answers within 12 hours. Shorter is faster."

    def clock(self):
        c = self.s["clock"]
        top = max(map(max, c)) or 1
        out = ['<span></span>'] + [f"<span>{h if h % 6 == 0 else ''}</span>" for h in range(24)]
        for d, row in zip(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"), c):
            out.append(f"<span>{d}</span>")
            out += [f'<i style="background:color-mix(in oklab,var(--a) {round(100 * (n / top) ** .7)}%,var(--soft))" data-t="{d} {h:02}:00: {n:,} messages"></i>' for h, n in enumerate(row)]
        return "When you are awake for each other", f'<div class="clock">{"".join(out)}</div>', f"Darker means more messages. The busiest hour is {self.s['peak_hour']:02}:00."

    def words(self):
        cols = []
        for n, p in zip(self.people, self.P):
            e = "".join(x for x, _ in p["emojis"][:5])
            w = "".join(f"<span>{esc(x)} <small>{k:,}</small></span>" for x, k in p["signature_words"][:6])
            cols.append(f'<div><h4>{esc(n)}</h4>{f"<p class=e>{esc(e)}</p>" if e else ""}<p>{w or "No word of their own yet."}</p></div>')
        return "You can tell who is typing", f'<div class="words">{"".join(cols)}</div>', "Favourite emojis, and words one of you uses far more than the other."


def month(k):
    return f"{dt.date(int(k[:4]), int(k[5:7]), 1):%b %Y}"


def mins(m):
    return "under 1 min" if m < 1 else f"{m:.0f} min" if m < 90 else f"{m / 60:.1f} hours"


def calendar(s):
    """Every day of the chat: one block a year, one row a month, one square a day."""
    cal = s["calendar"]
    counts = sorted(cal.values())
    cut = [counts[int(len(counts) * q)] for q in (.25, .5, .8)]
    first, last = dt.date.fromisoformat(s["first"]), dt.date.fromisoformat(s["last"])
    years = []
    for y in range(first.year, last.year + 1):
        rows = []
        for mo in range(1, 13):
            cells = []
            for d in range(1, 32):
                try:
                    x = dt.date(y, mo, d)
                except ValueError:
                    break
                n = cal.get(str(x), 0)
                level = 1 + sum(n > c for c in cut) if n else 0
                tip = f' data-t="{day(str(x))}: {n:,} messages"' if first <= x <= last else ""
                cells.append(f'<i class="l{level}"{tip}></i>')
            rows.append(f'<span>{"JFMAMJJASOND"[mo - 1]}</span>{"".join(cells)}{"<b></b>" * (31 - len(cells))}')
        years.append(f'<div><h4>{y}</h4><div class="days">{"".join(rows)}</div></div>')
    return f'<div class="cal">{"".join(years)}</div>'


def numbers(s, people, msgs, serious=False):
    """The story in numbers, before the report. A card is left out when it would be empty or dull for this pair."""
    P = [s["people"][p] for p in people]
    who = [f'<span class="who {c}"><i></i>{esc(n)}</span>' for c, n in zip("ab", people)]

    def card(tint, label, body, wide=True):
        return f'<div class="card {tint}{"" if wide else " half"}"><h4>{label}</h4>{body}</div>'

    def two(values):
        return '<div class="two">' + "".join(f"<div>{w}{v}</div>" for w, v in zip(who, values)) + "</div>"

    def big(n, unit=""):
        return f'<b class="big">{n}</b>' + (f" <small>{unit}</small>" if unit else "")

    def wait(m):
        return big("–") if m is None else big("&lt; 1", "min") if m < 1 else big(f"{m:.0f}", "min") if m < 90 else big(f"{m / 60:.1f}", "hours")

    def group(title, cards):
        return f'<h2>{title}</h2><div class="cards">{"".join(cards)}</div>' if cards else ""

    share = 100 * P[0]["messages"] / s["total"]
    shares = [round(share), 100 - round(share)]
    donut = ('<svg class="donut" viewBox="0 0 42 42" aria-hidden="true">'
             f'<circle r="16" cx="21" cy="21" pathLength="100" stroke="var(--a)" stroke-dasharray="{max(share - 1.5, 0):.1f} 100"/>'
             f'<circle r="16" cx="21" cy="21" pathLength="100" stroke="var(--b)" stroke-dasharray="{max(98.5 - share, 0):.1f} 100" stroke-dashoffset="{-share:.1f}"/></svg>')
    starts = [P[0]["starts_pct"], 100 - P[0]["starts_pct"]]
    talk = [card("mint", "Messages", two(big(f"{p['messages']:,}") for p in P)),
            card("lilac", "Share of voice", f'<div class="share">{donut}<div>' + "".join(f"<p>{big(f'{x}%')} {w}</p>" for x, w in zip(shares, who)) + "</div></div>"),
            card("butter", "Words typed", two(big(f"{p['words']:,}", f"{p['words_per_message']:g} per message") for p in P)),
            card("rose", "Who starts the conversation", "".join(
                f'<div class="bar"><span>{esc(n)}</span><span class="track"><i class="f{c}" style="width:{x}%"></i></span><b>{x}%</b></div>'
                for c, n, x in zip("ab", people, starts)))]

    hours = [sum(row[h] for row in s["clock"]) for h in range(24)]
    top = max(hours) or 1
    bars = "".join(f'<i class="{"late" if h < 5 else ""}" style="height:{max(100 * n / top, 2):.0f}%" data-t="{h:02}:00: {n:,} messages"></i>' for h, n in enumerate(hours))
    quiet = s["longest_silence"]
    rhythm = [card("lilac", "Median reply time", two(wait(p["median_reply_min"]) for p in P)),
              card("peach", "Record day", big(f"{s['busiest_day']['messages']:,}", f"messages on {day(s['busiest_day']['date'])}")),
              card("mint", "Streak", big(s["streak"]["days"], "days") + f"<small class=\"under\">In a row, ending {day(s['streak']['end'])}.</small>", quiet["days"] < 1)]
    if quiet["days"] >= 1:
        rhythm.append(card("rose", "Longest silence", big(quiet["days"], "days" if quiet["days"] > 1 else "day") + f"<small class=\"under\">From {day(quiet['start'])}. {esc(quiet['broken_by'])} wrote first.</small>", False))
    rhythm.append(card("butter", "By hour", f'<div class="hours">{bars}</div><div class="ends"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>'
                       "<small>Midnight to 5am stands out in the strongest colour.</small>"))

    words = []
    if any(p.get("top_words") for p in P):
        words.append(card("mint", "Most used words", two("".join(f"<p>{esc(w)}</p>" for w, _ in (p.get("top_words") or [])[:3]) or "<p>–</p>" for p in P)))
    if any(p["emojis"] for p in P):
        words.append(card("butter", "Most used emojis", two("".join(f'<p class="emo">{esc(e)}</p>' for e, _ in p["emojis"][:3]) or "<p>none</p>" for p in P)))

    code = dict(zip(people, "ab"))
    first = "".join(f'<div class="m {code.get(m["who"], "b")}">{esc(m["text"][:160])}</div>' for m in msgs[:4])
    small = [card("plain", f'How it started, {day(s["first"])}', f'<div class="chat">{first}</div>')]
    if s["first_love"]:
        small.append(card("rose", "Messages that say “love you”", two(big(f"{p['love']:,}") for p in P)
                          + f"<small>{esc(s['first_love']['who'])} typed it first, on {day(s['first_love']['date'])}.</small>"))
    for tint, label, key, least in (("lilac", "Messages with an apology", "sorry", 5), ("mint", "Questions asked", "questions", 20), ("butter", "Laughs typed", "laughs", 10 ** 9 if serious else 10)):
        if sum(p[key] for p in P) >= least:
            small.append(card(tint, label, two(big(f"{p[key]:,}") for p in P)))
    if max(p["longest_run"] for p in P) >= 6:
        small.append(card("peach", "Most messages in a row, no reply", two(big(p["longest_run"]) for p in P)))
    halves = []
    night = max(people, key=lambda n: s["people"][n]["night_pct"])
    if s["people"][night]["night_pct"] >= 3:
        halves.append(("lilac", "Night shift", big(f"{s['people'][night]['night_pct']:g}%", f"of {esc(night)}’s messages come between midnight and 5am")))
    if s["longest_laugh"] and not serious:
        halves.append(("butter", "Longest laugh", big(s["longest_laugh"]["len"], f"letters, by {esc(s['longest_laugh']['who'])}")))
    essay = max(people, key=lambda n: (s["people"][n]["longest_message"] or {"words": 0})["words"])
    longest = s["people"][essay]["longest_message"] or {"words": 0}
    if longest["words"] >= 60:
        halves.append(("peach", "Longest message", big(f"{longest['words']:,}", f"words, by {esc(essay)}, {day(str(msgs[longest['id'] - 1]['t'].date()))}")))
    small += [card(t, l, b, k == len(halves) - 1 and len(halves) % 2 == 1) for k, (t, l, b) in enumerate(halves)]
    return (f'<h2>Your years, day by day</h2><p class="sub">One square per day. The brighter, the more you talked.</p>{calendar(s)}'
            + group("Who talks, who starts", talk) + group("Your rhythm", rhythm) + group("Your words", words) + group("The telling details", small))


def table(s, people):
    skip = {"reply_by_year", "emojis", "signature_words", "top_words", "opens_or_ends_with", "longest_message"}
    P = [s["people"][p] for p in people]
    rows = "".join(f"<tr><td>{k.replace('_', ' ')}</td>" + "".join(f"<td>{'' if p[k] is None else format(p[k], ',')}</td>" for p in P) + "</tr>" for k in P[0] if k not in skip)
    yr = collections.defaultdict(collections.Counter)
    for m, c in s["months"].items():
        yr[m[:4]].update(c)
    rows += "".join(f"<tr><td>messages in {y}</td>" + "".join(f"<td>{c[p]:,}</td>" for p in people) + "</tr>" for y, c in yr.items())
    return f'<details><summary>All the numbers</summary><div class="scroll"><table><tr><th></th>{"".join(f"<th>{esc(p)}</th>" for p in people)}</tr>{rows}</table></div></details>'


# ---------------------------------------------------------------- report text

def inline(s):
    s = esc(re.sub(CITE, "", s))
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<em>\1</em>", s)


def bubbles(block, msgs, people):
    out, prev = [], None
    for l in filter(None, map(str.strip, block.split("\n"))):
        m = msgs[int(re.search(r"\d+", l)[0]) - 1]
        c = "a" if m["who"] == people[0] else "b"
        if (m["who"], m["t"].date()) != prev:
            out.append(f'<div class="w {c}">{esc(m["who"])}, {m["t"].day} {m["t"]:%b %Y, %H:%M}</div>')
        prev = (m["who"], m["t"].date())
        text = m["text"] if len(m["text"]) <= 420 else m["text"][:400].rsplit(" ", 1)[0] + " […]"
        out.append(f'<div class="m {c}">{esc(text)}</div>')
    return f'<div class="chat">{"".join(out)}</div>'


def line_kind(l):
    return "li" if re.match(r"[-*] ", l) else "ol" if re.match(r"\d+[.)] ", l) else "q" if l.startswith(">") else "p"


def render(body, key, ctx):
    msgs, people, charts, used = ctx
    out = []
    for piece in re.split(r"(```chat\n.*?```|^\[\[chart:.*?\]\]$)", body, flags=re.S | re.M):
        if piece.startswith("```chat"):
            out.append(bubbles(piece[8:-3], msgs, people))
            continue
        m = re.match(r"\[\[chart:(\w+)(?:\s*\|\s*(.*?))?\]\]", piece, re.S)
        if m:
            if m[1] not in used:
                used.add(m[1])
                out.append(charts.draw(m[1], m[2] or ""))
            continue
        for block in re.split(r"\n\s*\n", piece.strip()):
            lines, k = block.strip().split("\n"), 0
            while k < len(lines):
                kind = line_kind(lines[k])
                run = [lines[k]]
                k += 1
                while k < len(lines) and kind == line_kind(lines[k]):
                    run.append(lines[k])
                    k += 1
                if kind == "li":
                    out.append(bullets([r[2:].strip() for r in run], key))
                elif kind == "ol":
                    out.append('<ol class="loop">' + "".join(f"<li>{inline(re.sub(r'^\d+[.)] ', '', r))}</li>" for r in run) + "</ol>")
                elif kind == "q":
                    out.append(f'<div class="serious"><p>{inline(" ".join(r.lstrip("> ") for r in run))}</p></div>')
                elif "".join(run).strip():
                    out.append(f"<p>{inline(' '.join(run))}</p>")
    return "".join(out)


def bullets(items, key):
    if key == "stars":
        out = []
        for i in items:
            m = re.match(r"(\d)(?:\.5)?/5\s*(.*)", i)
            n = min(5, int(m[1])) if m else 0
            out.append(f'<li><span class="rate" role="img" aria-label="{n} out of 5">{"★" * n}{"☆" * (5 - n)}</span>{inline(m[2])}</li>' if m else f"<li>{inline(i)}</li>")
        return f'<ul class="stars">{"".join(out)}</ul>'
    cls = {"leaderboard": "board", "glossary": "gloss"}.get(key, "")
    return f'<ul class="{cls}">' + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>"


def cover(path):
    """The photo, shrunk and stripped of its location data, as a data URI."""
    src = pathlib.Path(path).expanduser()
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / "cover.jpg"
        if shutil.which("sips"):
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "75", "-Z", "1200", str(src), "--out", str(out)], check=True, capture_output=True)
        elif shutil.which("magick"):
            subprocess.run(["magick", str(src), "-auto-orient", "-resize", "1200x1200>", "-strip", "-quality", "75", str(out)], check=True, capture_output=True)
        else:
            raise SystemExit("no image tool found (sips or magick); build without a cover photo")
        data = strip_exif(out.read_bytes())
    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


def strip_exif(b):
    out, i = bytearray(b[:2]), 2
    while i + 4 <= len(b) and b[i] == 0xFF and b[i + 1] != 0xDA:
        n = int.from_bytes(b[i + 2:i + 4], "big") + 2
        if b[i + 1] not in (0xE1, 0xED, 0xFE):             # EXIF/XMP, IPTC, comments
            out += b[i:i + n]
        i += n
    return bytes(out + b[i:])


def build(run, local):
    setup = json.loads((run / "setup.json").read_text())
    stats = json.loads((run / "stats.json").read_text())
    mood = json.loads((run / "mood.json").read_text()) if (run / "mood.json").exists() else []
    msgs, _ = load(run)
    people = list(stats["people"])[:2]
    if setup.get("me") in people:                          # the reader's own bubbles sit on the right
        people.sort(key=lambda p: p != setup["me"])
    title, opening, secs = sections((run / "report.md").read_text())
    charts, used = Charts(stats, mood, people), set()
    ctx = (msgs, people, charts, used)
    body = [f'<div class="text open">{render(opening, "open", ctx)}</div>']
    for key, head, text, icon in secs:
        if key == "closer":
            rest = [c for c in CHARTS if c not in used]
            left = "".join(charts.draw(c) for c in rest)
            used.update(rest)
            if left:
                body.append(f'<section class="text"><h2>The Rest of the Evidence</h2>{left}</section>')
        h2 = f'<h2>{f"<span class=icon>{esc(icon)}</span>" if icon else ""}{inline(head)}</h2>'
        body.append(f'<section class="s-{key}"><div class="text">{h2}{render(text, key, ctx)}</div></section>')
    a, b = people
    pic = f'<img alt="" src="{cover(setup["cover"])}">' if setup.get("cover") else ""
    name = setup.get("title") or f"{a} and {b}"
    fonts = "" if local else '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:ital,wght@0,400..700;1,400..700&family=EB+Garamond:wght@500..700&display=swap">'
    css = (pathlib.Path(__file__).resolve().parent.parent / "assets" / "page.css").read_text()
    lang = setup.get("language_code") or "en"
    page = f"""<!DOCTYPE html>
<html lang="{esc(lang)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(name)}</title>
<meta name="claude:search" content="A long, funny and honest written report about a private chat between two people, with charts of who texts more, when they talk and how it changed, a calendar of every day, and quoted messages shown as chat bubbles. Also called a chat report, chat wrapped or relationship report.">
{fonts}<style>
{css}</style></head><body>
<header><div class="wide"><div class="top{' pic' if pic else ''}"><div><h1>{inline(title)}</h1><p class="by">{esc(name)}. Read in full by {PERSONA}, an AI with opinions.</p></div>{pic}</div></div></header>
<div class="stats"><div class="text">{numbers(stats, people, msgs, bool(setup.get("serious_mode")))}</div></div>
<main>{"".join(body)}<div class="text">{table(stats, people)}</div></main>
<footer><div class="text">Quotes and counts come straight from the chat. The opinions are an AI’s, formed from texts alone, and it can be wrong.</div></footer>
<div id="tip" role="status"></div>
<script>{{
const tip=document.getElementById('tip');
const show=e=>{{const t=e.target.closest?.('[data-t]');if(!t){{tip.style.display='none';return}}
tip.textContent=t.dataset.t;tip.style.display='block';const w=tip.offsetWidth,h=tip.offsetHeight;
tip.style.left=Math.max(6,Math.min(innerWidth-w-6,e.clientX-w/2))+'px';tip.style.top=(e.clientY-h-14<4?e.clientY+18:e.clientY-h-14)+'px'}};
document.addEventListener('pointermove',show);document.addEventListener('pointerdown',show);
document.addEventListener('scroll',()=>tip.style.display='none',{{passive:true}});
}}</script></body></html>"""
    assert not re.search(r"\[\[chart|```", page), "leftover markers in the page"
    (run / "index.html").write_text(page)
    print((run / "index.html").resolve(), f"{len(page) // 1024} KB")


def day(s):
    d = dt.date.fromisoformat(s)
    return f"{d.day} {d:%b %Y}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "build"]); ap.add_argument("run"); ap.add_argument("--local", action="store_true")
    o = ap.parse_args()
    run = pathlib.Path(o.run).expanduser()
    if not check(run) and o.cmd == "build":
        sys.exit("fix the problems above first")
    if o.cmd == "build":
        build(run, o.local)
    else:
        sys.exit(0)
