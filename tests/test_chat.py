"""python3 -B tests/test_chat.py"""
import json, pathlib, sys, tempfile, types, unittest, zipfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import chat


def run(name, text, platform=None):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / name
        p.write_text(text, encoding="utf-8")
        return chat.parse(p, platform)


class Parse(unittest.TestCase):
    def test_ios(self):
        m, _ = run("_chat.txt", "[31/12/24, 9:45:03\u202fPM] ~\u202fAsha: hello\nsecond line\n\u200e[01/01/25, 12:05:00\u202fAM] Ben: \u200eimage omitted\n")
        self.assertEqual([(x["who"], x["text"], str(x["t"])) for x in m],
                         [("Asha", "hello\nsecond line", "2024-12-31 21:45:03"), ("Ben", "[image]", "2025-01-01 00:05:00")])

    def test_android_month_first(self):
        m, i = run("c.txt", "12/31/24, 21:45 - Messages and calls are end-to-end encrypted.\n12/31/24, 21:45 - Asha: note: 10:30 works\n1/2/25, 08:00 - Ben: <Media omitted>\n1/2/25, 08:01 - Ben: This message was deleted\n")
        self.assertEqual([(x["text"], str(x["t"].date())) for x in m], [("note: 10:30 works", "2024-12-31"), ("[media]", "2025-01-02")])
        self.assertFalse(i["date_order_unsure"])

    def test_ambiguous_dates_follow_the_order_of_messages(self):
        m, _ = run("c.txt", "".join(f"{mo}/{d}/24, 10:00 - A: x\n" for mo, d in ((1, 2), (1, 9), (2, 3), (3, 1))))
        self.assertEqual([str(x["t"].date()) for x in m], ["2024-01-02", "2024-01-09", "2024-02-03", "2024-03-01"])

    def test_ordinary_messages_are_not_notices(self):
        m, _ = run("c.txt", "01/02/24, 10:00 - A: i added salt and removed the lid\n01/02/24, 10:01 - B: sorry i already left\n13/02/24, 10:01 - B: missed voice call\n")
        self.assertEqual([x["text"] for x in m], ["i added salt and removed the lid", "sorry i already left", "[call] missed voice call"])

    def test_telegram(self):
        d = {"messages": [{"type": "service", "date": "2024-01-01T10:00:00"}, {"type": "message", "date": "2024-01-01T10:00:00", "from": "A", "text": ["see ", {"type": "link", "text": "this"}]},
                          {"type": "message", "date": "2024-01-01T10:01:00", "from": "B", "text": "", "media_type": "sticker"}]}
        m, _ = run("result.json", json.dumps(d))
        self.assertEqual([(x["who"], x["text"]) for x in m], [("A", "see this"), ("B", "[sticker]")])

    def test_instagram_newest_first_and_mangled_text(self):
        bad = "प्यार ❤".encode().decode("latin-1")
        d = {"messages": [{"sender_name": "B", "timestamp_ms": 1700000060000, "content": "ok"}, {"sender_name": "A", "timestamp_ms": 1700000000000, "content": bad}]}
        m, i = run("message_1.json", json.dumps(d))
        self.assertEqual(([x["text"] for x in m], i["platform"]), (["प्यार ❤", "ok"], "instagram"))

    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "WhatsApp Chat - Ben.zip"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("_chat.txt", "[13/01/24, 10:00:00] Ben: hi\n[13/01/24, 10:01:00] A: yo\n")
            self.assertEqual(len(chat.parse(p)[0]), 2)


class Count(unittest.TestCase):
    def test_numbers(self):
        t = "".join(f"{l}\n" for l in ("13/01/24, 10:00 - A: hi", "13/01/24, 10:02 - B: haha 😂", "13/01/24, 12:00 - B: hello?", "16/01/24, 09:00 - B: sorry, love you", "16/01/24, 09:01 - A: ok"))
        s = chat.count(run("c.txt", t)[0], ["A", "B"])
        a, b = s["people"]["A"], s["people"]["B"]
        self.assertEqual((s["conversations"], a["starts"], b["starts"], b["double_texts"], b["breaks_silence"]), (2, 1, 1, 2, 1))
        self.assertEqual((b["laughs"], b["love"], b["sorry"], s["longest_silence"]["days"]), (2, 1, 1, 2))

    def test_chunks_cover_everything_once(self):
        m, _ = run("c.txt", "".join(f"{1 + i // 60:02}/01/24, {i % 24:02}:00 - {'AB'[i % 2]}: message number {i}\n" for i in range(1500)))
        for size in (300, 2000, 10**9):
            parts = chat.split(m, {"A": "A", "B": "B"}, size)
            self.assertEqual([x for a, b in parts for x in range(a, b + 1)], list(range(1, len(m) + 1)))


class Threads(unittest.TestCase):
    def test_parts_overlap_and_open_fights_are_listed(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "c.txt").write_text("".join(f"{1 + i // 60:02}/01/24, {i // 3 % 20:02}:{i % 60:02} - {'AB'[i % 2]}: message number {i}\n" for i in range(1500)))
            old = chat.split
            chat.split = lambda *a: [(1, 700), (701, 1500)]
            try:
                (d / "setup.json").write_text(json.dumps({"file": str(d / "c.txt"), "me": "A", "depth": "deep", "names": {}}))
                chat.cmd_prepare(types.SimpleNamespace(run=str(d)))
            finally:
                chat.split = old
            texts = ["\n".join(f.read_text() for f in sorted((d / "work/chunks").glob(f"00{k}-*.txt"))) for k in (1, 2)]
            self.assertIn("message number 759", texts[0])     # 60 messages of the next part
            self.assertNotIn("message number 760", texts[0])
            self.assertIn("message number 640", texts[1])     # 60 messages of the part before
            self.assertNotIn("message number 639", texts[1])
            code = json.loads((d / "work/index.json").read_text())["code"] if (d / "work/index.json").exists() else {"A": "A", "B": "B"}
            last, first = f"{code['B']}700", f"{code['A']}701"
            (d / "work/notes").mkdir(exist_ok=True)
            (d / "work/notes/001.json").write_text(json.dumps({"summary": "x", "moments": [], "open_at_end": [{"what": "a fight about dinner", "id": last}]}))
            (d / "work/notes/002.json").write_text(json.dumps({"summary": "y", "moments": [], "carried_in": [{"what": "made up over idli", "id": first}]}))
            chat.cmd_collect(types.SimpleNamespace(run=str(d)))
            got = "".join(f.read_text() for f in (d / "work").glob("dossier-*.md"))
            self.assertIn("left open: a fight about dinner", got)
            self.assertIn("picked up next: made up over idli", got)


unittest.main()
