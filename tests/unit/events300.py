"""300: 행사 — 다른 시·도 자료 차단, 실패와 정상 0건 구분 (가상 응답, 네트워크 안 씀)"""
import sys, os, json
from datetime import date
os.environ["CITY"] = "대전동구"; os.environ["KOPIS_KEY"] = "x"; os.environ["TOUR_KEY"] = "x"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import events as e
fails = []
def chk(ok, msg): print(("통과 | " if ok else "실패 | ") + msg); (None if ok else fails.append(msg))
T = date(2026, 12, 27)
def kopis_xml(rows):
    db = "".join(f"<db><mt20id>{i}</mt20id><prfnm>{n}</prfnm><prfpdfrom>2026.12.28</prfpdfrom><prfpdto>2026.12.30</prfpdto><fcltynm>{p}</fcltynm><area>{a}</area><genrenm>뮤지컬</genrenm></db>" for i, n, p, a in rows)
    return f"<dbs>{db}</dbs>"
# KOPIS: 구 코드로 받은 응답에 부산 동구 공연이 섞여도 버림
e.get = lambda url, q=None, **k: kopis_xml([("PF1", "대전 동구 어린이 뮤지컬", "대전 동구 문화원", "대전광역시"), ("PF2", "부산 동구 어린이 뮤지컬", "부산 동구 문화회관", "부산광역시")])
out = e.kopis_events(T)
chk([x["id"] for x in out] == ["KPF1"], "KOPIS 부산 동구 공연 버림·대전 동구 공연 남김")
chk(e.SRC_STATUS.get("kopis") == "정상 1건", "KOPIS 상태 '정상 1건'")
def boom(*a, **k): raise RuntimeError("연결 끊김")
e.get = boom; e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "KOPIS 연결 실패 → '실패'(정상 0건과 구분)")
e.get = lambda url, q=None, **k: kopis_xml([]); e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "정상 0건", "KOPIS 빈 응답 → '정상 0건'")
# 관광공사: 부산 동구 축제 차단
def tour_json(items): return json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": {"item": items}}}})
it = lambda cid, t, addr, r, g: {"contentid": cid, "title": t, "addr1": addr, "eventstartdate": "20261228", "eventenddate": "20261231", "lDongRegnCd": r, "lDongSignguCd": g}
e.get = lambda url, q=None, **k: tour_json([it(1, "대전 동구 겨울 축제", "대전광역시 동구 중앙로 1", "30", "110"),
                                            it(2, "부산 동구 겨울 축제", "부산광역시 동구 중앙대로 1", "26", "110"),
                                            it(3, "대전 중구 축제", "대전광역시 중구 대종로 1", "30", "140")])
e.SRC_STATUS.clear(); out = e.tour_festivals(T)
chk([x["id"] for x in out] == ["T1"], "관광공사 부산 동구·대전 중구 버림, 대전 동구만 남김")
chk(e.SRC_STATUS.get("tour") == "정상 1건", "관광공사 상태 '정상 1건'")
e.get = boom; e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "관광공사 연결 실패 → '실패'")
chk(e.TOUR_LDONG == "30" and e.TOUR_SGG == "110" and "kopis.or.kr/" in e.KOPIS_API and "www." not in e.KOPIS_API, "대전 동구 코드 30·110, KOPIS 주소")
print("합계: 실패", len(fails))
sys.exit(1 if fails else 0)
