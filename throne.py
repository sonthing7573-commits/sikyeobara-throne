#!/usr/bin/env python3
"""왕좌 쇼츠 로봇: 마지막으로 댓글 단 사람 이름을 쇼츠 제목에 넣는다.
- 10분마다 GitHub Actions가 실행한다 (.github/workflows/throne.yml).
- 환경변수: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, VIDEO_ID (없으면 아무것도 안 하고 끝)
- 욕설·광고·링크 닉네임과 채널 주인 댓글은 건너뛴다.
- 하루 API 사용량을 직접 세서 DAILY_LIMIT을 넘으면 제목 변경을 멈춘다 (픽셀 로봇 몫을 남겨 둠).
  유튜브 한도는 미국 서부 자정(한국 오후 5시)에 다시 채워진다.
로컬 시험: python throne.py --dry  (이름 고르기만 하고 제목은 안 바꿈)"""
import datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com/youtube/v3"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "throne.json")
DAILY_LIMIT = 6000          # 이 로봇이 하루에 쓸 최대치 (전체 한도 10,000 중)
COST = {"list": 1, "update": 50}
MAX_NAME = 20
EMPTY_TITLE = "이 쇼츠의 주인은 아직 없습니다 👑 첫 댓글 = 주인 #shorts"
TITLE = "이 쇼츠의 주인은 {name}님입니다 👑 #shorts"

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
    today = datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    st = load_state()
    if st.get("date") != today:
        st = {"date": today, "used": 0, "owner": st.get("owner")}

    def spend(kind):
        st["used"] = st.get("used", 0) + COST[kind]

    def save():
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        json.dump(st, open(STATE, "w"), ensure_ascii=False)

    if st["used"] + COST["list"] * 2 + COST["update"] > DAILY_LIMIT:
        print(f"오늘 사용량 {st['used']} → 한도 아끼려고 쉼 (한국 오후 5시에 다시 시작)")
        save(); return

    at = access_token()
    H = {"Authorization": f"Bearer {at}"}
    try:
        v = http(f"{API}/videos?part=snippet&id={vid}", headers=H); spend("list")
        if not v.get("items"):
            print("영상을 못 찾음"); save(); return
        snip = v["items"][0]["snippet"]
        owner = snip["channelId"]
        c = http(f"{API}/commentThreads?part=snippet&videoId={vid}&order=time&maxResults=50&textFormat=plainText", headers=H); spend("list")
    except urllib.error.HTTPError as e:
        print(f"읽기 실패 HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}"); save(); return

    name = None
    for th in c.get("items", []):
        top = th["snippet"]["topLevelComment"]["snippet"]
        if top.get("authorChannelId", {}).get("value") == owner:
            continue
        name = clean(top.get("authorDisplayName"))
        if name:
            break
    new = TITLE.format(name=name) if name else EMPTY_TITLE
    print(f"현재 주인: {name or '(없음)'} / 오늘 사용량 {st['used']}")
    if snip["title"] == new:
        print("제목 그대로 → 안 바꿈"); save(); return
    if dry:
        print(f"[시험] 바꿀 제목: {new}"); return

    # snippet 전체를 그대로 돌려보내야 설명·태그가 안 지워진다
    keep = {k: snip[k] for k in ("description", "tags", "categoryId", "defaultLanguage", "defaultAudioLanguage") if k in snip}
    body = json.dumps({"id": vid, "snippet": {**keep, "title": new}}).encode()
    try:
        http(f"{API}/videos?part=snippet", body, {**H, "Content-Type": "application/json"}, "PUT"); spend("update")
        print(f"제목 변경: {new}")
    except urllib.error.HTTPError as e:
        print(f"제목 변경 실패 HTTP {e.code}: {e.read()[:200].decode(errors='ignore')}")
    save()


if __name__ == "__main__":
    main()
