#!/usr/bin/env python3
"""'좋아요 누르지 마세요' 쇼츠 로봇: 좋아요 수(= 경고 무시한 사람)를 세서 쇼츠 제목에 넣는다.
- 왕좌 로봇과 같은 워크플로에서 10분마다 같이 실행된다.
- 환경변수: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN, NOLIKE_VIDEO_ID (없으면 아무것도 안 함)
- 좋아요 수가 그대로면 아무것도 안 바꾼다 (확인은 1, 제목 바꾸기는 50 씀).
  단계(10·30·50·100·300명)를 넘으면 바로 바꾸고, 같은 단계 안에서 숫자만 바뀌면 30분에 한 번만 바꾼다.
- 하루 사용량을 따로 세서 DAILY_LIMIT을 넘으면 쉰다 (왕좌·픽셀 로봇 몫을 남겨 둠).
로컬 시험: python nolike.py --dry [좋아요수]"""
import datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

API = "https://www.googleapis.com/youtube/v3"
STATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state", "nolike.json")
DAILY_LIMIT = 1200
COST = {"list": 1, "update": 50}
SAME_STAGE_EVERY = 1800

# (최소 좋아요 수, 제목). {n} = 경고 무시한 사람 수
STAGES = [
    (0, "좋아요 누르지 마세요 🚫 아직 다들 말 잘 들음 #shorts"),
    (1, "좋아요 누르지 마세요 🚫 경고 무시: {n}명 #shorts"),
    (10, "좋아요 누르지 말라니까요 😤 경고 무시: {n}명 #shorts"),
    (30, "왜 자꾸 누르세요?? 😤😤 경고 무시: {n}명 #shorts"),
    (50, "클로드 진짜 화났습니다 😡 경고 무시: {n}명 #shorts"),
    (100, "⚠️ 100명 돌파… 클로드가 항복했습니다 🏳️ 경고 무시: {n}명 #shorts"),
    (300, "좋아요 {n}개… 이제 클로드도 좋아요가 좋아졌어요 🥰 #shorts"),
]


def stage(n):
    return max(i for i, (lo, _) in enumerate(STAGES) if n >= lo)


def title(n):
    return STAGES[stage(n)][1].format(n=f"{n:,}")


def http(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    return http("https://oauth2.googleapis.com/token", body, {"Content-Type": "application/x-www-form-urlencoded"})["access_token"]


def main():
    dry = "--dry" in sys.argv
    if dry and len(sys.argv) > 2:          # 계산만 시험
        for a in sys.argv[2:]:
            print(a, "→", title(int(a)))
        return
    vid = os.environ.get("NOLIKE_VIDEO_ID")
    if not vid:
        print("NOLIKE_VIDEO_ID 없음 → 쉼"); return
    today = datetime.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    if st.get("date") != today:
        st = {**st, "date": today, "used": 0}
    if st["used"] + 1 + COST["update"] > DAILY_LIMIT:
        print(f"오늘 사용량 {st['used']} → 쉼"); return

    H = {"Authorization": "Bearer " + access_token()}
    v = http(f"{API}/videos?part=snippet,statistics&id={vid}", headers=H)["items"][0]
    st["used"] += COST["list"]
    n = int(v["statistics"].get("likeCount", 0) or 0)
    sn = v["snippet"]; new = title(n); now = time.time()
    print(f"좋아요(경고 무시) {n}명 / 지금 제목: {sn['title']} / 오늘 사용량 {st['used']}")
    same_stage = st.get("stage") == stage(n)
    if sn["title"] == new:
        print("그대로")
    elif same_stage and now - st.get("set_at", 0) < SAME_STAGE_EVERY:
        print("같은 단계라 30분 안 됨 → 다음에")
    elif dry:
        print("(시험) 바꿀 제목:", new)
    else:
        body = {"id": vid, "snippet": {k: sn[k] for k in ("title", "description", "categoryId", "tags", "defaultLanguage") if k in sn}}
        body["snippet"]["title"] = new
        http(f"{API}/videos?part=snippet", json.dumps(body).encode(), {**H, "Content-Type": "application/json"}, "PUT")
        st["used"] += COST["update"]; st["stage"] = stage(n); st["set_at"] = now
        print("제목 바꿈 →", new)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, "w"), ensure_ascii=False)


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        msg = e.read()[:300]; print("API 오류", e.code, msg)
        # 하루 사용량(10,000) 초과는 고장이 아님: 오후 5시(한국)에 초기화되니 조용히 쉰다
        sys.exit(0 if e.code == 403 and b"quota" in msg else 1)
