"""293: 학교 일정 '공휴일' 분류 — 학교가 방학을 '공휴일' 종류로 적어도 모든 학교 공통 공휴일로 넣지 않음. 가짜 자료(키·인터넷 불필요).
실행: CITY=유성 NEIS_KEY=x python3 tests/unit/collect293.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); os.environ.setdefault("NEIS_KEY", "가짜")
import collect as c
rows = [{"EVENT_NM": n, "AA_YMD": d, "SBTR_DD_SC_NM": k} for n, d, k in [
    ("겨울방학", "20270111", "공휴일"), ("설날", "20270207", "공휴일"), ("설 연휴", "20270208", "공휴일"), ("대체공휴일", "20270209", "공휴일"),
    ("재량휴업일", "20270302", "공휴일"), ("신정", "20270101", "공휴일"), ("졸업식", "20270205", "해당없음"), ("겨울방학", "20270112", "휴업일"), ("토요휴업일", "20270109", "휴업일")]]
c.call = lambda *a, **k: rows
ev, pub = c.school_events("x", "20270101", "20270301")
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
pn = sorted(p["name"] for p in pub); en = {(e["date"], e["name"]): e["holiday"] for e in ev}
chk(pn == sorted(["설날", "설 연휴", "대체공휴일", "신정"]), f"공통 공휴일은 관공서 공휴일 이름만 → {pn}")
chk(en.get(("2027-01-11", "겨울방학")) is True, "'공휴일' 종류로 적힌 겨울방학은 그 학교만의 쉬는 날(holiday=True)")
chk(en.get(("2027-03-02", "재량휴업일")) is True, "'공휴일' 종류 재량휴업일도 그 학교만의 쉬는 날")
chk(en.get(("2027-02-05", "졸업식")) is False, "일반 일정은 쉬는 날 아님")
chk(("2027-01-09", "토요휴업일") not in en, "토요휴업일은 그대로 뺌")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
