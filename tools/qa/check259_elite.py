"""259 읽기 전용: 특목고 분류 의심 학교의 나이스 고교 구분 값 확인(시험 가지 전용)."""
import json, os, urllib.parse, urllib.request
KEY = os.environ.get("NEIS_KEY", "")
for n in ["공군항공과학고등학교", "울산스포츠과학고등학교", "전남생명과학고등학교", "대전동신과학고등학교", "부산일과학고등학교", "전남미래국제고등학교", "국제고등학교", "인천하늘고등학교"]:
    p = {"Type": "json", "pIndex": 1, "pSize": 5, "SCHUL_NM": n, "KEY": KEY}
    d = json.loads(urllib.request.urlopen("https://open.neis.go.kr/hub/schoolInfo?" + urllib.parse.urlencode(p), timeout=40).read())
    for r in (d["schoolInfo"][1]["row"] if "schoolInfo" in d else []):
        print("학교", json.dumps({k: r.get(k) for k in ("SCHUL_NM", "LCTN_SC_NM", "SCHUL_KND_SC_NM", "HS_SC_NM", "SPCLY_PURPS_HS_ORD_NM", "HS_GNRL_BUSNS_SC_NM", "FOND_SC_NM")}, ensure_ascii=False))
