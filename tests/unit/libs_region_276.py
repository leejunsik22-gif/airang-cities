#!/usr/bin/env python3
"""276 도서관 지역 섞임 단위 시험 — 가짜 정보나루·표준데이터 응답(외부 호출 0회).

  python3 tests/unit/libs_region_276.py      (저장소 맨 위에서)

12-23 수집 로그 재현: 중구(정보나루 세부지역 25020) 결과에 유성구 '전민도서관'·대덕구 '석봉도서관'이 섞여 온 경우
→ libs.py 가 주소의 구 이름으로 빼는지, 5개 구 모두 같은 규칙으로 도는지, tools/check_region.py 가 섞인 파일을 실패로 잡는지 본다.
가짜 주소는 시험용으로 만든 것이다(실제 도서관 주소와 대조하지 않았음).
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
check("주소없는도서관" in names, "중구: 주소 없는 곳은 판정 불가로 남기고 로그에 표시")
check(len(L.DROPPED) == 2, f"중구: 뺀 곳 {len(L.DROPPED)}곳")

# check_region: 고친 결과 — 주소 없는 1곳(4곳 중 25%)은 '판정 불가 20% 초과' 규칙으로 실패해야 하고(기존 규칙 유지),
# 주소 없는 곳을 뺀 사본은 통과해야 한다
env = dict(os.environ, CITY="대전중구")
cr = os.path.join(ROOT, "tools/check_region.py")
r = subprocess.run([sys.executable, cr, "--dir", os.path.join(tmp, "output")], capture_output=True, text=True, env=env)
check(r.returncode == 1 and "판정 불가 1건" in r.stdout, "check_region: 주소 없는 곳 비율 25%면 실패(기존 20% 규칙) · " + r.stdout.strip().splitlines()[0])
gd = tempfile.mkdtemp(prefix="libs276good_")
good = dict(res); good["libraries"] = [x for x in res["libraries"] if x.get("addr")]
json.dump(good, open(os.path.join(gd, "libs.json"), "w", encoding="utf-8"), ensure_ascii=False)
r = subprocess.run([sys.executable, cr, "--dir", gd], capture_output=True, text=True, env=env)
check(r.returncode == 0 and "통과" in r.stdout.splitlines()[0], "check_region: 고친 중구 libs.json(주소 있는 곳만) 통과 · " + r.stdout.strip().splitlines()[0])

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

print(f"libs_region_276: 통과 {ok} / 실패 {fail}")
sys.exit(1 if fail else 0)
