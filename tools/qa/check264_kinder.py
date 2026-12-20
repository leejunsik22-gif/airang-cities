"""264 읽기 전용: 새 KINDER_KEY 로 유치원알리미 기본현황(basicInfo2) 대전 5개 구 각 1회 호출(키 원문 출력 안 함, 자료 저장 안 함)."""
import json, os, re, urllib.parse, urllib.request
k = os.environ.get("KINDER_KEY", "")
print("KINDER_KEY 있음:", bool(k))
for code, gu in [("30110", "동구"), ("30140", "중구"), ("30170", "서구"), ("30200", "유성구"), ("30230", "대덕구")]:
    p = {"key": k, "sidoCode": "30", "sggCode": code, "pageCnt": 1000, "currentPage": 1}
    try:
        with urllib.request.urlopen("https://e-childschoolinfo.moe.go.kr/api/notice/basicInfo2.do?" + urllib.parse.urlencode(p), timeout=60) as r:
            t = r.read().decode("utf-8", "replace")
    except Exception as e:
        t = "오류 " + str(e)[:100]
    if k: t = t.replace(k, "<키>")
    try:
        b = json.loads(t); rows = b.get("kinderInfo") or []
        print(f"{gu}: status={b.get('status')} 건수={len(rows)} 예시={[x.get('kindername') for x in rows[:3]]}")
    except Exception:
        print(gu, "응답:", re.sub(r"\s+", " ", t)[:200])
