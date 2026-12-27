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
# v04 ①: 공연장 상세가 빈·오류 응답이면 '실패'(정상 0건 아님)
ADDR["FC9"] = ""
e.get = kopis_fake([("PF9", "주소 안 나오는 공연", "어느 공연장", "대전광역시")]); e.SRC_STATUS.clear(); e._PLACE_ADDR.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "v04① KOPIS 공연장 상세 빈 응답 → '실패'")
# v04 ②: 구 이름 끝 경계('대전광역시 동구로 …'는 동구 아님)
ADDR["FC8"] = "대전광역시 동구로 99"
e.get = kopis_fake([("PF8", "경계 시험", "어느 공연장", "대전광역시")]); e.SRC_STATUS.clear(); e._PLACE_ADDR.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "정상 0건", "v04② KOPIS 주소 '대전광역시 동구로…' → 동구 아님")
# v04 ③: 2쪽 오류 응답도 '실패'
page_rows = [(f"PA{i:03d}1", f"공연{i}", "어느 공연장", "대전광역시") for i in range(100)]
def two_pages(url, q=None, **k):
    if url.startswith(e.KOPIS_DETAIL) or url.startswith(e.KOPIS_PLACE): return kopis_fake([])(url, q)
    return kopis_xml(page_rows) if (q or {}).get("cpage") == 1 else "<dbs><x><returncode>99</returncode><errmsg>ERR</errmsg></x></dbs>"
e.get = two_pages; e.SRC_STATUS.clear(); e._PLACE_ADDR.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "v04③ KOPIS 2쪽 오류 응답 → '실패'(1쪽 100건으로 기록 안 함)")
# v03 ③: KOPIS 오류 응답은 '실패'
e.get = kopis_fake([], err="02"); e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "v03③ KOPIS 오류 응답(returncode 02) → '실패'")
e.get = lambda url, q=None, **k: kopis_xml([]); e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "정상 0건", "KOPIS 빈 응답 → '정상 0건'")
# 관광공사: 부산 동구 축제 차단
def tour_json(items): return json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": {"item": items}, "totalCount": len(items)}}})
it = lambda cid, t, addr, r, g: {"contentid": cid, "title": t, "addr1": addr, "eventstartdate": "20261228", "eventenddate": "20261231", "lDongRegnCd": r, "lDongSignguCd": g}
e.get = lambda url, q=None, **k: tour_json([it(1, "대전 동구 겨울 축제", "대전광역시 동구 중앙로 1", "30", "110"),
                                            it(2, "부산 동구 겨울 축제", "부산광역시 동구 중앙대로 1", "26", "110"),
                                            it(3, "대전 중구 축제", "대전광역시 중구 대종로 1", "30", "140")])
e.SRC_STATUS.clear(); out = e.tour_festivals(T)
chk([x["id"] for x in out] == ["T1"], "관광공사 부산 동구·대전 중구 버림, 대전 동구만 남김")
chk(e.SRC_STATUS.get("tour") == "정상 1건", "관광공사 상태 '정상 1건'")
e.get = boom; e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "관광공사 연결 실패 → '실패'")
# 303: 아이·가족에 맞지 않는 축제(맨몸마라톤)는 뺌
e.get = lambda url, q=None, **k: tour_json([it(11, "2027 선양 맨몸마라톤", "대전광역시 동구 중앙로 1", "30", "110"), it(12, "대전 동구 가족 눈썰매 축제", "대전광역시 동구 중앙로 2", "30", "110")]); e.SRC_STATUS.clear()
chk([x["id"] for x in e.tour_festivals(T)] == ["T12"], "303 관광공사 '맨몸마라톤' 제외 · 가족 축제는 남김")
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
# v04 ②·③: 관광공사 주소 경계 · 응답 구조
e.get = lambda url, q=None, **k: tour_json([it(7, "경계", "대전광역시 동구로 7", "30", "110")]); e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "정상 0건", "v04② 관광공사 주소 '대전광역시 동구로…' → 버림")
for bad, nm in ((json.dumps({"response": {"header": {"resultCode": "0000"}}}), "body 없음"),
                (json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": {"item": "x"}}}}), "item 이 글자"),
                (json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": ["x"]}}}), "items 가 목록"),
                (json.dumps([1, 2]), "최상위가 목록")):
    e.get = (lambda b: (lambda url, q=None, **k: b))(bad); e.SRC_STATUS.clear()
    chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", f"v04③ 관광공사 구조 오류({nm}) → '실패'")
e.get = lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": "", "totalCount": 0}}}); e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "정상 0건", "관광공사 정상 빈 응답(items '') → '정상 0건'")
# v05(피트 v04): KOPIS HTML 오류 화면 · 관광공사 전체 건수와 받은 자료 수 불일치 → '실패'
HTML = "<html><head><title>오류</title></head><body><p>서비스 점검 중</p></body></html>"
e.get = lambda url, q=None, **k: HTML; e.SRC_STATUS.clear()
chk(e.kopis_events(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "v05 KOPIS HTML 오류 화면 → '실패'")
e.get = lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": "", "totalCount": 1}}}); e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "v05 관광공사 전체 1건인데 자료 비어 있음 → '실패'")
e.get = lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": "", "totalCount": "x"}}}); e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "v05 관광공사 전체 건수가 숫자 아님 → '실패'")
for tc, nm in (("", "빈 값"), (None, "null")):
    e.get = (lambda v: (lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": "", "totalCount": v}}})))(tc); e.SRC_STATUS.clear()
    chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", f"피트 권고: 관광공사 전체 건수 {nm} → '실패'")
e.get = lambda url, q=None, **k: json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": ""}}}); e.SRC_STATUS.clear()
chk(e.tour_festivals(T) == [] and e.SRC_STATUS.get("tour") == "실패", "피트 권고: 관광공사 전체 건수 없음 → '실패'")
KOPIS_REAL, TOUR_REAL = e.kopis_events, e.tour_festivals
# v03 ④: 정상 0건이면 지난 자료 비움, 실패면 지난 자료와 지난 시각 유지
import tempfile
d = tempfile.mkdtemp(); cwd = os.getcwd(); os.chdir(d); os.makedirs("output")
old = {"city": [{"id": "Kold", "title": "지난 공연", "start": "2026-12-28", "end": "2099-12-31", "src": "kopis", "place": "p", "grade": "", "price": ""},
                {"id": "Told", "title": "지난 축제", "start": "2026-12-28", "end": "2099-12-31", "src": "tour", "place": "p", "grade": "", "price": ""}],
       "lib": [], "src_updated": {"kopis": "2026-12-01 05:00:00", "tour": "2026-12-01 05:00:00"}}
json.dump(old, open("output/events.json", "w"))
e._SIDO["events_tour"] = True   # main 시험은 관광공사도 도는 지역으로(대전 설정 false 는 아래 303 시험에서 따로)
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
# v05: 위 두 경우를 실제 함수로 main 에서 돌려도 지난 자료·지난 시각 유지
os.chdir(d); json.dump(old, open("output/events.json", "w"))
def fake_v05(url, q=None, **k):
    return HTML if "kopis" in url else json.dumps({"response": {"header": {"resultCode": "0000"}, "body": {"items": "", "totalCount": 1}}})
e.kopis_events, e.tour_festivals = KOPIS_REAL, TOUR_REAL; e.get = fake_v05; e.SRC_STATUS.clear()
e.main(); res = json.load(open("output/events.json")); os.chdir(cwd)
ids = [x["id"] for x in res["city"]]
chk("Kold" in ids and "Told" in ids, "v05 main: KOPIS HTML·관광공사 건수 불일치 → 지난 공연·축제 2건 유지")
chk(res["src_updated"] == old["src_updated"] and res["src_status"] == {"kopis": "실패", "tour": "실패"}, "v05 main: 두 출처 '실패' · 갱신 시각 그대로")
chk(res["updated_at"] == "", "303 main: 모든 출처 실패 → 갱신 시각 새로 안 씀(지난 값 없으면 빈 값 → gate 필수값에서 막힘)")
# 303: 지난 갱신 시각이 있으면 그대로
os.chdir(d); old2 = dict(old, updated_at="2026-12-20 05:00:00"); json.dump(old2, open("output/events.json", "w")); e.SRC_STATUS.clear()
e.main(); res2 = json.load(open("output/events.json")); os.chdir(cwd)
chk(res2["updated_at"] == "2026-12-20 05:00:00", "303 main: 모든 출처 실패 → 지난 갱신 시각 유지")
# 303: 대전 설정 events_tour=false → 관광공사 안 부름, KOPIS 만
e._SIDO["events_tour"] = False
called = []
e.tour_festivals = lambda today: called.append(1) or []
def k1(today): e.SRC_STATUS["kopis"] = "정상 0건"; return []
e.kopis_events = k1; e.SRC_STATUS.clear()
os.chdir(d); json.dump(old2, open("output/events.json", "w")); e.main(); res3 = json.load(open("output/events.json")); os.chdir(cwd)
chk(called == [] and "tour" not in res3["src_status"] and res3["updated_at"] != "2026-12-20 05:00:00", "303 events_tour=false → 관광공사 안 부름 · KOPIS 정상이면 시각 새로")
# 303 v03: 키가 없으면 '실패'
K0, T0 = e.KOPIS_KEY, e.TOUR_KEY
e.KOPIS_KEY = ""; e.SRC_STATUS.clear(); chk(KOPIS_REAL(T) == [] and e.SRC_STATUS.get("kopis") == "실패", "303 v03 KOPIS 키 없음 → '실패'")
e.TOUR_KEY = ""; e.SRC_STATUS.clear(); chk(TOUR_REAL(T) == [] and e.SRC_STATUS.get("tour") == "실패", "303 v03 관광공사 키 없음 → '실패'")
e.KOPIS_KEY, e.TOUR_KEY = K0, T0
# 303 v03: 키 없음 → main 에서 갱신 시각 유지
e.kopis_events = KOPIS_REAL; e.KOPIS_KEY = ""; e.SRC_STATUS.clear()
os.chdir(d); json.dump(old2, open("output/events.json", "w")); e.main(); res4 = json.load(open("output/events.json")); os.chdir(cwd)
chk(res4["updated_at"] == "2026-12-20 05:00:00" and res4["src_status"] == {"kopis": "실패"}, "303 v03 KOPIS 키 없음 → 갱신 시각 유지·상태 '실패'")
# 303 v03: events_tour=false 면 지난 관광공사 자료(Told)를 다시 싣지 않음, 지난 KOPIS(Kold)는 실패라 유지
ids4 = [x["id"] for x in res4["city"]]
chk("Told" not in ids4 and "Kold" in ids4, "303 v03 관광공사 끈 지역 → 지난 관광공사 자료 뺌 · KOPIS 실패라 지난 공연 유지")
e.KOPIS_KEY = K0
# 303 v04: 예기치 않은 오류 · 상태 안 남김 → '실패'
def kboom(today): raise ValueError("뜻밖의 오류")
e.kopis_events = kboom; e.SRC_STATUS.clear()
os.chdir(d); json.dump(old2, open("output/events.json", "w")); e.main(); r5 = json.load(open("output/events.json")); os.chdir(cwd)
chk(r5["src_status"].get("kopis") == "실패" and r5["updated_at"] == "2026-12-20 05:00:00", "303 v04 KOPIS 뜻밖의 오류 → '실패'·갱신 시각 유지")
e.kopis_events = lambda today: []; e.SRC_STATUS.clear()
os.chdir(d); json.dump(old2, open("output/events.json", "w")); e.main(); r6 = json.load(open("output/events.json")); os.chdir(cwd)
chk(r6["src_status"].get("kopis") == "실패" and r6["updated_at"] == "2026-12-20 05:00:00", "303 v04 KOPIS 상태 안 남기고 끝남 → '실패'·갱신 시각 유지")
e.kopis_events = KOPIS_REAL
# 303: '술' 오탐 고침
for w, want in (("어린이 마술쇼", False), ("미술 체험", False), ("예술의전당 가족 음악회", False), ("과학기술 체험", False), ("가족 맥주 축제", True), ("전통주 술 시음회", True)):
    chk(bool(e.NOT_KID.search(w)) == want, f"303 NOT_KID '{w}' → {'제외' if want else '남김'}")
print("합계: 실패", len(fails))
sys.exit(1 if fails else 0)
