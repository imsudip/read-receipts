"""Write a made-up WhatsApp export (invented people) for testing. usage: make_chat.py <out.txt> <messages>"""
import datetime as dt, random, sys
random.seed(7)
out, total = sys.argv[1], int(sys.argv[2])
M, D = "Meera 🌸", "Dev Rao"
SCENES = [  # (date, hour, [(who, text, minutes after the previous one)])
 ("2021-03-14", 19, [(D, "hi is this the person selling the pressure cooker", 0), (M, "yes. 600. non negotiable", 4), (D, "450 and i carry it down 4 floors myself", 1), (M, "its a pressure cooker not a fridge", 1), (D, "exactly. think how light you are getting off", 1), (M, "550 and you stop talking", 2), (D, "deal. dev btw", 1), (M, "i did not ask 😂", 1)]),
 ("2021-03-21", 21, [(M, "did the cooker survive you", 0), (D, "it whistled and i left the house", 2), (M, "that is what its supposed to do", 1), (D, "nobody told me it had opinions", 1), (M, "hahahaha ok you are funny. annoying but funny", 2)]),
 ("2021-06-02", 23, [(D, "so theoretically if someone wanted to buy you dinner", 0), (M, "is this about the 50 rupees you still owe me", 3), (D, "yes. dinner is the repayment plan", 1), (M, "friday. 8. dont be late", 2), (D, "i am never late", 1)]),
 ("2021-06-04", 20, [(M, "its 8:25", 0), (D, "5 mins", 1), (M, "you said that at 8", 1), (D, "different 5 mins", 1), (M, "i am eating the starter alone and enjoying it", 3)]),
 ("2021-11-19", 22, [(M, "you said you would call after your interview", 0), (D, "sorry got caught up with the guys", 95), (M, "ok", 1), (D, "ok as in ok or ok as in ok", 1), (M, "ok as in i waited two hours dev", 2), (D, "i didnt know you were waiting", 3), (M, "i shouldnt have to announce it", 1), (D, "fine", 12)]),
 ("2021-11-20", 9, [(D, "i got the job. i wanted to tell you first and then i messed up telling you at all", 0), (M, "you got it??", 1), (D, "i got it", 1), (M, "i am so proud of you i am still angry but i am so proud", 2), (D, "can i bring breakfast and be yelled at in person", 1), (M, "yes. idli. extra chutney", 1)]),
 ("2022-05-08", 2, [(M, "are you awake", 0), (D, "now i am. whats wrong", 1), (M, "papa is in the hospital. they are saying its his heart", 1), (D, "which hospital", 1), (M, "you are 340 km away dev", 1), (D, "which hospital meera", 1), (M, "city care", 1), (D, "there is a bus at 3:10. i am on it", 4), (M, "you dont have to", 1), (D, "i know", 1)]),
 ("2022-05-10", 18, [(M, "papa asked who the boy with the terrible shoes was", 0), (D, "what did you say", 2), (M, "i said thats the boy who bought my pressure cooker", 1), (D, "did he approve", 1), (M, "he said the shoes have to go", 1)]),
 ("2022-12-11", 23, [(M, "you forgot", 0), (D, "forgot what", 6), (M, "nothing", 1), (D, "meera", 1), (M, "my presentation was today. you said you would ask how it went", 2), (D, "how did it go", 1), (M, "wow", 1), (D, "i had a bad day too you know", 5), (M, "i didnt know. because you never say. you just go quiet and i have to guess", 3), (D, "ok", 14)]),
 ("2022-12-13", 8, [(D, "i am bad at this. i am not bad at you", 0), (M, "that does not make sense", 12), (D, "i know. i practiced it on the train", 1), (M, "idiot. how was your day", 2), (D, "better now. how was the presentation", 1), (M, "it was so good dev. i was so good", 1)]),
 ("2023-08-19", 13, [(D, "we got the flat", 0), (M, "WE GOT THE FLAT", 1), (D, "no lift. fourth floor", 1), (M, "who will carry the cooker", 1), (D, "i have trained for this since 2021", 1), (M, "i love you", 1), (D, "say it again i was parking", 1), (M, "you dont have a car", 1)]),
 ("2024-02-03", 22, [(M, "can we talk about the thing with my parents", 0), (D, "ya of course. tomorrow?", 25), (M, "you said tomorrow last week", 1), (D, "work is crazy", 2), (M, "ok tomorrow", 6)]),
 ("2024-06-15", 21, [(M, "amma asked again about us", 0), (D, "haha what did you tell her. that i still have the shoes", 18), (M, "dev", 1), (D, "sorry. can we do this on the weekend", 3), (M, "sure", 9)]),
 ("2024-10-27", 23, [(M, "you knew i had the appraisal today", 0), (D, "i was going to ask at dinner", 8), (M, "there was no dinner. i ate at 9 alone", 1), (D, "why didnt you tell me you were waiting", 3), (M, "i shouldnt have to announce it. three years dev", 2), (D, "i am tired meera", 11), (M, "me too. of this one exact conversation", 1)]),
 ("2024-10-29", 7, [(D, "there is idli on the table. extra chutney. i left early so you could be angry in peace", 0), (M, "i am not angry. i am hungry", 40), (D, "that is the nicest thing you have ever said", 1)]),
 ("2025-09-12", 22, [(M, "remember when you came on the 3:10 bus", 0), (D, "the seat was broken", 5), (M, "you never told me that", 1), (D, "it was not the important part", 1), (M, "i think thats the day", 2), (D, "the day what", 1), (M, "nothing. come home", 3)]),
 ("2026-02-21", 21, [(D, "i want to talk to your parents", 0), (M, "what", 1), (D, "properly. with new shoes", 1), (M, "dev are you serious", 1), (D, "i already bought the shoes", 1), (M, "i am crying in the office bathroom you absolute pressure cooker", 3)]),
]
A = {M: ["did you eat", "ate?", "on my way", "traffic near the flyover again", "call me when free", "bring milk", "the maid didnt come today", "hahaha", "stop 😂", "you are impossible", "good morning", "reached?", "my manager is a whole circus", "look at this [link] https://example.com/x", "what do you want for dinner", "seriously??", "i am so sleepy", "miss you", "ok going into a meeting", "tell me one good thing about today", "sorry was in a meeting", "did you pay the electricity bill", "we need curry leaves", "actually never mind", "image omitted"],
     D: ["5 mins", "almost there", "ok", "haha", "yes boss", "coming", "ate. you?", "paid", "standup in 2", "the wifi is dead again", "lol", "one good thing: you", "will do", "k", "bro this traffic", "leaving now", "which milk", "the blue one?", "wait what", "good morning", "on the metro", "😂😂", "sticker omitted", "sorry just saw this", "macha i am done with this sprint"]}
msgs = []
for d, h, rows in SCENES:
    t = dt.datetime.fromisoformat(d) + dt.timedelta(hours=h, minutes=random.randint(2, 9))
    for w, x, gap in rows:
        t += dt.timedelta(minutes=gap, seconds=random.randint(1, 20)); msgs.append((t, w, x))
start, days = dt.datetime(2021, 3, 14), (dt.datetime(2026, 3, 8) - dt.datetime(2021, 3, 14)).days
while len(msgs) < total:
    day = random.randint(1, days)
    if 900 < day < 921:            # a silence of about three weeks
        continue
    t = start + dt.timedelta(days=day, hours=random.choice([8, 9, 13, 18, 19, 20, 21, 22, 23]), minutes=random.randint(0, 59))
    w = M if random.random() < .64 else D
    for _ in range(random.randint(3, 11)):
        msgs.append((t, w, random.choice(A[w])))
        slow = random.randint(1, 40) if w == M else random.randint(0, 6)
        t += dt.timedelta(minutes=slow, seconds=random.randint(1, 50)); w = D if w == M else M
msgs.sort(key=lambda m: m[0])
with open(out, "w", encoding="utf-8") as f:
    f.write(f"[{msgs[0][0]:%d/%m/%y, %I:%M:%S\u202f%p}] {M}: \u200eMessages and calls are end-to-end encrypted. No one outside of this chat can read them.\n")
    for t, w, x in msgs:
        mark = "\u200e" if "omitted" in x else ""
        f.write(f"{mark}[{t:%d/%m/%y, %I:%M:%S\u202f%p}] {w}: {mark}{x}\n")
print(len(msgs), "messages")
