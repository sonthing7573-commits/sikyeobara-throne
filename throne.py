#!/usr/bin/env python3
"""왕좌 쇼츠 로봇: 마지막으로 댓글 단 사람 이름을 쇼츠 제목에 넣는다.
- 10분마다 실행된다 (맥 launchd → GitHub Actions workflow_dispatch, GitHub 예약은 예비).
- 환경변수: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, VIDEO_ID (없으면 아무것도 안 하고 끝)
  선택: PIN_COMMENT_ID (고정 댓글), EXCLUDE (부정 참여로 뺄 채널 id, 쉼표로 구분)
- 욕설·광고·링크 닉네임과 채널 주인 댓글은 건너뛴다.
- 1주 버티기 대회: 12/5 0시 ~ 12/11 24시(한국), 누적 재위 시간 1위가 우승.
  재위 시간 = 내 댓글 시각 ~ 다음 사람 댓글 시각 (유튜브 댓글 기록 기준이라 로봇이 쉬어도 정확함).
  대회가 끝나면 제목을 "영원한 주인 = 우승자"로 고정하고 더는 안 바꾼다.
- 하루 API 사용량을 직접 세서 DAILY_LIMIT을 넘으면 쉰다 (픽셀 로봇 몫을 남겨 둠).
  유튜브 한도는 미국 서부 자정(한국 오후 5시)에 다시 채워진다.
로컬 시험: python throne.py --dry  (계산만 하고 아무것도 안 바꿈)"""
import datetime, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com/youtube/v3"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "throne.json")
DAILY_LIMIT = 8500          # 이 로봇이 하루에 쓸 최대치 (전체 10,000 중 픽셀 몫 남김). 주인 1번 바뀔 때 약 100 씀
COST = {"list": 1, "update": 50}
MAX_NAME = 20
EMPTY_TITLE = "이 쇼츠의 주인은 아직 없습니다 👑 1주 버티면 1만원 #shorts"
TITLE = "이 쇼츠의 주인은 {name}님 👑 1주 버티면 1만원 #shorts"
FINAL_TITLE = "이 쇼츠의 영원한 주인은 {name}님입니다 👑 #shorts"

KST = ZoneInfo("Asia/Seoul")
CUP_START = datetime.datetime(2026, 12, 5, 0, 0, tzinfo=KST).timestamp()
CUP_END = datetime.datetime(2026, 12, 12, 0, 0, tzinfo=KST).timestamp()   # 12/11 24시
PIN_EVERY = 1800            # 주인이 그대로면 고정 댓글(재위 시간·랭킹)은 30분에 한 번만 고침 (한도 아끼기: 하루 약 2,400)

# 걸러낼 말 (닉네임 안에 들어 있으면 건너뜀). 필요하면 늘린다.
BAD = ["시발", "씨발", "ㅅㅂ", "병신", "ㅂㅅ", "좆", "존나", "개새", "새끼", "니애미", "느금", "엠창", "섹스", "야동",
       "fuck", "shit", "bitch", "sex", "porn", "nigg"]
SPAM = ["http", "www", ".com", ".kr", ".net", "카톡", "텔레", "telegram", "오픈채팅", "수익", "코인", "토토", "카지노", "대출"]


def http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return http("https://oauth2.googleapis.com/token", body, {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]


def clean(name):
    """보여줄 이름으로 다듬기. 못 쓰는 이름이면 None."""
    n = (name or "").strip().lstrip("@")
    n = re.sub(r"[<>\n\r\t]", "", n)              # 유튜브 제목에 못 쓰는 글자
    base = re.sub(r"-(?=[a-z]*[0-9])[a-z0-9]{3,4}$", "", n)       # 유튜브 자동 아이디 꼬리 (예: 손민형-o5e → 손민형)
    if base and base.lower() != "user":
        n = base
    low = n.lower().replace(" ", "")
    if not n or any(b in low for b in BAD) or any(s in low for s in SPAM):
        return None
    return n if len(n) <= MAX_NAME else n[: MAX_NAME - 1] + "…"


def parse_t(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def ranking(events, now):
    """사람(채널 id)별 누적 재위 시간(초), 큰 순서. 대회 기간 밖은 잘라냄."""
    a, b = CUP_START, min(CUP_END, now)
    tot, names = {}, {}
    for i, (t, n, ch) in enumerate(events):
        end = events[i + 1][0] if i + 1 < len(events) else now
        s, e = max(t, a), min(end, b)
        if e > s:
            tot[ch] = tot.get(ch, 0) + (e - s)
        names[ch] = n
    return [(names[ch], sec, ch) for ch, sec in sorted(tot.items(), key=lambda x: -x[1])]


def hm(sec):
    h, m = int(sec // 3600), int(sec % 3600 // 60)
    return f"{h}시간 {m}분" if h else f"{m}분"


def pin_text(name, count, events, now):
    done = now >= CUP_END
    rk = ranking(events, now)
    if done and rk:
        lines = [f"🏆 1주 버티기 대회 끝! 우승: {rk[0][0]}님 ({hm(rk[0][1])})",
                 f"이 쇼츠의 영원한 주인이 되셨습니다 👑 (왕좌는 총 {count}번 뺏겼어요)", ""]
    else:
        reign = f" · {hm(now - events[-1][0])}째 재위 중" if events else ""
        lines = [f"👑 현재 주인: {name}님{reign} (지금까지 {count}번 뺏김)"]
        if events and now >= CUP_START:
            ch = events[-1][2]
            pos = next((i for i, r in enumerate(rk, 1) if r[2] == ch), None)
            if pos:
                lines.append(f"   └ 대회 누적 {hm(rk[pos - 1][1])} (현재 {pos}위)")
        lines.append("")
    if now < CUP_START:
        lines += ["🏆 1주 버티기 대회: 12/5(토) 0시 ~ 12/11(금) 24시",
                  "왕좌를 가장 오래(누적) 지킨 1명에게 1만원 + 이 쇼츠의 영원한 주인 자리!"]
    else:
        lines.append("🏆 최종 순위" if done else "🏆 1주 버티기 실시간 랭킹 (누적, 12/11 24시 마감)")
        for i, (n, sec, _) in enumerate(rk[:3], 1):
            lines.append(f"{i}위 {n}님 {hm(sec)}")
        if not rk:
            lines.append("아직 기록 없음")
        if not done:
            lines.append("우승 상품: 1만원 + 이 쇼츠의 영원한 주인 자리")
    lines.append("")
    if done:
        lines += ["우승자님은 7일 안에 채널 정보의 연락용 이메일로 연락 주세요. 자세한 규칙은 설명란에 있어요."]
    else:
        lines += ["댓글 달면 10분 안에 이 쇼츠 제목이 당신 이름으로 바뀝니다!",
                  "(클로드가 만든 로봇이 진짜로 바꿔요 · 시간은 30분마다 갱신 · 규칙은 설명란)"]
    return "\n".join(lines)


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def main():
    dry = "--dry" in sys.argv
    vid = os.environ.get("VIDEO_ID", "").strip()
    if not vid:
        print("VIDEO_ID 없음 → 쇼츠 올리기 전이라 쉼")
        return
    exclude = {x.strip() for x in os.environ.get("EXCLUDE", "").split(",") if x.strip()}
    today = datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    st = load_state()
    if st.get("date") != today:
        st = {"date": today, "used": 0, "pin_at": st.get("pin_at", 0)}

    def spend(kind):
        st["used"] = st.get("used", 0) + COST[kind]

    def save():
        if dry:
            return
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        json.dump(st, open(STATE, "w"), ensure_ascii=False)

    if st["used"] + 30 + COST["update"] * 2 > DAILY_LIMIT:
        print(f"오늘 사용량 {st['used']} → 한도 아끼려고 쉼 (한국 오후 5시에 다시 시작)")
        save(); return

    now = time.time()
    at = access_token()
    H = {"Authorization": f"Bearer {at}"}
    events = []   # (시각, 이름, 채널id) — 왕좌를 가져간 댓글들
    try:
        v = http(f"{API}/videos?part=snippet&id={vid}", headers=H); spend("list")
        if not v.get("items"):
            print("영상을 못 찾음"); save(); return
        snip = v["items"][0]["snippet"]
        owner = snip["channelId"]
        page = ""
        for _ in range(20):   # 최대 2,000개
            c = http(f"{API}/commentThreads?part=snippet&videoId={vid}&order=time&maxResults=100&textFormat=plainText{page}", headers=H); spend("list")
            for th in c.get("items", []):
                top = th["snippet"]["topLevelComment"]["snippet"]
                ch = top.get("authorChannelId", {}).get("value") or ""
                n = clean(top.get("authorDisplayName"))
                t = parse_t(top["publishedAt"])
                if ch != owner and ch not in exclude and n and t < CUP_END:
                    events.append((t, n, ch or n))
            if not c.get("nextPageToken"):
                break
            page = "&pageToken=" + c["nextPageToken"]
    except urllib.error.HTTPError as e:
        print(f"읽기 실패 HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}"); save(); return

    events.sort()
    done = now >= CUP_END
    rk = ranking(events, now)
    if done and rk:
        name = rk[0][0]
        new = FINAL_TITLE.format(name=name)
    else:
        name = events[-1][1] if events else None
        new = TITLE.format(name=name) if name else EMPTY_TITLE
    print(f"현재 주인: {name or '(없음)'} / 댓글 {len(events)}개 / 오늘 사용량 {st['used']}")
    for i, (n, sec, _) in enumerate(rk[:3], 1):
        print(f"  {i}위 {n} {hm(sec)}")

    if snip["title"] == new:
        print("제목 그대로 → 안 바꿈")
    elif dry:
        print(f"[시험] 바꿀 제목: {new}")
    else:
        # snippet 전체를 그대로 돌려보내야 설명·태그가 안 지워진다
        keep = {k: snip[k] for k in ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in snip}
        body = json.dumps({"id": vid, "snippet": {**keep, "title": new}}).encode()
        try:
            http(f"{API}/videos?part=snippet", body, {**H, "Content-Type": "application/json"}, "PUT"); spend("update")
            print(f"제목 변경: {new}")
        except urllib.error.HTTPError as e:
            print(f"제목 변경 실패 HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}")
    if name:
        sync_pin(H, name, events, now, dry, spend, st)
    save()


def sync_pin(H, name, events, now, dry, spend, st):
    """고정 댓글을 '현재 주인 + 뺏긴 횟수 + 랭킹'으로 맞춘다. 뺏긴 횟수는 댓글 글자에서 읽음."""
    cid = os.environ.get("PIN_COMMENT_ID", "").strip()
    if not cid:
        return
    try:
        r = http(f"{API}/comments?part=snippet&id={cid}&textFormat=plainText", headers=H); spend("list")
    except urllib.error.HTTPError as e:
        print(f"고정 댓글 읽기 실패 HTTP {e.code}"); return
    if not r.get("items"):
        print("고정 댓글을 못 찾음"); return
    cur = r["items"][0]["snippet"].get("textOriginal") or r["items"][0]["snippet"].get("textDisplay", "")
    if "대회 끝!" in cur:
        print("고정 댓글: 대회 결과 확정 → 안 바꿈"); return
    m_owner = re.search(r"현재 주인: (.+?)님", cur)
    m_count = re.search(r"(?:지금까지|총) (\d+)번", cur)
    count = int(m_count.group(1)) if m_count else 0
    changed = (not m_owner or m_owner.group(1) != name) and now < CUP_END   # 주인 바뀜(첫 주인 포함) → 바로 고침
    if m_owner and changed:
        count += 1                                     # 남의 왕좌를 가져감 = 한 번 뺏김
    want = pin_text(name, count, events, now)
    if cur.strip() == want.strip():
        print("고정 댓글 그대로"); return
    same_shape = "버티기" in cur and not changed and (now < CUP_END)
    crossed = (st.get("pin_at", 0) < CUP_START <= now) or (st.get("pin_at", 0) < CUP_END <= now)
    if same_shape and not crossed and now - st.get("pin_at", 0) < PIN_EVERY:
        print("고정 댓글: 주인 그대로 → 30분마다만 갱신, 이번엔 쉼"); return
    if dry:
        print("[시험] 고정 댓글 →\n" + want); return
    body = json.dumps({"id": cid, "snippet": {"textOriginal": want}}).encode()
    try:
        http(f"{API}/comments?part=snippet", body, {**H, "Content-Type": "application/json"}, "PUT"); spend("update")
        st["pin_at"] = now
        print(f"고정 댓글 변경: {want.splitlines()[0]}")
    except urllib.error.HTTPError as e:
        print(f"고정 댓글 변경 실패 HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}")


if __name__ == "__main__":
    main()
