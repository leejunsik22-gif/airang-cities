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
# 가상 KOPIS: 목록 · 공연 상세(공연장 번호) · 공연장 상세(주소)
ADDR = {"FC1": "대전광역시 동구 중앙로 1", "FC2": "부산광역시 동구 중앙대로 1", "FC3": "대전광역시 서구 둔산대로 135"}
def kopis_fake(rows, err=None):
    def g(url, q=None, **k):
        if url.startswith(e.KOPIS_DETAIL):
            pid = url.rsplit("/", 1)[1]; return f"<dbs><db><mt20id>{pid}</mt20id><mt10id>FC{pid[-1]}</mt10id></db></dbs>"
        if url.startswith(e.KOPIS_PLACE):
            fid = url.rsplit("/", 1)[1]; return f"<dbs><db><adres>{ADDR[fid]}</adres></db></dbs>"
        if err: return f"<dbs><db><returncode>{err}</returncode><errmsg>SERVICE KEY IS NOT REGISTERED</errmsg></db></dbs>".replace("<db>", "<x>").replace("</db>", "</x>")
        return kopis_xml(rows)
    return g
# KOPIS: 구 코드로 받은 응답에 부산 동구 공연이 섞여도 버림
e.get = kopis_fake([("PF1", "대전 동구 어린이 뮤지컬", "대전 동구 문화원", "대전광역시"), ("PF2", "부산 동구 어린이 뮤지컬", "부산 동구 문화회관", "부산광역시")])
out = e.kopis_events(T)
chk([x["id"] for x in out] == ["KPF1"], "KOPIS 부산 동구 공연 버림·대전 동구 공연 남김")
chk(e.SRC_STATUS.get("kopis") == "정상 1건", "KOPIS 상태 '정상 1건'")
def boom(*a, **k): raise RuntimeError("연결 끊김")
e.get = boom; e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "KOPIS 연결 실패 → '실패'(정상 0건과 구분)")
# v03 ①: 동구 코드 응답에 서구 공연장 공연이 섞여도 버림(공연장 주소로 확인)
e.get = kopis_fake([("PF1", "대전 동구 어린이 뮤지컬", "어느 공연장", "대전광역시"), ("PF3", "서구 어린이 마술", "어느 공연장", "대전광역시")]); e.SRC_STATUS.clear()
chk([x["id"] for x in e.kopis_events(T)] == ["KPF1"], "v03① KOPIS 동구 자료에 섞인 서구 공연장 공연 버림")
# v03 ③: KOPIS 오류 응답은 '실패'
e.get = kopis_fake([], err="02"); e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "v03③ KOPIS 오류 응답(returncode 02) → '실패'")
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
# v03 ②: 법정동 코드 빠짐·주소의 구 불일치 → 버림
e.get = lambda url, q=None, **k: tour_json([it(4, "코드 빠진 축제", "대전광역시 동구 중앙로 2", "", ""),
                                            it(5, "주소는 서구", "대전광역시 서구 동구로 1", "30", "110"),
                                            it(6, "대전 동구 정상", "대전광역시 동구 대전로 3", "30", "110")])
e.SRC_STATUS.clear()
chk([x["id"] for x in e.tour_festivals(T)] == ["T6"], "v03② 관광공사 코드 빠짐·주소 구 불일치 버림")
# v03 ③: 관광공사 오류 결과 코드 → '실패'
e.get = lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "30", "resultMsg": "x"}, "body": {}}})
e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "v03③ 관광공사 오류 결과 코드(30) → '실패'")
e.get = lambda url, q=None, **k: "<OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>"
e.SRC_STATUS.clear()
r = None
try:
    r = e.tour_festivals(T)
except Exception as ex:
    r = "예외"
chk(r == [] and e.SRC_STATUS.get("tour") == "실패", "v03③ 관광공사 XML 오류 응답 → '실패'")
# v03 ④: 정상 0건이면 지난 자료 비움, 실패면 지난 자료와 지난 시각 유지
import tempfile
d = tempfile.mkdtemp(); cwd = os.getcwd(); os.chdir(d); os.makedirs("output")
old = {"city": [{"id": "Kold", "title": "지난 공연", "start": "2026-12-28", "end": "2099-12-31", "src": "kopis", "place": "p", "grade": "", "price": ""},
                {"id": "Told", "title": "지난 축제", "start": "2026-12-28", "end": "2099-12-31", "src": "tour", "place": "p", "grade": "", "price": ""}],
       "lib": [], "src_updated": {"kopis": "2026-12-01 05:00:00", "tour": "2026-12-01 05:00:00"}}
json.dump(old, open("output/events.json", "w"))
for n in ("seoul_culture", "ayac_events", "culture_events", "libcms_events", "seoul_yeyak"):
    setattr(e, n, lambda today: [])
def k0(today): e.SRC_STATUS["kopis"] = "정상 0건"; return []
def t_fail(today): e.SRC_STATUS["tour"] = "실패"; return []
e.kopis_events, e.tour_festivals = k0, t_fail; e.SRC_STATUS.clear()
e.main(); res = json.load(open("output/events.json")); os.chdir(cwd)
ids = [x["id"] for x in res["city"]]
chk("Kold" not in ids, "v03④ KOPIS 정상 0건 → 지난 공연 비움")
chk("Told" in ids and res["src_updated"]["tour"] == "2026-12-01 05:00:00", "v03④ 관광공사 실패 → 지난 축제·지난 갱신 시각 유지")
chk(res["src_updated"]["kopis"] != "2026-12-01 05:00:00" and res["src_status"] == {"kopis": "정상 0건", "tour": "실패"}, "v03④ 정상 출처만 갱신 시각 새로")
chk(e.TOUR_LDONG == "30" and e.TOUR_SGG == "110" and "kopis.or.kr/" in e.KOPIS_API and "www." not in e.KOPIS_API, "대전 동구 코드 30·110, KOPIS 주소")
print("합계: 실패", len(fails))
sys.exit(1 if fails else 0)
