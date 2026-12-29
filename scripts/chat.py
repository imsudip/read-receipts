#!/usr/bin/env python3
"""Everything about a chat that code can do exactly: parse, count, split, verify.

  chat.py inspect  <export> [--platform whatsapp|telegram|instagram]
  chat.py prepare  <run-dir>          reads setup.json, writes work/ and stats.json
  chat.py collect  <run-dir>          checks the readers' notes, writes work/dossier-*.md
  chat.py show     <run-dir> ID [ID]  prints real messages around the given ids
  chat.py phrase   <run-dir> TEXT     how often each person says it, by year, and what comes back
  chat.py evidence <run-dir>          real messages behind every id cited in report.md
  chat.py clean    <run-dir>          deletes work/ (the copy of the raw chat)

Python standard library only. Nothing here touches the network.
"""
import argparse, collections, datetime as dt, json, pathlib, re, shutil, statistics, zipfile

# ---------------------------------------------------------------- parsing

HEAD = re.compile(
    r"^\[?(\d{1,4})[/.\-](\d{1,2})[/.\-](\d{1,4}),?\s+(\d{1,2})[:.](\d{2})(?:[:.](\d{2}))?"
    r"\s?([AaPp]\.?\s?[Mm]\.?)?(?:\]\s*|\s+-\s+)(.*)$")
INVISIBLE = re.compile("[\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
MEDIA = [(re.compile(p, re.I), m) for p, m in [
    (r"<Media omitted>", "[media]"), (r"\b(?:image|photo) omitted", "[image]"),
    (r"\bvideo note omitted", "[video note]"), (r"\bvideo omitted", "[video]"),
    (r"\b(?:audio|voice message) omitted", "[voice note]"), (r"\bsticker omitted", "[sticker]"),
    (r"\bGIF omitted", "[gif]"), (r"\bdocument omitted", "[document]"),
    (r"\bContact card omitted", "[contact]"), (r"<attached: [^>]*>", "[attachment]"),
    (r"^\S+\.(?:jpe?g|png|webp|gif|mp4|opus|mp3|m4a|pdf|vcf) \(file attached\)", "[attachment]")]]
MARKER = re.compile(r"\[(?:media|image|video note|video|voice note|sticker|gif|document|contact|attachment|call)\]")
CALL = re.compile(r"^(?:(?:missed|silenced) )?(?:group )?(?:voice|video) call\b", re.I)
DELETED = re.compile(r"^(this message was deleted|you deleted this message|null)\.?$", re.I)
SYSTEM = re.compile(
    r"messages and calls are end-to-end encrypted|security code (with .* )?changed|changed their phone number"
    r"|disappearing messages|is a contact\.?$|you (un)?blocked this contact|created (this )?group"
    r"|changed the (group name|subject|group description)|changed this group'?s icon|now an admin"
    r"|joined using this group'?s invite link|pinned a message|this chat is with a business|turned (on|off) advanced chat privacy", re.I)


def read_export(path):
    """[(member name, text)] for a .txt, .json or .zip export."""
    path = pathlib.Path(path).expanduser()
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in (".txt", ".json", ".html"))
        return [(p.name, p.read_text(encoding="utf-8-sig", errors="replace")) for p in files]
    if zipfile.is_zipfile(path):
        out = []
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if i.filename.lower().endswith((".txt", ".json")) and "__MACOSX" not in i.filename:
                    if i.file_size > 400_000_000:
                        raise SystemExit("that export is implausibly large; stopping")
                    out.append((i.filename, z.read(i).decode("utf-8-sig", "replace")))
        return out
    return [(path.name, path.read_text(encoding="utf-8-sig", errors="replace"))]


def day_order(rows):
    """One export uses one locale. Decide day-first or month-first from the whole file."""
    short = [r for r in rows if len(r[0]) < 3]
    if not short:
        return "ymd", False
    if any(int(r[0]) > 12 for r in short):
        return "dmy", False
    if any(int(r[1]) > 12 for r in short):
        return "mdy", False

    def backwards(order):
        n, prev = 0, None
        for a, b, c, *_ in short:
            d, m = (a, b) if order == "dmy" else (b, a)
            key = (int(c) % 100, int(m), int(d))
            n += bool(prev and key < prev)
            prev = key
        return n
    x, y = backwards("dmy"), backwards("mdy")
    return ("mdy" if y < x else "dmy"), x == y


def whatsapp(text):
    rows = []
    for line in text.split("\n"):
        line = INVISIBLE.sub("", line).replace("\u202f", " ").replace("\u00a0", " ").rstrip("\r")
        m = HEAD.match(line)
        if m:
            rows.append(list(m.groups()))
        elif rows:
            rows[-1][-1] += "\n" + line
    order, unsure = day_order(rows)
    out = []
    for a, b, c, h, mi, s, ap, rest in rows:
        y, mo, d = (a, b, c) if order == "ymd" else (c, a, b) if order == "mdy" else (c, b, a)
        if len(a) == 4:
            y, mo, d = a, b, c
        hour = int(h)
        if ap:
            hour = hour % 12 + (12 if ap[0] in "Pp" else 0)
        try:
            when = dt.datetime(int(y) % 100 + 2000, int(mo), int(d), hour, int(mi), int(s or 0))
        except ValueError:
            continue
        who, sep, body = rest.partition(": ")
        if not sep:
            if rest.endswith(":"):
                who, body = rest[:-1], ""
            else:
                continue                                   # a notice with no sender
        out.append((when, re.sub(r"\s+", " ", re.sub(r"^~\s*", "", who)).strip(), body))
    return out, unsure


def telegram(text):
    data, out = json.loads(text), []
    for m in data.get("messages", []):
        if m.get("type") != "message":
            continue
        t = m.get("text", "")
        if isinstance(t, list):
            t = "".join(p if isinstance(p, str) else p.get("text", "") for p in t)
        kind = {"sticker": "[sticker]", "voice_message": "[voice note]", "video_message": "[video note]",
                "animation": "[gif]", "video_file": "[video]", "audio_file": "[media]"}.get(m.get("media_type"))
        kind = kind or ("[image]" if m.get("photo") else "[attachment]" if m.get("file") else "")
        out.append((dt.datetime.fromisoformat(m["date"]).replace(tzinfo=None), m.get("from") or "Deleted account",
                    " ".join(x for x in (kind, t) if x)))
    return out, False


def instagram(texts):
    def fix(s):                                            # Meta writes UTF-8 as if it were Latin-1
        try:
            return s.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            return s
    out = []
    for text in texts:
        for m in json.loads(text).get("messages", []):
            t = fix(m.get("content", ""))
            if re.match(r"^(Liked a message|Reacted .* to your message)", t):
                continue
            kind = next((k for f, k in (("photos", "[image]"), ("videos", "[video]"), ("audio_files", "[voice note]"),
                                        ("sticker", "[sticker]"), ("gifs", "[gif]"), ("share", "[attachment]")) if m.get(f)), "")
            out.append((dt.datetime.fromtimestamp(m["timestamp_ms"] / 1000), fix(m.get("sender_name", "?")),
                        " ".join(x for x in (kind, t) if x)))
    return sorted(out, key=lambda r: r[0]), False


def parse(path, platform=None):
    files = read_export(path)
    if not files:
        raise SystemExit("no chat text found in that file")
    js = [f for f in files if f[0].lower().endswith(".json")]
    if not platform or platform == "auto":
        platform = "whatsapp" if not js else "instagram" if '"timestamp_ms"' in js[0][1] else "telegram"
    if platform == "whatsapp":
        texts = [f for f in files if f[0].lower().endswith(".txt")] or files
        raw, unsure = max((whatsapp(t) for _, t in texts), key=lambda r: len(r[0]))
    elif platform == "telegram":
        raw, unsure = telegram(js[0][1])
    elif platform == "instagram":
        raw, unsure = instagram([t for _, t in js if '"timestamp_ms"' in t])
    else:
        raise SystemExit(f"unsupported platform: {platform}")

    msgs, dropped = [], collections.Counter()
    for when, who, text in raw:
        text = re.sub(r"\s*<This message was edited>", "", text).strip()
        if SYSTEM.search(text) and len(text) < 400:
            dropped["notices"] += 1
            continue
        if DELETED.match(text):
            dropped["deleted"] += 1
            continue
        for pat, mark in MEDIA:
            text = pat.sub(mark, text)
        if CALL.match(text):
            text = "[call] " + text
        if not text:
            dropped["empty"] += 1
            continue
        msgs.append(dict(t=when, who=who, text=text))
    if not msgs:
        raise SystemExit("nothing parsed: is this an exported chat (WhatsApp .zip/.txt, Telegram or Instagram JSON)?")
    return msgs, dict(platform=platform, date_order_unsure=unsure, dropped=dict(dropped))


# ---------------------------------------------------------------- transcript and chunks

# Smaller chunks = closer reading, more readers. Sizes are estimated tokens per reader.
DEPTH = {"quick": 45_000, "standard": 24_000, "deep": 12_000}
NOTES = {"quick": "14-20", "standard": "12-16", "deep": "9-13"}
PAGE = 15_000                                              # stays under the Read tool's per-call limit
LONG = 1200
OVERLAP = 60                                               # messages shown from each neighbouring part


def tokens(s):
    ascii_ = sum(c < "\x80" for c in s)
    return int(ascii_ * 0.42 + (len(s) - ascii_) * 1.1) + 1


def codes(names):
    """A short unique letter code per person, used in ids: R1042 is message 1042, sent by R."""
    out, used = {}, set()
    for n in names:
        letters = [c.upper() for c in n if c.isascii() and c.isalpha()] + list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        c = next((x for x in letters if x not in used), None)
        if c is None:
            c = "Z" + "abcdefghijklmnopqrstuvwxyz"[len(used) % 26]
        out[n] = c
        used.add(c)
    return out


def line(m, code, n):
    text = m["text"] if len(m["text"]) <= LONG else m["text"][:LONG] + " [... long message cut]"
    return f"{code[m['who']]}{n} " + text.replace("\n", " / ")


def split(msgs, code, target):
    """Chunks of (first, last) message numbers, cut at a quiet gap where one is near."""
    out, start, size, prev = [], 1, 0, None
    for i, m in enumerate(msgs, 1):
        size += tokens(line(m, code, i)) + 1
        if prev is None or (m["t"] - prev).total_seconds() >= 300:
            size += 5                                      # the clock and date lines transcript() adds
        prev = m["t"]
        if i == len(msgs):
            break
        gap = (msgs[i]["t"] - m["t"]).total_seconds()
        if size > target * 1.12 or (size > target * 0.85 and gap >= 4 * 3600):
            out.append((start, i))
            start, size = i + 1, 0
    if out and size < target * 0.2:                        # do not leave a sliver at the end
        start = out.pop()[0]
    return out + [(start, len(msgs))]


def transcript(msgs, code, a, b):
    lines, day, last = [], None, None
    for i in range(a, b + 1):
        m = msgs[i - 1]
        if m["t"].date() != day:
            day, last = m["t"].date(), None
            lines.append(f"== {day:%a %Y-%m-%d} ==")
        if last is None or (m["t"] - last).total_seconds() >= 300:
            lines.append(f"-- {m['t']:%H:%M}")
        last = m["t"]
        lines.append(line(m, code, i))
    return lines


# ---------------------------------------------------------------- counting

M = "\u0300-\u036f\u064b-\u065f\u0900-\u0903\u093a-\u094f\u0981-\u0983\u09bc-\u09cd\u0a01-\u0a03\u0a3c-\u0a4d\u0abc-\u0acd\u0b3c-\u0b4d\u0bbe-\u0bcd\u0c3e-\u0c4d\u0cbe-\u0ccd\u0d3e-\u0d4d"
WORD = re.compile(rf"[^\W\d_](?:[^\W\d_]|[{M}'’])*")
LAUGH = re.compile(r"^(?:(?:ha){2,}h?|(?:he){2,}h?|(?:hi){3,}|(?:ja){2,}|(?:ah){2,}a?|a?ha(?:ha)+\w*|lo+l|lmf?ao+|rofl|k{4,}|ח{2,}|ه{3,}|ㅋ{2,}|w{3,}|5{3,})$", re.I)
LAUGH_EMOJI = "😂🤣😹😆"
EMOJI = re.compile("[\U0001F300-\U0001F3FA\U0001F400-\U0001FAFF\u2600-\u27bf\u2b50\u2764]")
LOVE = re.compile(r"\b(?:love|luv) (?:you|u|ya)\b|\bily(?:sm)?\b|\bte (?:quiero|amo)\b|\bje t.aime\b|\bich liebe dich\b|\bti amo\b|\bti voglio bene\b|\bte amo\b|\bpyaa?r kart[aie]\b|प्यार करत|אוהב(?:ת)? אות(?:ך|ך)|أحبك|사랑해|愛してる|我爱你", re.I)
SORRY = re.compile(r"\b(?:sorry|sry|soz|my bad|apologi[sz]e|maaf|perd[oó]n|lo siento|d[ée]sol[ée]e?|tut mir leid|desculpa?|scusa|mi dispiace)\b|माफ|סליחה|آسف|미안|对不起|ごめん", re.I)
THANKS = re.compile(r"\b(?:thanks?|thank you|thx|tysm|ty|shukriya|dhanyavaad|gracias|merci|danke|obrigad[oa]|grazie)\b|धन्यवाद|شكرا|תודה", re.I)
LINK = re.compile(r"https?://\S+")
STOP = set("""a an the and or but if so to of in on at for with from by as into out up down over off about than then too very just only also
is are was were be been being am do does did done dont don't didn't doesn't can can't cant will won't wont would should could have has had having get got getting go going gone come came
i im i'm i’m me my mine you u ur your yours he she it its it's it’s we us our they them their him her his this that these those there here what when where who why how which
not no nah yes yeah yea yep yup ok okay kk k hmm hm mm oh ah uh um lol like really much more some any all one two now still well see know think want let lets let's say said tell told make even back good gonna wanna gotta because cause cuz coz tho though thats that's that’s don’t can’t i'll i’ll i've i’ve you're you’re he's she's they're we're didn’t there's what's whats isn't wasn't r n b d s m t re ve ll pm
hai hain h he ho hu hun hoon tha thi the ka ki ke ko se me mein mai main mei nahi nahin nhi ni na kya kyu kyun kaise kab kaha kahan toh bhi kar karo karna kr kro krna kiya aur or ye yeh wo woh voh tu tum tera teri tere mera meri mere mujhe tujhe tumhe hum ab abhi haan han ha acha accha achha raha rahi rahe gaya gayi gaye hi koi kuch sab phir fir par pe ek matlab hota hoti wala wali jo jab tab agar lekin bas bohot bahut liye sath aaj kal
el la los las un una y o que de en es por con para lo se te mi tu su al del ya muy pero como le les des du et ou est dans pas je il elle nous vous ce ça der die das ein eine und ist nicht ich du er sie wir mit auf für os as um uma em não eu il gli che di per non sono
है हैं का की के को से में नहीं क्या तो भी और ये यह वो वह मैं तुम तू हूँ था थी थे हो कर रहा रही कुछ अब ही पर एक media image video sticker gif document voice note attachment call http https www com edited""".split())


def count(msgs, names):
    P = {n: collections.Counter() for n in names}
    replies, replies_year = collections.defaultdict(list), collections.defaultdict(list)
    vocab, edges, emoji = ({n: collections.Counter() for n in names} for _ in range(3))
    days, months, clock = collections.Counter(), {}, [[0] * 24 for _ in range(7)]
    longest, laugh = {}, dict(len=0)
    first_love = None
    prev, run, conversations, silences = None, 0, 0, 0
    for i, m in enumerate(msgs, 1):
        who, text, t, c = m["who"], m["text"], m["t"], P[m["who"]]
        plain = LINK.sub("", MARKER.sub("", text))
        words = WORD.findall(plain)
        c["messages"] += 1
        c["words"] += len(plain.split())
        c["media"] += bool(MARKER.search(text)) and "[call]" not in text
        c["voice"] += "[voice note]" in text
        c["calls"] += text.startswith("[call]")
        c["questions"] += bool(re.search(r"[?？؟]", plain))
        c["sorry"] += bool(SORRY.search(plain))
        c["thanks"] += bool(THANKS.search(plain))
        c["night"] += t.hour < 5
        if LOVE.search(plain):
            c["love"] += 1
            first_love = first_love or dict(id=i, who=who, date=str(t.date()))
        for w in words:
            lw = w.lower()
            if LAUGH.match(lw):
                c["laughs"] += 1
                if len(lw) > laugh["len"] and len(lw) < 80:
                    laugh = dict(len=len(lw), id=i, who=who, text=w)
            elif len(lw) > 2 and lw not in STOP:
                vocab[who][lw] += 1
        c["laughs"] += sum(plain.count(e) for e in LAUGH_EMOJI)
        for e in EMOJI.findall(plain):
            if e not in "♀♂✔✖":
                emoji[who][e + ("\ufe0f" if ord(e) < 0x1F000 else "")] += 1
        for w in {words[0].lower(), words[-1].lower()} if words and len(words) <= 12 else ():
            if len(w) > 2 and w not in STOP and not LAUGH.match(w):
                edges[who][w] += 1
        if len(plain) > longest.get(who, (0, 0))[0]:
            longest[who] = (len(plain), i, len(plain.split()))
        run = run + 1 if prev and prev["who"] == who else 1
        c["longest_run"] = max(c["longest_run"], run)
        gap = (t - prev["t"]).total_seconds() if prev else None
        if gap is None or gap >= 4 * 3600:
            conversations += 1
            c["starts"] += 1
        if gap and gap >= 24 * 3600:
            silences += 1
            c["breaks_silence"] += 1
        if prev and prev["who"] != who and 0 <= gap <= 12 * 3600:
            replies[who].append(gap / 60)
            replies_year[(who, t.year)].append(gap / 60)
        if prev and prev["who"] == who and gap >= 3600:
            c["double_texts"] += 1                         # wrote again after an hour with no answer
        days[t.date()] += 1
        months.setdefault(f"{t:%Y-%m}", collections.Counter())[who] += 1
        clock[t.weekday()][t.hour] += 1
        prev = m

    every = sorted(days)
    best, cur, end = 1, 1, every[0]
    quiet = dict(days=0)
    for a, b in zip(every, every[1:]):
        cur = cur + 1 if (b - a).days == 1 else 1
        if cur > best:
            best, end = cur, b
        if (b - a).days - 1 > quiet["days"]:
            quiet = dict(days=(b - a).days - 1, start=str(a), end=str(b))
    if quiet["days"]:
        i = next(k for k, m in enumerate(msgs, 1) if str(m["t"].date()) == quiet["end"])
        quiet.update(broken_by=msgs[i - 1]["who"], id=i)

    med = lambda v: round(statistics.median(v), 1) if len(v) >= 5 else None
    first_day, last_day = every[0], every[-1]
    span = []
    y, mo = first_day.year, first_day.month
    while (y, mo) <= (last_day.year, last_day.month):      # include months with no messages at all
        span.append(f"{y}-{mo:02}")
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    total_vocab = sum(vocab.values(), collections.Counter())
    name_words = {w.lower() for n in names for w in WORD.findall(n)}
    people = {}
    for n in names:
        c = P[n]
        sig = [(w, k) for w, k in vocab[n].most_common(400) if k >= 5 and k / total_vocab[w] >= 0.75 and w not in name_words]
        sig.sort(key=lambda x: -(x[1] ** 2) / total_vocab[x[0]])
        people[n] = dict(
            {k: c[k] for k in ("messages", "words", "media", "voice", "calls", "questions", "sorry", "thanks", "love", "laughs",
                               "starts", "breaks_silence", "double_texts", "longest_run")},
            share_pct=round(100 * c["messages"] / len(msgs), 1),
            words_per_message=round(c["words"] / max(c["messages"], 1), 1),
            night_pct=round(100 * c["night"] / max(c["messages"], 1), 1),
            starts_pct=round(100 * c["starts"] / conversations),
            median_reply_min=med(replies[n]),
            reply_by_year={str(y): med(replies_year[(n, y)]) for y in range(first_day.year, last_day.year + 1) if med(replies_year[(n, y)]) is not None},
            emojis=[list(x) for x in emoji[n].most_common(6)],
            signature_words=[list(x) for x in sig[:6]],
            top_words=[list(x) for x in vocab[n].most_common(30) if x[0] not in name_words][:5],
            opens_or_ends_with=[list(x) for x in edges[n].most_common(8)],
            longest_message=dict(id=longest[n][1], words=longest[n][2]) if n in longest else None)
    busy = max(every, key=lambda d: days[d])
    hours = [sum(row[h] for row in clock) for h in range(24)]
    return dict(
        total=len(msgs), first=str(first_day), last=str(last_day), days_span=(last_day - first_day).days + 1,
        days_active=len(every), conversations=conversations, silences_over_a_day=silences, people=people,
        busiest_day=dict(date=str(busy), messages=days[busy]), streak=dict(days=best, end=str(end)), longest_silence=quiet,
        peak_hour=hours.index(max(hours)), first_love=first_love, longest_laugh=laugh if laugh["len"] >= 6 else None,
        top_words=[list(x) for x in total_vocab.most_common(15)],
        months={k: {n: months.get(k, {}).get(n, 0) for n in names} for k in span},
        calendar={str(d): n for d, n in sorted(days.items())}, clock=clock)


# ---------------------------------------------------------------- commands

def merge_hints(names):
    out = []
    for a in names:
        for b in names:
            if a != b and len(a) < len(b) and b.lower().split()[0] == a.lower():
                out.append([a, b])
    return out


def cmd_inspect(o):
    msgs, info = parse(o.path, o.platform)
    c = collections.Counter(m["who"] for m in msgs)
    code = codes([n for n, _ in c.most_common()])
    print(json.dumps(dict(
        info, messages=len(msgs), first=str(msgs[0]["t"].date()), last=str(msgs[-1]["t"].date()),
        participants=[dict(name=n, messages=k, percent=round(100 * k / len(msgs), 1)) for n, k in c.most_common()],
        maybe_same_person=merge_hints(list(c)), too_short=len(msgs) < 50, is_group=len(c) > 2,
        readers={d: len(split(msgs, code, t)) for d, t in DEPTH.items()},
        transcript_tokens_estimate=sum(tokens(line(m, code, i)) + 1 for i, m in enumerate(msgs, 1))),
        ensure_ascii=False, indent=1))


def load(run):
    work = run / "work"
    if not (work / "messages.json").exists():
        raise SystemExit(f"no prepared chat in {run} (run prepare first, or it was already cleaned)")
    msgs = json.loads((work / "messages.json").read_text())
    for m in msgs:
        m["t"] = dt.datetime.fromisoformat(m["t"])
    return msgs, json.loads((work / "index.json").read_text())


def cmd_prepare(o):
    run = pathlib.Path(o.run).expanduser()
    setup = json.loads((run / "setup.json").read_text())
    msgs, info = parse(setup["file"], setup.get("platform"))
    names = setup.get("names") or {}
    unknown = set(names) - {m["who"] for m in msgs}
    if unknown:
        raise SystemExit(f"names in setup.json that are not in the chat: {sorted(unknown)}")
    for m in msgs:
        m["who"] = (names.get(m["who"]) or m["who"]).strip()
    people = [n for n, _ in collections.Counter(m["who"] for m in msgs).most_common()]
    if len(people) < 2:
        raise SystemExit("only one person in this chat; check the names mapping")
    if setup.get("me") and setup["me"] not in people:
        raise SystemExit(f"'me' is {setup['me']!r} but the people are {people}")
    depth = setup.get("depth", "standard")
    code = codes(people)
    work = run / "work"
    if work.exists():
        shutil.rmtree(work)
    (work / "chunks").mkdir(parents=True)
    (work / "notes").mkdir()
    chunks = []
    for k, (a, b) in enumerate(split(msgs, code, DEPTH[depth]), 1):
        lines = transcript(msgs, code, a, b)
        if a > 1:
            lines = ["#### BEFORE YOUR PART (context) ####", *transcript(msgs, code, max(1, a - OVERLAP), a - 1), "", "#### YOUR PART STARTS ####", *lines]
        if b < len(msgs):
            lines += ["", "#### YOUR PART ENDS. AFTER YOUR PART (context) ####", *transcript(msgs, code, b + 1, min(len(msgs), b + OVERLAP))]
        total = sum(tokens(l) + 1 for l in lines)
        share = total / -(-total // PAGE)                  # equal pages, so none is a sliver
        pages, page, size = [], [], 0
        for l in lines:
            if size >= share and total - size * (len(pages) + 1) > 50:
                pages.append(page)
                page, size = [], 0
            page.append(l)
            size += tokens(l) + 1
        pages.append(page)
        files = []
        for p, content in enumerate(pages, 1):
            f = work / "chunks" / f"{k:03}-{p}.txt"
            f.write_text("\n".join(content) + "\n")
            files.append(str(f.resolve()))
        chunks.append(dict(n=k, first=a, last=b, start=str(msgs[a - 1]["t"].date()), end=str(msgs[b - 1]["t"].date()),
                           messages=b - a + 1, files=files, notes=str((work / "notes" / f"{k:03}.json").resolve())))
    stats = count(msgs, people)
    (run / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    (work / "messages.json").write_text(json.dumps([dict(m, t=m["t"].isoformat()) for m in msgs], ensure_ascii=False))
    (work / "index.json").write_text(json.dumps(dict(code=code, chunks=chunks), ensure_ascii=False, indent=1))
    covered = sum(c["messages"] for c in chunks)
    assert covered == len(msgs), "chunking lost messages"
    brief(run, setup, code, depth)
    print(f"{len(msgs)} messages, all of them in {len(chunks)} parts. Codes: {code}. Depth: {depth}.")
    print("Reader brief:", (work / "reader.md").resolve())
    for c in chunks:
        print(f"part {c['n']:03}: {c['start']} to {c['end']}, {c['messages']} messages, {len(c['files'])} file(s)")


def brief(run, setup, code, depth):
    """One filled-in instruction file that every reader shares, so each spawn prompt stays two lines long."""
    ref = pathlib.Path(__file__).resolve().parent.parent / "references"
    kind = setup.get("relationship", "other")
    guides = dict(re.findall(r"^## (\w+)\n(.*?)(?=^## |\Z)", (ref / "relationships.md").read_text(), re.M | re.S))
    if kind not in guides:
        raise SystemExit(f"relationship must be one of {sorted(guides)}")
    text = (ref / "reader.md").read_text()
    for k, v in {
        "PEOPLE": "\n".join(f"- {c} = {n}" + (" (the person who asked for this report)" if n == setup.get("me") else "") for n, c in code.items()),
        "RELATIONSHIP": guides[kind].strip(), "CONTEXT": setup.get("context") or "(nothing extra)",
        "QUESTION": setup.get("question") or "(nothing specific)", "COUNT": NOTES[depth],
        "NAMES": ", ".join(json.dumps(n, ensure_ascii=False) for n in code)}.items():
        text = text.replace("{{" + k + "}}", v)
    (run / "work" / "reader.md").write_text(text)


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace(" / ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def number(x):
    m = re.search(r"\d+", str(x or ""))
    return int(m[0]) if m else 0


KINDS = {"incident", "habit", "contradiction", "dynamic", "lore", "life", "tender", "tension", "repair", "unsaid"}


def cmd_collect(o):
    run = pathlib.Path(o.run).expanduser()
    msgs, idx = load(run)
    code, names = idx["code"], list(idx["code"])
    redo, notes, parts, bits, tally = [], [], [], [], collections.Counter()
    for c in idx["chunks"]:
        f = pathlib.Path(c["notes"])
        if not f.exists():
            redo.append((c["n"], "no notes file"))
            continue
        try:
            raw = f.read_text().strip()
            d = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
            moments = d["moments"]
            assert isinstance(moments, list)
        except (ValueError, KeyError, AssertionError) as e:
            redo.append((c["n"], f"unreadable notes: {e}"))
            continue
        lo, hi = c["first"], c["last"]
        ok = []
        for n in moments:
            if not isinstance(n, dict) or not n.get("note"):
                continue
            i, q = number(n.get("id")), norm(str(n.get("quote") or ""))
            if q and not (lo <= i <= hi and q in norm(msgs[i - 1]["text"])):
                found = next((k for k in range(lo, hi + 1) if q in norm(msgs[k - 1]["text"])), None) if len(q) > 3 else None
                tally["quote moved to its real message" if found else "quote not in the chat, dropped"] += 1
                if found:
                    i = found
                else:
                    q = ""
                    if not lo <= i <= hi:
                        i = 0
            elif q:
                tally["quote exact"] += 1
            ids = [k for k in map(number, n.get("ids") or []) if lo - OVERLAP <= k <= hi + OVERLAP and 1 <= k <= len(msgs)]
            i = i if lo <= i <= hi else next((k for k in ids if lo <= k <= hi), 0)
            if not i:
                tally["note with no real message, dropped"] += 1
                continue
            try:
                strength = min(5, max(1, int(n.get("strength", 3))))
            except (TypeError, ValueError):
                strength = 3
            ok.append(dict(id=i, ids=ids[:6], kind=n["kind"] if n.get("kind") in KINDS else "incident", quote=bool(q),
                           certainty=n.get("certainty") if n.get("certainty") in ("happened", "claimed", "joke") else "claimed",
                           note=str(n["note"]), about=n.get("about") if n.get("about") in names else "both", strength=strength))
        span = hi - lo + 1
        if span >= 200 and not any(n["id"] > hi - span / 4 or any(k > hi - span / 4 for k in n["ids"]) for n in ok):
            redo.append((c["n"], "nothing noted from the last quarter; probably not read to the end"))
        elif span >= 200 and len(ok) < 4:
            redo.append((c["n"], f"only {len(ok)} usable notes"))
        notes += ok
        for b in d.get("bits") or []:
            if isinstance(b, dict) and b.get("phrase") and lo <= number(b.get("id")) <= hi:
                bits.append(dict(phrase=str(b["phrase"]), meaning=str(b.get("meaning", "")), id=number(b["id"])))

        def threads(k):
            return [(str(t["what"]), number(t.get("id"))) for t in d.get(k) or []
                    if isinstance(t, dict) and t.get("what") and max(1, lo - OVERLAP) <= number(t.get("id")) <= min(len(msgs), hi + OVERLAP)]

        def score(k):
            try:
                return min(10, max(0, int(d.get(k))))
            except (TypeError, ValueError):
                return None
        parts.append(dict(n=c["n"], start=c["start"], end=c["end"], messages=c["messages"], warmth=score("warmth"), tension=score("tension"),
                          summary=str(d.get("summary", "")), came_in=threads("carried_in"), left_open=threads("open_at_end"), people=d.get("people") if isinstance(d.get("people"), dict) else {},
                          metaphors=[str(x) for x in d.get("metaphors") or []][:2]))
    notes.sort(key=lambda n: n["id"])
    print(f"{len(parts)} of {len(idx['chunks'])} parts read; {len(notes)} notes. Quotes: {dict(tally)}")
    if redo:
        print("RUN THESE PARTS AGAIN:")
        for n, why in redo:
            print(f"  part {n:03}: {why}")
    if not parts:
        raise SystemExit(1)
    (run / "mood.json").write_text(json.dumps([{k: p[k] for k in ("start", "end", "messages", "warmth", "tension")} for p in parts], indent=1))

    who = {v: k for k, v in code.items()}
    ref = lambda i: f"{code[msgs[i - 1]['who']]}{i}"

    def show(n):
        m = msgs[n["id"] - 1]
        s = f"- [{m['t']:%Y-%m-%d} | {n['kind']} | {n['certainty']} | {n['strength']}/5 | {n['about']}] {n['note']}"
        extra = [ref(k) for k in n["ids"] if k != n["id"]]
        text = m["text"].replace("\n", " / ")
        s += f" >> {ref(n['id'])}: {text[:280]}{'...' if len(text) > 280 else ''}" if n["quote"] else f" ({ref(n['id'])})"
        return s + (f" (also {', '.join(extra)})" if extra else "")

    # Keep the file a writer can hold in mind: drop the weakest notes first, evenly over time.
    budget, floor = 60_000, 1
    body = {k: [show(n) for n in notes if n["strength"] >= k] for k in range(1, 6)}
    while floor < 5 and sum(tokens(l) for l in body[floor]) > budget:
        floor += 1
    out = ["# How it went, part by part", ""]
    for p in parts:
        out.append(f"- {p['start']} to {p['end']} ({p['messages']} msgs, warmth {p['warmth']}/10, tension {p['tension']}/10): {p['summary']}")
    joins = []
    for p, q in zip(parts, parts[1:] + [None]):
        if p["left_open"] or (q and q["came_in"]):
            joins.append(f"- {p['end']}:")
            joins += [f"  - left open: {what} ({ref(i)})" for what, i in p["left_open"]]
            joins += [f"  - picked up next: {what} ({ref(i)})" for what, i in (q["came_in"] if q else [])]
    if joins:
        out += ["", "# Threads that cross from one part to the next", "",
                "Each part had its own reader, so match these up: a fight and its repair may sit on either side. Follow every open one forward in the notes, and only call it unresolved if nothing later answers it.", "", *joins]
    out += ["", "# How each person behaved, over time", ""]
    step = max(1, len(parts) // 14)
    for n in names[:6]:
        out.append(f"## {n}")
        out += [f"- {p['start'][:7]}: {p['people'][n]}" for p in parts[::step] if p["people"].get(n)]
    group = collections.defaultdict(list)
    for b in bits:
        group[norm(b["phrase"])].append(b)
    out += ["", "# Shared phrases and in-jokes (most recurring first)", ""]
    for g in sorted(group.values(), key=lambda g: -len(g))[:45]:
        out.append(f"- \"{g[0]['phrase']}\" ({len(g)} parts): {g[0]['meaning']} ({', '.join(ref(b['id']) for b in g[:3])})")
    out += ["", "# Images the readers suggested", "", *[f"- {m}" for p in parts for m in p["metaphors"]][:40]]
    out += ["", f"# Notes in date order (strength {floor}+)", "", *body[floor]]
    for old in (run / "work").glob("dossier-*.md"):
        old.unlink()
    page, size, k = [], 0, 1
    files = []
    for l in out + [None]:
        if l is None or size > PAGE:
            f = run / "work" / f"dossier-{k}.md"
            f.write_text("\n".join(page) + "\n")
            files.append(str(f.resolve()))
            page, size, k = [], 0, k + 1
        if l is not None:
            page.append(l)
            size += tokens(l)
    facts(run)
    print("Read these to write the report:", str((run / "work" / "facts.md").resolve()), *files, sep="\n  ")


def facts(run):
    s = json.loads((run / "stats.json").read_text())
    p = s["people"]
    hide = ("reply_by_year", "emojis", "signature_words", "top_words", "opens_or_ends_with", "longest_message")
    rows = [f"| {k.replace('_', ' ')} | " + " | ".join(str(v[k]) for v in p.values()) + " |" for k in next(iter(p.values())) if k not in hide]
    year = collections.defaultdict(collections.Counter)
    for m, c in s["months"].items():
        year[m[:4]].update(c)
    out = ["# Exact numbers, counted by code over every message", "",
           f"Total messages: {s['total']:,}. From {s['first']} to {s['last']}. Active on {s['days_active']:,} of {s['days_span']:,} days.",
           f"Conversations (a new one starts after 4 quiet hours): {s['conversations']:,}. Silences longer than a day: {s['silences_over_a_day']}.",
           f"Busiest day: {s['busiest_day']}. Longest daily streak: {s['streak']}. Longest silence: {s['longest_silence']}.",
           f"Peak hour: {s['peak_hour']}:00. First 'love you': {s['first_love']}. Longest laugh: {s['longest_laugh']}.",
           f"Top words: {s['top_words']}", "",
           "| | " + " | ".join(p) + " |", "|---|" + "---|" * len(p), *rows, "",
           "double texts = wrote again after an hour with no answer. breaks silence = first to write after 24+ quiet hours.",
           "median reply counts only answers within 12 hours. love/sorry/thanks/laughs are keyword counts, so approximate.", ""]
    for n, v in p.items():
        out += [f"{n}: " + "; ".join(f"{k.replace('_', ' ')} {v[k]}" for k in hide)]
    today, last = dt.date.today(), dt.date.fromisoformat(s["last"])
    out += ["", f"This report was asked for on {today}, {(today - last).days} days after the last message."]
    out += ["", "Messages by year: " + "; ".join(f"{y}: {dict(c)}" for y, c in year.items())]
    (run / "work" / "facts.md").write_text("\n".join(out) + "\n")


def around(msgs, code, ids, r):
    keep, out, prev = sorted({j for i in ids for j in range(max(1, i - r), min(len(msgs), i + r) + 1)}), [], None
    for j in keep:
        if prev and j != prev + 1:
            out.append("...")
        m = msgs[j - 1]
        out.append(f"{'>' if j in ids else ' '} {m['t']:%Y-%m-%d %H:%M} {code[m['who']]}{j} {m['who']}: {m['text'][:500]}".replace("\n", " / "))
        prev = j
    return out


def cmd_show(o):
    msgs, idx = load(pathlib.Path(o.run).expanduser())
    ids = [n for n in map(number, o.ids) if 1 <= n <= len(msgs)]
    print("\n".join(around(msgs, idx["code"], ids, o.around)))


def cmd_phrase(o):
    msgs, idx = load(pathlib.Path(o.run).expanduser())
    want = [norm(w) for w in o.text.split("|") if w.strip()]
    hit = re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in want))
    found = [i for i, m in enumerate(msgs, 1) if hit.search(norm(m["text"]))]
    code = idx["code"]
    for n in code:
        mine = [i for i in found if msgs[i - 1]["who"] == n]
        years = collections.Counter(msgs[i - 1]["t"].year for i in mine)
        print(f"{n}: {len(mine)} messages {dict(sorted(years.items()))}")
        if not mine:
            continue
        answers, silent = collections.Counter(), 0
        for i in mine:
            j = next((k for k in range(i + 1, min(len(msgs), i + 12) + 1) if msgs[k - 1]["who"] != n), None)
            if j and (msgs[j - 1]["t"] - msgs[i - 1]["t"]).total_seconds() <= 12 * 3600:
                answers[norm(msgs[j - 1]["text"])[:70]] += 1
            else:
                silent += 1
        print(f"   next reply from the other: {answers.most_common(8)}; no reply within 12 hours: {silent}")
        spread = mine[::max(1, len(mine) // 5)][:6]
        print("   for example:", ", ".join(f"{code[n]}{i} ({msgs[i - 1]['t']:%Y-%m-%d})" for i in spread))


def cmd_evidence(o):
    run = pathlib.Path(o.run).expanduser()
    msgs, idx = load(run)
    letters = "|".join(sorted(idx["code"].values(), key=len, reverse=True))
    out = []
    for sec in re.split(r"(?m)^(?=## )", (run / "report.md").read_text()):
        ids = {int(x) for x in re.findall(rf"\b(?:{letters})(\d+)\b", sec)}
        ids = {i for i in ids if 1 <= i <= len(msgs)}
        if ids:
            out += ["", "# " + sec.strip().split("\n")[0].lstrip("# "), *around(msgs, idx["code"], ids, 6)]
    f = run / "work" / "evidence.md"
    f.write_text("\n".join(out) + "\n")
    print(f.resolve(), f"({tokens(f.read_text())} tokens, about)")


def cmd_clean(o):
    run = pathlib.Path(o.run).expanduser()
    if (run / "work" / "index.json").exists():
        shutil.rmtree(run / "work")
        print("deleted", run / "work")
    else:
        print("nothing to delete")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    a = sub.add_parser("inspect"); a.add_argument("path"); a.add_argument("--platform"); a.set_defaults(f=cmd_inspect)
    for name, f in (("prepare", cmd_prepare), ("collect", cmd_collect), ("evidence", cmd_evidence), ("clean", cmd_clean)):
        a = sub.add_parser(name); a.add_argument("run"); a.set_defaults(f=f)
    a = sub.add_parser("phrase"); a.add_argument("run"); a.add_argument("text", help="use | between alternatives"); a.set_defaults(f=cmd_phrase)
    a = sub.add_parser("show"); a.add_argument("run"); a.add_argument("ids", nargs="+"); a.add_argument("--around", type=int, default=6); a.set_defaults(f=cmd_show)
    o = ap.parse_args()
    o.f(o)
