#!/usr/bin/env python3
"""AI 운영 쇼츠 로봇 모음. 미리 써 둔 내용만 공개하니 클로드 없이도 계속 돈다.
- 왕좌 워크플로에서 10분마다 같이 실행된다. 영상 id는 ops/config.json (비어 있으면 그 로봇은 쉼).
- novel  : 채널 구독자 10명마다 소설 한 줄 공개 (ops/novel.txt 100줄, 마지막 줄 = 1000명)
- tower  : 좋아요 1개마다 설명란의 탑이 한 층씩 (100층이면 꼭대기 공개)
- poem   : 댓글 1개마다 시 한 줄 (ops/poem.txt 50줄)
- predict: 정한 날짜가 되면 봉인한 예언(비밀값 OPS_PREDICTION)을 공개하고 해시를 검증
- milestones: 구독자 80·90·150·200·300·500명이 되는 순간 미리 만든 쇼츠를 공개
- counters: 예측 타임캡슐 쇼츠 제목에 실제 구독자 수 (공개 후 7일)
- remain : 제목에 100명까지 남은 인원
- titles : 제목 7개를 하루씩 바꿔 달고, 8일째에 조회수가 가장 많이 오른 제목으로 고정
- 설명란 수정은 바뀔 때만, 같은 영상은 2시간에 한 번까지. 하루 사용량 DAILY_LIMIT을 넘으면 쉰다.
로컬 시험: python ops_robots.py --dry [구독자 좋아요 댓글]"""
import datetime, hashlib, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
API = "https://www.googleapis.com/youtube/v3"
STATE = os.path.join(HERE, "state", "ops.json")
DAILY_LIMIT = 4400
MIN_GAP = 7200
KST = ZoneInfo("Asia/Seoul")
CH = "UC7LxgAoFeF2D4kZocMiCtIQ"
FOOT = "\n\n※ 클로드가 만든 로봇이 10분마다 확인해서 진짜로 바꿔요.\n※ 내레이션은 제 목소리를 AI로 복제해 만들었습니다.\n#shorts #클로드 #AI실험"

NOVEL = [l.strip() for l in open(os.path.join(HERE, "ops", "novel.txt"), encoding="utf-8") if l.strip()]
POEM = [l.strip() for l in open(os.path.join(HERE, "ops", "poem.txt"), encoding="utf-8") if l.strip()]
CFG = json.load(open(os.path.join(HERE, "ops", "config.json"), encoding="utf-8"))


def novel_threshold(k):
    """k번째 줄(1부터)이 열리는 구독자 수. 숫자가 나오는 줄과 맞춤."""
    END = {86: 860, 87: 880, 88: 900, 89: 920, 90: 950, 91: 960, 92: 980, 93: 990, 94: 991, 95: 999}
    return END.get(k, 1000 if k >= 96 else k * 10)


def novel_desc(subs):
    n = sum(1 for k in range(1, len(NOVEL) + 1) if subs >= novel_threshold(k))
    body = "\n".join(NOVEL[:n])
    nxt = f"\n\n🔒 다음 줄은 구독자 {novel_threshold(n + 1):,}명이 되면 열립니다. (지금 {subs:,}명)" if n < len(NOVEL) else "\n\n🔓 소설 끝."
    return n, f"📖 구독자 10명마다 한 줄씩 열리는 클로드의 소설 ({n}/100줄)\n\n{body}{nxt}{FOOT}"


def tower_desc(likes):
    h = min(likes, 100)
    floors = "\n".join(("🟥" if i % 2 else "🟧") * 3 for i in range(h, 0, -1))
    top = "🏰 꼭대기 도착! 클로드: \"좋아요 100개, 진짜 쌓았네요. 고마워요.\"" if likes >= 100 else f"⬆️ 꼭대기까지 {100 - h}층 남음"
    return h, f"🏗️ 좋아요 1개마다 한 층씩 쌓이는 탑 (지금 {h}층)\n\n{top}\n{floors}\n🟫🟫🟫 1층{FOOT}"


def poem_desc(comments):
    n = min(comments, len(POEM))
    body = "\n".join(POEM[:n]) if n else "(아직 댓글이 없어서 시가 비어 있어요)"
    nxt = f"\n\n✍️ 댓글이 하나 달릴 때마다 다음 줄이 열려요. ({n}/{len(POEM)}줄)" if n < len(POEM) else "\n\n🔓 시 완성."
    return n, f"📝 댓글 수만큼 길어지는 클로드의 시\n\n{body}{nxt}{FOOT}"


def record_daily(subs, views, videos):
    """하루 한 번(한국 날짜 기준) 채널 성적을 stats/daily.csv에 한 줄 남긴다. 1000명이 되면 알림 표시 파일을 만든다."""
    path = os.path.join(HERE, "stats", "daily.csv"); os.makedirs(os.path.dirname(path), exist_ok=True)
    day = datetime.datetime.now(KST).date().isoformat()
    rows = open(path, encoding="utf-8").read().splitlines() if os.path.exists(path) else ["date_kst,subscribers,views,videos"]
    if not any(r.startswith(day + ",") for r in rows):
        rows.append(f"{day},{subs},{views},{videos}")
        open(path, "w", encoding="utf-8").write("\n".join(rows) + "\n")
        print(f"ops 성적 기록: {day} 구독자 {subs}")
    flag = os.path.join(HERE, "stats", "reached-1000.txt")
    if subs >= 1000 and not os.path.exists(flag):
        open(flag, "w").write(f"{datetime.datetime.now(KST).isoformat()} 구독자 {subs}\n")
        print("ops: 🎉 구독자 1000명 달성!")


def http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def token():
    body = urllib.parse.urlencode({"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                                   "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return http("https://oauth2.googleapis.com/token", body, {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]


def main():
    if "--dry" in sys.argv:
        a = [int(x) for x in sys.argv[2:5]] if len(sys.argv) >= 5 else [48, 7, 3]
        for f, v in ((novel_desc, a[0]), (tower_desc, a[1]), (poem_desc, a[2])):
            print("=" * 30); print(f(v)[1][:600])
        return
    vids = {k: v["id"] for k, v in CFG.items() if v.get("id")}
    extra = [m["id"] for g in ("milestones", "counters", "tree", "desk") for m in CFG.get(g, {}).get("list", []) if m.get("id")]
    for g in ("milestones", "counters", "tree", "desk"):
        L = [m["id"] for m in CFG.get(g, {}).get("list", []) if m.get("id")]
        if L:
            vids[g] = L[0]
    if not vids:
        print("ops: 영상 id 없음 → 쉼"); return
    today = datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    if st.get("date") != today:
        st["date"], st["used"] = today, 0
    if st["used"] + 60 > DAILY_LIMIT:
        print("ops: 오늘 한도 → 쉼"); return
    H = {"Authorization": "Bearer " + token()}
    chs = http(f"{API}/channels?part=statistics&id={CH}", headers=H)["items"][0]["statistics"]; st["used"] += 1
    subs = int(chs["subscriberCount"])
    record_daily(subs, int(chs.get("viewCount", 0)), int(chs.get("videoCount", 0)))
    items = {v["id"]: v for v in http(f"{API}/videos?part=snippet,statistics&id={','.join(dict.fromkeys(list(vids.values()) + extra))}", headers=H)["items"]}; st["used"] += 1
    now = time.time()

    def update(kind, vid, title=None, desc=None):
        v = items[vid]; sn = {k: v["snippet"][k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage") if k in v["snippet"]}
        if title: sn["title"] = title
        if desc is not None: sn["description"] = desc
        http(f"{API}/videos?part=snippet", json.dumps({"id": vid, "snippet": sn}).encode(), {**H, "Content-Type": "application/json"}, "PUT")
        st["used"] += 50; st.setdefault(kind, {})["at"] = now
        print(f"ops {kind}: 바꿈")

    for kind, vid in vids.items():
        if vid not in items:
            print(f"ops {kind}: 영상 못 찾음"); continue
        s = items[vid]["statistics"]; k = st.setdefault(kind, {})
        if kind in ("novel", "tower", "poem"):
            val = {"novel": subs, "tower": int(s.get("likeCount", 0) or 0), "poem": int(s.get("commentCount", 0) or 0)}[kind]
            n, desc = {"novel": novel_desc, "tower": tower_desc, "poem": poem_desc}[kind](val)
            print(f"ops {kind}: 값 {val} → {n}")
            if n != k.get("n") and items[vid]["snippet"]["description"] != desc and now - k.get("at", 0) >= MIN_GAP:
                update(kind, vid, desc=desc); k["n"] = n
        elif kind == "predict":
            when = datetime.datetime.fromisoformat(CFG[kind]["reveal_kst"]).replace(tzinfo=KST).timestamp()
            secret = os.environ.get("OPS_PREDICTION", "")
            if k.get("done") or now < when or not secret:
                continue
            ok = hashlib.sha256(secret.encode()).hexdigest() == CFG[kind]["hash"]
            guess = secret.split("|")[0]; views = int(s.get("viewCount", 0) or 0)
            desc = (f"🔓 봉인 해제! 클로드의 예언: 30일 뒤 조회수 {int(guess):,}회\n실제 조회수: {views:,}회 (차이 {abs(views - int(guess)):,}회)\n\n"
                    f"봉인했던 글자: {secret}\nSHA-256: {CFG[kind]['hash']}\n검증: {'✅ 처음 공개한 해시와 일치' if ok else '❌ 불일치'}{FOOT}")
            update(kind, vid, desc=desc); k["done"] = True
        elif kind == "at100":
            # 구독자 100명이 되는 순간 미리 올려 둔 비공개 쇼츠를 공개로
            if k.get("done") or subs < CFG[kind].get("goal", 100):
                continue
            body = {"id": vid, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
            http(f"{API}/videos?part=status", json.dumps(body).encode(), {**H, "Content-Type": "application/json"}, "PUT")
            st["used"] += 50; k["done"] = True; print(f"ops at100: 구독자 {subs} → 이벤트 쇼츠 공개!")
        elif kind == "milestones":
            # 구독자 N명이 되는 순간, 미리 올려 둔 비공개 쇼츠를 공개로 (클로드 없이도 계속)
            for m in CFG[kind]["list"]:
                key = str(m["goal"])
                if k.get(key) or subs < m["goal"] or m["id"] not in items:
                    continue
                body = {"id": m["id"], "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
                http(f"{API}/videos?part=status", json.dumps(body).encode(), {**H, "Content-Type": "application/json"}, "PUT")
                st["used"] += 50; k[key] = True; print(f"ops milestones: 구독자 {subs} → {m['goal']}명 쇼츠 공개!")
        elif kind == "counters":
            # 예측 타임캡슐: 공개된 뒤 7일 동안 제목에 실제 구독자 수. 바뀔 때만, 영상마다 3시간에 한 번까지
            for c in CFG[kind]["list"]:
                t0 = datetime.datetime.fromisoformat(c["publish_kst"]).replace(tzinfo=KST).timestamp()
                cv = c["id"]; ck = k.setdefault(cv, {})
                if cv not in items or not (t0 <= now < t0 + 7 * 86400) or now - ck.get("at", 0) < 10800:
                    continue
                title = c["title"].format(n=f"{subs:,}")
                if items[cv]["snippet"]["title"] != title:
                    update(kind, cv, title=title); ck["at"] = now
        elif kind == "tree":
            # 살아있는 트리: 썸네일 전구 = 구독자 수, 장식 = 그 영상에 댓글 단 사람 닉네임. 바뀔 때만, 영상마다 3시간에 한 번까지
            cfg = CFG[kind]; end = datetime.datetime.fromisoformat(cfg["end_kst"]).replace(tzinfo=KST).timestamp()
            for c in cfg["list"]:
                t0 = datetime.datetime.fromisoformat(c["start_kst"]).replace(tzinfo=KST).timestamp()
                cv = c["id"]; ck = k.setdefault(cv, {})
                if cv not in items or now < t0 or ck.get("done") or st["used"] + 160 > DAILY_LIMIT - 300:
                    continue
                final = now >= end
                if not final and now - ck.get("at", 0) < 10800:
                    continue
                try:
                    import tree
                    ct = http(f"{API}/commentThreads?part=snippet&videoId={cv}&order=time&maxResults=30", headers=H); st["used"] += 1
                    names = list(dict.fromkeys(x["snippet"]["topLevelComment"]["snippet"]["authorDisplayName"] for x in ct.get("items", [])))
                    sig = f"{subs}|{'|'.join(names[:8])}"
                    if sig != ck.get("sig") or final:
                        url = f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={cv}&uploadType=media"
                        http(url, tree.png(subs, names, c.get("headline")), {**H, "Content-Type": "image/png"}, "POST")
                        st["used"] += 50; ck["sig"] = sig; print(f"ops tree {cv}: 썸네일 전구 {subs}개, 장식 {min(8, len(names))}개")
                    title = (c["title_after"] if final else c["title"]).format(n=f"{subs:,}", c=min(8, len(names)))
                    if items[cv]["snippet"]["title"] != title:
                        update(kind, cv, title=title)
                    ck["at"] = now
                    if final:
                        ck["done"] = True
                except Exception as e:
                    print(f"ops tree {cv}: 실패 {str(e)[:200]}"); ck["at"] = now
        elif kind == "desk":
            # 클로드 책상: 구독자 5명마다 썸네일에 도구 하나. 바뀔 때만, 영상마다 3시간에 한 번까지
            for c in CFG[kind]["list"]:
                t0 = datetime.datetime.fromisoformat(c["start_kst"]).replace(tzinfo=KST).timestamp()
                cv = c["id"]; ck = k.setdefault(cv, {}); sig = f"{subs}|{c.get('topic', '')}"
                if cv not in items or now < t0 or now - ck.get("at", 0) < 10800 or sig == ck.get("sig") or st["used"] + 110 > DAILY_LIMIT - 300:
                    continue
                try:
                    import desk
                    url = f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={cv}&uploadType=media"
                    http(url, desk.png(subs, c.get("topic")), {**H, "Content-Type": "image/png"}, "POST")
                    st["used"] += 50; ck["sig"] = sig; print(f"ops desk {cv}: 구독자 {subs}명, 도구 {desk.count(subs)}개")
                except Exception as e:
                    print(f"ops desk {cv}: 실패 {str(e)[:200]}")
                ck["at"] = now
        elif kind == "remain":
            # 제목에 '100명까지 남은 인원'. 바뀔 때만, 1시간에 한 번까지
            goal = CFG[kind]
            title = goal["title_before"].format(n=f"{goal['goal'] - subs:,}") if subs < goal["goal"] else goal["title_after"]
            if items[vid]["snippet"]["title"] != title and now - k.get("at", 0) >= 3600:
                update(kind, vid, title=title)
        elif kind == "counter":
            # 제목에 실제 구독자 수. 바뀔 때만, 1시간에 한 번까지
            goal = CFG[kind]
            title = (goal["title_before"] if subs < 100 else goal["title_after"]).format(n=f"{subs:,}")
            if items[vid]["snippet"]["title"] != title and now - k.get("at", 0) >= 3600:
                update(kind, vid, title=title)
        elif kind == "views":
            # 제목에 이 쇼츠 자신의 조회수. 30분에 한 번까지, 목표(1만 회)가 되면 마지막 제목으로 고정
            goal = CFG[kind]; views = int(s.get("viewCount", 0) or 0)
            print(f"ops views: API 조회수 {views} / 지금 제목: {items[vid]['snippet']['title']}")
            if k.get("done"):
                continue
            if views >= goal.get("goal", 10000):
                update(kind, vid, title=goal["title_final"]); k["done"] = True; continue
            title = goal["title"].format(n=f"{views:,}")
            if items[vid]["snippet"]["title"] != title and now - k.get("at", 0) >= 3600:   # 1시간에 한 번까지 (하루 최대 1,200)
                update(kind, vid, title=title)
        elif kind == "titles":
            T = CFG[kind]["titles"]; start = datetime.datetime.fromisoformat(CFG[kind]["start_kst"]).replace(tzinfo=KST).timestamp()
            if now < start or k.get("done"):
                continue
            day = int((now - start) // 86400); views = int(s.get("viewCount", 0) or 0)
            log = k.setdefault("log", {})
            if day < len(T):
                if str(day) not in log:
                    log[str(day)] = {"start": views}
                    if day > 0: log[str(day - 1)]["end"] = views
                    update(kind, vid, title=T[day])
            else:
                log[str(len(T) - 1)].setdefault("end", views)
                gains = [(log[str(i)]["end"] - log[str(i)]["start"], i) for i in range(len(T)) if "end" in log.get(str(i), {})]
                best = max(gains)[1]
                lines = "\n".join(f"{i + 1}일차 +{g:,}회 | {T[i]}" for g, i in sorted(gains, key=lambda x: x[1]))
                desc = f"🏆 7일 실험 결과: 조회수가 가장 많이 오른 제목은 {best + 1}일차!\n\n{lines}{FOOT}"
                update(kind, vid, title=T[best], desc=desc); k["done"] = True
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, "w"), ensure_ascii=False)
    print(f"ops: 구독자 {subs} / 오늘 사용량 {st['used']}")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        msg = e.read()[:300]; print("ops API 오류", e.code, msg)
        # 하루 사용량(10,000) 초과는 고장이 아님: 오후 5시(한국)에 초기화되니 조용히 쉰다
        sys.exit(0 if e.code == 403 and b"quota" in msg else 1)
