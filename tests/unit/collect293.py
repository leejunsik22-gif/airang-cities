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
chk(pn == sorted(["설날", "설날", "대체공휴일", "1월1일"]), f"공통 공휴일은 관공서 공휴일 이름만·공식 명칭으로(설 연휴→설날, 신정→1월1일) → {pn}")
chk(en.get(("2027-01-11", "겨울방학")) is True, "'공휴일' 종류로 적힌 겨울방학은 그 학교만의 쉬는 날(holiday=True)")
chk(en.get(("2027-03-02", "재량휴업일")) is True, "'공휴일' 종류 재량휴업일도 그 학교만의 쉬는 날")
chk(en.get(("2027-02-05", "졸업식")) is False, "일반 일정은 쉬는 날 아님")
chk(("2027-01-09", "토요휴업일") not in en, "토요휴업일은 그대로 뺌")
# 293 v2(피트 재현): 기념행사·임원선거는 학교 일정으로 남고, 제헌절·노동절은 공통 공휴일
rows[:] = [{"EVENT_NM": n, "AA_YMD": d, "SBTR_DD_SC_NM": k} for n, d, k in [
    ("학생회 임원선거", "20270310", "해당없음"), ("어린이날 기념행사", "20270504", "해당없음"), ("추석맞이 행사", "20270913", "해당없음"),
    ("제헌절", "20270717", "공휴일"), ("노동절", "20270501", "공휴일"), ("어린이 날", "20270505", "공휴일")]]
ev2, pub2 = c.school_events("x", "20270301", "20270930")
pn2 = sorted(p["name"] for p in pub2); en2 = sorted(e["name"] for e in ev2)
chk(pn2 == sorted(["제헌절", "노동절", "어린이날"]), f"제헌절·노동절·'어린이 날'(띄어쓰기) → 공통 공휴일 {pn2}")
chk(en2 == sorted(["학생회 임원선거", "어린이날 기념행사", "추석맞이 행사"]), f"기념행사·임원선거는 학교 일정에 남음 {en2}")
# 293 v3(피트): 이름이 맞아도 날짜가 틀리면 학교 일정에 남음
rows[:] = [{"EVENT_NM": n, "AA_YMD": d, "SBTR_DD_SC_NM": "공휴일"} for n, d in [("어린이날", "20270506"), ("추석", "20270920"), ("어린이날", "20270505"), ("설날", "20270209")]]
ev3, pub3 = c.school_events("x", "20270101", "20271231")
chk(sorted((p["date"], p["name"]) for p in pub3) == [("2027-02-09", "대체공휴일"), ("2027-05-05", "어린이날")], f"날짜 맞는 것만 공통·공식 명칭 {pub3}")
chk(sorted((e["date"], e["name"]) for e in ev3) == [("2027-05-06", "어린이날"), ("2027-09-20", "추석")], f"날짜 틀린 것은 학교 일정 {ev3}")
# 앱 목록과 tools/kr_holidays.json 이 같아야 함
import json, re as _re, os as _os
root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
kh = json.load(open(_os.path.join(root, "tools", "kr_holidays.json"), encoding="utf-8"))
html = open(_os.path.join(root, "app", "index.html"), encoding="utf-8").read()
blk = _re.search(r"const KR_HOLIDAY_NAMES = \{(.*?)\};", html, _re.S).group(1)
appn = dict(_re.findall(r'"(\d{4}-\d\d-\d\d)": "([^"]+)"', blk))
chk(appn == kh["names"] and f'KR_HOLIDAYS_UNTIL = "{kh["until"]}"' in html, f"앱 공휴일 목록 = tools/kr_holidays.json ({len(appn)}일)")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
