"""278: 인기 도서 — 수집 실패로 지난 목록을 쓰면 기준일도 지난 것(오늘처럼 보이지 않게). 가짜 응답(키·인터넷 불필요).
실행: CITY=유성 LIB_KEY=x python3 tests/unit/books278.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); os.environ.setdefault("LIB_KEY", "x")
import books, lib4
d = tempfile.mkdtemp(); os.chdir(d); os.makedirs("output")
OLD = {"updated_at": "2026-12-01 05:40:00", "lists": [{"key": "kids", "title": "초등 인기 도서", "desc": "", "books": [{"title": "옛책", "rank": 1, "author": "나"}], "as_of": "2026-12-01 05:40:00"}, {"key": "teen", "title": "청소년 인기 도서", "desc": "", "books": [{"title": "청소년옛책", "rank": 1, "author": "나"}]}]}
json.dump(OLD, open("output/books.json", "w"))
CALLS = []
def fake_call(api, **kw):
    CALLS.append(kw)
    if kw.get("from_age") == 8 and kw.get("dtl_region"): raise RuntimeError("서버 오류")   # 초등: 구 조회 실패
    return {"docs": [{"doc": {"bookname": "새책", "authors": "가", "isbn13": "9780000000001", "loan_count": "5"}}]}
lib4.call = fake_call; books.time.sleep = lambda s: None
books.main()
r = json.load(open("output/books.json")); L = {l["key"]: l for l in r["lists"]}
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
chk(L["kids"]["books"][0]["title"] == "옛책", "실패한 목록은 지난 목록 유지")
chk(L["kids"]["as_of"].startswith("2026-12-01"), "지난 목록의 기준일은 지난 날짜 그대로 → %s" % L["kids"]["as_of"])
chk(not any(c.get("from_age") == 8 and not c.get("dtl_region") for c in CALLS), "v2: 구 조회 실패해도 시도 전체(대전 전체)로 대신하지 않음")
chk("teen" not in L, "v2: 청소년 목록 뺌(지난 파일에 있어도 다시 넣지 않음)")
ok_list = [l for k, l in L.items() if k != "kids"]
chk(ok_list and ok_list[0]["as_of"] == r["updated_at"] and ok_list[0]["books"][0]["title"] == "새책", "성공한 목록은 오늘 기준")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
