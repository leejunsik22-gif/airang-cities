"""292: 오늘 최저기온 — 12-25 재현(05시 발표엔 TMN 없음 + 밤에 기온 급강하). 가짜 자료(키·인터넷 불필요).
실행: CITY=유성 python3 tests/unit/weather292.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성")
import weather as w
T = "20261225"
def rows(cat, vals, d=T): return [{"fcstDate": d, "fcstTime": t, "category": cat, "fcstValue": v} for t, v in vals]
hrs = lambda a, b: ["%02d00" % h for h in range(a, b + 1)]
# 12-25 모양: 아침 1~2도, 낮 5도, 밤 찬 공기로 23시 -6도
tmp_day = [(h, {6: "1", 7: "1", 8: "2", 9: "3"}.get(int(h[:2]), "5")) for h in hrs(6, 17)] + [("1800", "2"), ("1900", "0"), ("2000", "-2"), ("2100", "-4"), ("2200", "-5"), ("2300", "-6")]
common = rows("SKY", [(h, "4") for h in hrs(7, 19)]) + rows("POP", [(h, "30") for h in hrs(7, 19)]) + rows("PTY", [(h, "0") for h in hrs(7, 19)])
rel05 = common + rows("TMP", tmp_day) + rows("TMX", [("1500", "5")])               # 05시 발표: 오늘 TMN 없음
rel02 = common + rows("TMP", [("0300", "2"), ("0600", "1")] + tmp_day) + rows("TMN", [("0600", "1")]) + rows("TMX", [("1500", "5")])   # 02시 발표: 하늘·비 확률은 하루 전체 있음
rel17 = rows("TMP", [(h, v) for h, v in tmp_day if h >= "1800"]) + rows("SKY", [("1800", "1")])   # 17시 발표: 오늘 남은 밤만
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
a = w.summarize(T, rel05, rel02, "0757")
chk(a["lo"] == 1, "07:57 수집(최신 05시 + 02시): 최저 1도(02시 TMN) → %s" % a["lo"])
b = w.summarize(T, rel17, rel02, "1720")
chk(b["lo"] == 1 and b["hi"] == 5, "17:20 수집(최신 17시 + 02시): 최저 1·최고 5 — 밤 -6도가 최저로 안 나옴 → %s/%s" % (b["lo"], b["hi"]))
c = w.summarize(T, rel05, [], "0757")
chk(c is None, "292 v3: 02시 발표를 못 받아 오늘 TMN 이 없으면 시간별 기온으로 대신하지 않고 만들지 않음 → %s" % c)
c2 = w.summarize(T, common + rows("TMP", [("0700", "7"), ("1300", "11")]), [], "1300")
chk(c2 is None, "피트 재현③: 하늘·비 충분 + 기온 2건(7·11)뿐, TMN·TMX 없음 → 만들지 않음 → %s" % c2)
d = w.summarize(T, rel17, [], "1720")
chk(d is None, "02시 발표가 없으면(17시 발표만) 만들지 않음(직전 공개본 유지) → %s" % d)
# 옛 계산(하루 전체 최저)이었다면 -6 이 나오는 자료인지 확인(재현성)
chk(min(float(v) for _, v in tmp_day) == -6, "재현 자료: 하루 전체 최저는 -6(옛 계산이 내던 값)")
src = open(w.__file__, encoding="utf-8").read()
chk('forecast(nx, ny, today, "0200")' in src and 'early_bt = "0500"' not in src, "수집: 늘 02시 발표를 함께 받음(05시 우선 가정 제거)")
# 292 v2(피트 독립 시험 재현): 불완전 자료
e = w.summarize(T, rows("TMP", [("0800", "11"), ("1300", "4")]), [], "1300")
chk(e is None, "피트 재현①: 아침 11·낮 4 만 옴(최저>최고) → 만들지 않음 → %s" % e)
f = w.summarize(T, rows("TMP", [("0800", "1"), ("1300", "5")]), [], "1300")
chk(f is None, "피트 재현②: 하늘·비 자료 없이 기온만 옴 → '맑음·0%%' 로 만들지 않음 → %s" % f)
g = w.summarize(T, rows("SKY", [(h, "1") for h in hrs(7, 9)]) + rows("POP", [(h, "0") for h in hrs(7, 9)]) + rows("TMP", tmp_day) + rows("TMN", [("0600", "1")]) + rows("TMX", [("1500", "5")]), [], "0900")
chk(g is None, "낮 하늘 자료가 13시간 중 3시간뿐 → 만들지 않음 → %s" % g)
chk(w.summarize(T, rel05, rel02, "0757") is not None, "정상 자료(낮 13시간)는 그대로 만듦")
chk(all(u.startswith("https://") for u in (w.FCST, w.AIR_FC, w.AIR_NOW)), "292 v4(피트 보안 지적): 기상청·에어코리아 주소가 모두 https(인증키 암호화 전송)")
chk('air.get("pm10", air.get("pm25"))' not in src and '"pm10": air.get("pm10", "")' in src, "292(피트): 미세먼지·초미세먼지 등급을 서로 대신 넣지 않음")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
