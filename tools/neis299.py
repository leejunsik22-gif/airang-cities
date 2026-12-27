"""[클로드] 299 원문 대조 — 나이스 학교기본정보(교육부 공식)에서 학교 구분값만 출력. 키 출력 없음."""
import os, json, urllib.parse, urllib.request, time
K = os.environ.get("NEIS_KEY", "").strip()
L = ["공군항공과학고등학교", "울산스포츠과학고등학교", "전남생명과학고등학교", "강원외국어고등학교", "진주외국어고등학교",
     "국제고등학교", "전남미래국제고등학교", "대전과학고등학교", "대전동신과학고등학교", "대전외국어고등학교", "대전대성고등학교", "대전대신고등학교"]
for n in L:
    q = urllib.parse.urlencode({"KEY": K, "Type": "json", "pIndex": 1, "pSize": 20, "SCHUL_NM": n})
    try:
        d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/schoolInfo?" + q, timeout=25).read().decode())
        rows = [r for part in d.get("schoolInfo", []) for r in part.get("row", [])]
    except Exception as e:
        print(n, "| 조회 실패", type(e).__name__, flush=True); continue
    rows = [r for r in rows if r.get("SCHUL_NM") == n]
    if not rows: print(n, "| 나이스에 없음", flush=True)
    for r in rows:
        print(" | ".join([r.get("SCHUL_NM",""), r.get("LCTN_SC_NM",""), "구분=" + (r.get("HS_SC_NM") or "-"), "계열=" + (r.get("SPCLY_PURPS_HS_ORD_NM") or "-"), r.get("FOND_SC_NM",""), "학교종류=" + (r.get("SCHUL_KND_SC_NM") or "")]), flush=True)
        if n.startswith("대전"):
            print("   표시항목 | 주소=" + " ".join(((r.get("ORG_RDNMA") or "") + " " + (r.get("ORG_RDNDA") or "")).split()) + " | 전화=" + (r.get("ORG_TELNO") or "") + " | 홈페이지=" + (r.get("HMPG_ADRES") or "").strip() + " | 남녀=" + (r.get("COEDU_SC_NM") or "") + " | 주야=" + (r.get("ENE_BFE_SEHF_SC_NM") or ""), flush=True)
    time.sleep(0.3)
