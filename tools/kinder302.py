"""[클로드] 302 유치원알리미 새 키 확인 — 키 원문·주소 출력 없음. 지문(SHA-256 앞 4자리)과 구별 유치원 수만."""
import os, hashlib, json, urllib.parse, urllib.request
K = os.environ.get("KINDER_KEY", "").strip()
print("KINDER_KEY 길이", len(K), "· 지문", hashlib.sha256(K.encode()).hexdigest()[:4], flush=True)
for name, code in (("동구", 30110), ("중구", 30140), ("서구", 30170), ("유성구", 30200), ("대덕구", 30230)):
    q = urllib.parse.urlencode({"key": K, "sidoCode": 30, "sggCode": code, "pageCnt": 1000, "currentPage": 1})
    try:
        d = json.loads(urllib.request.urlopen(urllib.request.Request("https://e-childschoolinfo.moe.go.kr/api/notice/basicInfo2.do?" + q, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8"))
        st = str(d.get("status"))[:20]; n = len(d.get("kinderInfo") or [])
        print(f"{name}: 상태 {st} · 유치원 {n}곳", flush=True)
    except Exception as e:
        print(f"{name}: 연결 오류 {type(e).__name__}", flush=True)
