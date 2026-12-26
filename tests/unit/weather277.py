"""277: 날씨 요약 — 남은 낮 시간 기준 하늘, 같은 수면 흐린 쪽, 반올림 2.5→3. 가짜 자료(키·인터넷 불필요).
실행: CITY=유성 python3 tests/unit/weather277.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성")
import weather as w
T = "20261224"
def rows(cat, vals): return [{"fcstDate": T, "fcstTime": t, "category": cat, "fcstValue": v} for t, v in vals]
hours = ["%02d00" % h for h in range(7, 20)]
sky = rows("SKY", [(h, "1" if h < "1200" else "3") for h in hours])          # 오전 맑음 5시간 · 오후 구름많음 8시간
early = rows("TMN", [("0600", "2.5")]) + rows("TMX", [("1500", "8.5")])
base = sky + rows("POP", [(h, "0" if h < "1200" else "20") for h in hours]) + rows("PTY", [(h, "0") for h in hours]) + rows("TMP", [(h, "5") for h in hours])
fails = []
def chk(ok, m): print(("통과 | " if ok else "실패 | ") + m); ok or fails.append(m)
a = w.summarize(T, base, early, "1000")
chk(a["sky"] == "구름 많음", "낮 전체(7~19시) 기준 구름 많음 8시간 > 맑음 5시간 → %s" % a["sky"])
chk(a["lo"] == 3 and a["hi"] == 9, "반올림 2.5→3, 8.5→9 → %s/%s" % (a["lo"], a["hi"]))
chk(a["pop"] == 20, "비 확률 남은 시간 최대 20")
b = w.summarize(T, base, early, "2100")
chk(b["sky"] == "구름 많음", "저녁(남은 낮 없음): 낮 전체 — 8시간 구름 많음")
tie = rows("SKY", [(h, "1" if i % 2 else "3") for i, h in enumerate(hours[:12])]) + rows("POP", [(h, "0") for h in hours]) + rows("TMP", [("1200", "5")])   # 292 v2: 낮 자료 7시간 이상이어야 만듦 → 12시간(맑음 6·구름 6)으로 같은 수 시험
c = w.summarize(T, tie, early, "1200")
chk(c["sky"] == "구름 많음", "같은 수(맑음 6·구름 6)면 더 흐린 쪽")
rain = rows("PTY", [("1600", "1")]) + base   # 먼저 넣은 값이 우선
chk(w.summarize(T, rain, early, "1000")["sky"] == "비", "비 예보가 있으면 비")
for c, g in {"대전동구": (68, 100), "대전중구": (68, 100), "대전서구": (67, 99), "유성": (68, 101), "대덕": (68, 101)}.items():
    chk(w.KMA_GRID.get(c) == g, f"277 v2: {c} 격자 {g}(날씨누리 구 화면과 시간별 24개 일치)")
print("합계: 실패", len(fails)); sys.exit(1 if fails else 0)
