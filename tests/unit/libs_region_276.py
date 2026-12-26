#!/usr/bin/env python3
"""276 도서관 지역 섞임 단위 시험 — 가짜 정보나루·표준데이터 응답(외부 호출 0회).

  python3 tests/unit/libs_region_276.py      (저장소 맨 위에서)

12-23 수집 로그 재현: 중구(정보나루 세부지역 25020) 결과에 유성구 '전민도서관'·대덕구 '석봉도서관'이 섞여 온 경우
→ libs.py 가 주소의 구 이름으로 빼는지, 5개 구 모두 같은 규칙으로 도는지, tools/check_region.py 가 섞인 파일을 실패로 잡는지 본다.
가짜 주소는 시험용으로 만든 것이다(실제 도서관 주소와 대조하지 않았음).
276 v2(피트 보완): 주소를 확인할 수 없는 곳도 뺌, 이름+주소 같은 중복 제거.
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

ok = fail = 0


def check(cond, msg):
    global ok, fail
    if cond:
        ok += 1; print("  통과", msg)
    else:
        fail += 1; print("  실패", msg)


def lib(name, addr):
    return {"lib": {"libName": name, "address": addr, "libCode": "1", "tel": "042-000-0000", "operatingTime": "09:00~18:00", "closed": "월", "BookCount": "10"}}


# 구 코드별 가짜 정보나루 응답 (중구에 다른 구 2곳 섞음, 동구에 서구 1곳 섞음)
FAKE_DTL = {
    "25010": [lib("가양도서관", "대전광역시 동구 가양동 1"), lib("둔산가짜도서관", "대전광역시 서구 둔산로 1")],
    "25020": [lib("산성도서관", "대전광역시 중구 산성로 1"), lib("전민도서관", "대전광역시 유성구 전민로 1"),
              lib("석봉도서관", "대전광역시 대덕구 석봉로 1"), lib("동구청로가짜도서관", "대전광역시 중구 동구청로 9"),
              lib("주소없는도서관", "")],
    "25030": [lib("갈마도서관", "대전광역시 서구 갈마로 1")],
    "25040": [lib("노은도서관", "대전광역시 유성구 노은로 1")],
    "25050": [lib("석봉도서관", "대전광역시 대덕구 석봉로 1"), lib("송촌도서관", "대전광역시 대덕구 송촌로 1")],
}
FAKE_ALL = [lib("신탄진가짜도서관", "대전광역시 대덕구 신탄진로 1"), lib("유성가짜도서관", "대전광역시 유성구 대학로 1")]


def run_city(cityname, std_rows):
    os.environ["CITY"] = cityname
    for m in ("city", "lib4", "libs"):
        sys.modules.pop(m, None)
    import lib4
    lib4.KEY = "가짜"
    def call(name, **p):
        rows = FAKE_DTL.get(str(p.get("dtl_region")), []) if "dtl_region" in p else FAKE_ALL
        return {"libs": rows}
    lib4.call = call
    L = importlib.import_module("libs")
    # 표준데이터(std_libs)는 실제 함수를 그대로 돌리고, 네트워크만 가짜 응답으로 바꾼다
    os.environ["WEATHER_KEY"] = "가짜"
    body = json.dumps({"body": {"items": [{"lbrrySe": "공공도서관", "lbrryNm": n, "rdnmadr": a} for n, a in std_rows]}}).encode()
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return body
    L.urllib.request.urlopen = lambda *a, **k: R()
    L._NO_REDIRECT = type("FakeOpener", (), {"open": staticmethod(lambda *a, **k: R())})()   # 292: 표준데이터 호출이 옮기기 차단 열기(_NO_REDIRECT)로 바뀌어 같은 가짜 응답을 여기에도 연결
    tmp = tempfile.mkdtemp(prefix="libs276_")
    cwd = os.getcwd(); os.chdir(tmp)
    try:
        L.main()
        res = json.load(open("output/libs.json", encoding="utf-8"))
    finally:
        os.chdir(cwd)
    return L, res, tmp


# 중구
L, res, tmp = run_city("대전중구", [("중구가짜표준도서관", "대전광역시 중구 대흥로 1")])
names = [x["name"] for x in res["libraries"]]
check("전민도서관" not in names and "석봉도서관" not in names, f"중구: 유성구 전민·대덕구 석봉 빠짐 → {names}")
check("산성도서관" in names and "동구청로가짜도서관" in names, "중구: 중구 주소는 남음('동구청로' 길 이름은 동구로 안 셈)")
check("주소없는도서관" not in names, "중구(276 v2 피트 보완): 주소를 확인할 수 없는 곳은 공개 목록에서 뺌")
check(len(L.DROPPED) == 3 and sorted(w for *_, w in L.DROPPED) == ["다른 구", "다른 구", "주소 확인 불가"], f"중구: 뺀 곳 {len(L.DROPPED)}곳(다른 구 2·주소 확인 불가 1)")

# check_region: 고친 결과(주소 없는 곳까지 뺀 것)는 바로 통과해야 하고,
# 예전처럼 주소 없는 곳이 남은 사본(4곳 중 1곳 = 25%)은 '판정 불가 20% 초과' 규칙으로 실패해야 한다(기존 규칙 유지)
env = dict(os.environ, CITY="대전중구")
cr = os.path.join(ROOT, "tools/check_region.py")
r = subprocess.run([sys.executable, cr, "--dir", os.path.join(tmp, "output")], capture_output=True, text=True, env=env)
check(r.returncode == 0 and "통과" in r.stdout.splitlines()[0], "check_region: 고친 중구 libs.json 통과 · " + r.stdout.strip().splitlines()[0])
gd = tempfile.mkdtemp(prefix="libs276unk_")
unk = dict(res); unk["libraries"] = res["libraries"] + [{"name": "주소없는도서관", "addr": ""}]
json.dump(unk, open(os.path.join(gd, "libs.json"), "w", encoding="utf-8"), ensure_ascii=False)
r = subprocess.run([sys.executable, cr, "--dir", gd], capture_output=True, text=True, env=env)
check(r.returncode == 1 and "판정 불가 1건" in r.stdout, "check_region: 주소 없는 곳이 남은 옛 결과(25%)는 실패 · " + r.stdout.strip().splitlines()[0])

# check_region: 예전처럼 섞인 파일이면 실패해야 함 (옛 코드 결과 재현: 전민·석봉 포함)
bad = dict(res); bad["libraries"] = res["libraries"] + [{"name": "전민도서관", "addr": "대전광역시 유성구 전민로 1"}, {"name": "석봉도서관", "addr": "대전광역시 대덕구 석봉로 1"}]
bd = tempfile.mkdtemp(prefix="libs276bad_"); json.dump(bad, open(os.path.join(bd, "libs.json"), "w", encoding="utf-8"), ensure_ascii=False)
r = subprocess.run([sys.executable, cr, "--dir", bd], capture_output=True, text=True, env=env)
check(r.returncode == 1 and "다른 구·군 주소 2건" in r.stdout, "check_region: 섞인 libs.json(다른 구 2곳/8곳) 실패로 잡음")

# 나머지 4개 구
L, res, _ = run_city("대전동구", [("서구표준도서관", "대전광역시 서구 둔산로 2"), ("동구표준도서관", "대전광역시 동구 중앙로 2")])
names = [x["name"] for x in res["libraries"]]
check(names == ["가양도서관", "동구표준도서관"], f"동구: 서구 주소 2곳 빠짐(정보나루 1곳은 새 주소 검사, 표준 1곳은 기존 in_area) → {names}")
L, res, _ = run_city("대전서구", [])
check([x["name"] for x in res["libraries"]] == ["갈마도서관"], "서구: 그대로 1곳")
L, res, _ = run_city("유성", [])
names = [x["name"] for x in res["libraries"]]
check(names == ["노은도서관", "유성가짜도서관"], f"유성: 주소로 더 찾기는 유성 주소만 → {names}")
L, res, _ = run_city("대덕", [])
names = [x["name"] for x in res["libraries"]]
check(sorted(names) == ["석봉도서관", "송촌도서관", "신탄진가짜도서관"], f"대덕: 석봉은 대덕에 남음 → {names}")

# 276 v2: 중복(이름+주소 같음) — 정보나루와 표준데이터에 띄어쓰기만 다르게 같은 곳이 오면 하나만
FAKE_DTL["25030"] = [lib("갈마도서관", "대전광역시 서구 갈마로 1"), lib("갈마 도서관", "대전광역시 서구  갈마로 1"), lib("둔산도서관", "대전광역시 서구 둔산로 1")]
L, res, _ = run_city("대전서구", [])
names = [x["name"] for x in res["libraries"]]
check(names == ["갈마도서관", "둔산도서관"], f"서구: 이름·주소 같은 중복 1곳 빠짐 → {names}")
check(L.dedupe([{"name": "가", "addr": "대전광역시 서구 1"}, {"name": "가", "addr": "대전광역시 서구 2"}]).__len__() == 2, "이름만 같고 주소가 다르면 둘 다 남김(지점이 다를 수 있음)")

# 276 v2: addr_judge 경계 — 빈 주소·구 이름 없음은 unknown(=뺌), 다른 시·도는 other
os.environ["CITY"] = "대전중구"
for m in ("city", "lib4", "libs"):
    sys.modules.pop(m, None)
L = importlib.import_module("libs")
check(L.addr_judge("") == "unknown" and L.addr_judge("대전광역시 대흥로 1") == "unknown" and L.addr_judge("   ") == "unknown", "빈 주소·구 이름 없는 주소는 확인 불가")
check(L.addr_judge("충청남도 공주시 중동 1") == "other" and L.addr_judge("대전광역시 중구 대흥로 1") == "ok" and L.addr_judge("대전 중구 대흥로 1") == "ok", "다른 시·도는 다른 곳, '대전 중구' 줄임도 우리 구")

# 276 v3: 대덕 안산도서관 · 안산평생학습도서관(같은 주소, 띄어쓰기만 다름) → 안산도서관만
v3 = L.dedupe([{"name": "안산도서관", "addr": "대전광역시 대덕구 계족로663번길 25"},
               {"name": "안산평생학습도서관", "addr": "대전광역시 대덕구 계족로 663번길 25"},
               {"name": "신탄진평생학습도서관", "addr": "대전광역시 대덕구 신탄진동로 64"},
               {"name": "산성도서관", "addr": "대전광역시 중구 산서로62번길 53"},
               {"name": "산성어린이도서관", "addr": "대전광역시 중구 산서로62번길 53"},
               {"name": "가나평생학습도서관", "addr": "대전광역시 서구 1"}, {"name": "가나도서관", "addr": "대전광역시 서구 2"}])
names = [x["name"] for x in v3]
check("안산평생학습도서관" not in names and "안산도서관" in names, "같은 주소 안산평생학습도서관은 빼고 안산도서관만 남김")
check("신탄진평생학습도서관" in names, "짝(신탄진도서관)이 없으면 평생학습도서관 이름도 그대로 남김")
check("산성도서관" in names and "산성어린이도서관" in names, "같은 주소라도 이름이 다른 곳(산성·산성어린이)은 둘 다 남김")
check("가나평생학습도서관" in names and "가나도서관" in names, "주소가 다르면 짝 이름이어도 둘 다 남김")
# 276 v4: 공식 주소로 바로잡기(이름·구가 같을 때만)
_t = L.fix_addr([{"name": "용산도서관", "gu": "유성구", "addr": "대전광역시 유성구 반석로 78(반석동)"}, {"name": "아가랑도서관", "gu": "유성구", "addr": "대전광역시 유성구 반석로 78(반석동)"}, {"name": "용산도서관", "gu": "대덕구", "addr": "x"}])
check(_t[0]["addr"] == "대전광역시 유성구 배울1로 118" and _t[1]["addr"].startswith("대전광역시 유성구 반석로 78") and _t[2]["addr"] == "x", "276 v4 용산도서관 공식 주소 바로잡기·아가랑·다른 구는 그대로")
# 276 v5: 이번에 빠진 도서관은 직전 자료 14일 유지
import json as _j, tempfile as _tf, os as _os
from datetime import datetime as _dt
_d = _tf.mkdtemp(); _pp = _os.path.join(_d, "libs.json")
_j.dump({"libraries": [
    {"name": "용산도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 반석로 78", "seen_at": "2026-12-20"},
    {"name": "옛도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 대학로 1", "seen_at": "2026-11-01"},
    {"name": "남의구도서관", "gu": "", "addr": "충청남도 공주시 중동 1", "seen_at": "2026-12-20"},
    {"name": "관평도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 테크노4로 131", "seen_at": "2026-12-20"}]}, open(_pp, "w"))
_now = _dt(2026, 12, 24, 10, 0, tzinfo=L.KST)
_r = L.carry_over([{"name": "관평도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 테크노4로 131"}], path=_pp, now=_now)
_n = {x["name"]: x for x in _r}
check("용산도서관" in _n and _n["용산도서관"]["seen_at"] == "2026-12-20", "v5: 이번에 빠진 도서관은 직전 자료 유지·마지막 확인일 그대로")
check("옛도서관" not in _n and "남의구도서관" not in _n and len(_r) == 2 and _n["관평도서관"]["seen_at"] == "2026-12-24", "v5: 14일 넘은 곳·다른 구 주소는 유지 안 함, 이번에 온 곳은 오늘 확인")
check(len(L.carry_over([{"name": "a", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 1"}], path=_os.path.join(_d, "없음.json"), now=_now)) == 1, "v5: 직전 파일 없으면 그대로")
# 276 v6: 합친 뒤 중복 제거 다시, 유지한 자료에는 carried 표시
_j.dump({"libraries": [{"name": "관평 도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 테크노4로 131", "seen_at": "2026-12-20"},
                       {"name": "용산도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 반석로 78", "seen_at": "2026-12-20"}]}, open(_pp, "w"))
_r6 = L.dedupe(L.carry_over([{"name": "관평도서관", "gu": L.AREA, "addr": f"대전광역시 {L.AREA} 테크노4로 131", "carried": True}], path=_pp, now=_now))
_n6 = {x["name"]: x for x in _r6}
check(len(_r6) == 2 and _n6["용산도서관"].get("carried") is True and "carried" not in _n6["관평도서관"], "v6: 합친 뒤 중복 제거(띄어쓰기만 다른 관평 1곳), 유지한 곳만 carried 표시")
print(f"libs_region_276: 통과 {ok} / 실패 {fail}")
sys.exit(1 if fail else 0)
