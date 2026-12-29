#!/usr/bin/env python3
"""314 구끼리 섞임 단위 시험 — 외부 호출 0회, 가짜 주소만 씀.

  python3 tests/unit/gu_mix_314.py      (저장소 맨 위에서)

① city.sgg_token / same_sgg: '서구' 가 '달서구'·'강서구' 에 부분 일치하지 않는지
② hospitals.keep_my_sgg: 국립중앙의료원 Q1='서구' 응답에 달서구가 섞여 와도 빼는지(대구 서구·부산 서구·울산 울주)
③ tools/check_region.py: 같은 시·도 다른 구 섞임 >5% 실패(격리), 2~5% 경고(통과), 2% 이하 통과, 도서관·유치원은 1건도 실패(기존)
④ 대전 5개 구: 운영 data/ 를 수정 전 판정 결과(아래 고정값)와 같게 다시 판정하는지 — 실패(격리) 0
가짜 주소는 시험용으로 만든 것이다(실제 기관 주소와 대조하지 않았음).
"""
import importlib, json, os, subprocess, sys, tempfile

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


def load(cityname, *mods):
    os.environ["CITY"] = cityname
    for m in ("city",) + mods:
        sys.modules.pop(m, None)
    return [importlib.import_module(m) for m in ("city",) + mods]


print("① 시·도 다음 낱말 정확 일치")
c, = load("대구서구")
check(c.sgg_token("대구광역시 달서구 월배로 1") == "달서구", "대구광역시 달서구 → 달서구")
check(c.same_sgg("대구광역시 달서구 월배로 1") is False, "대구 서구 기준 달서구 = 다른 구")
check(c.same_sgg("대구광역시 서구 국채보상로 1") is True, "대구 서구 기준 서구 = 우리 구")
check(c.same_sgg("대구 서구 국채보상로 1") is True, "짧은 시·도 이름 '대구 서구'도 우리 구")
check(c.same_sgg("국채보상로 1") is None, "시·도 이름 없는 주소 = 판정 불가")
c, = load("부산서구")
check(c.same_sgg("부산광역시 강서구 명지동 1") is False, "부산 서구 기준 강서구 = 다른 구")
check(c.same_sgg("부산광역시 서구 구덕로 1") is True, "부산 서구 기준 서구 = 우리 구")
c, = load("대전서구")
check(c.same_sgg("대전광역시 유성구 대학로 1") is False and c.same_sgg("대전광역시 서구 둔산로 1") is True, "대전 서구: 유성구 다른 구 / 서구 우리 구")

print("② 병원 수집기 거름")
for cityname, mine, others in (("대구서구", "서구", ["달서구"] * 8), ("부산서구", "서구", ["강서구"] * 5), ("울주", "울주군", ["남구"] * 3)):
    c, h = load(cityname, "hospitals")
    sido = c.SIDO["full"]
    items = [{"dutyAddr": f"{sido} {mine} 가짜로 {i}", "hpid": f"A{i}"} for i in range(10)] + \
            [{"dutyAddr": f"{sido} {g} 가짜로 {i}", "hpid": f"B{i}"} for i, g in enumerate(others)] + [{"dutyAddr": "", "hpid": "C0"}]
    kept = h.keep_my_sgg(items, "시험")
    ids = {it["hpid"] for it in kept}
    check(len(kept) == 11 and not any(i.startswith("B") for i in ids) and "C0" in ids, f"{cityname}: 우리 구 10 + 판정 불가 1 남기고 다른 구 {len(others)} 뺌")
for cityname, gu in (("대전동구", "동구"), ("대전중구", "중구"), ("대전서구", "서구"), ("유성", "유성구"), ("대덕", "대덕구")):
    c, h = load(cityname, "hospitals")
    items = [{"dutyAddr": f"대전광역시 {gu} 가짜로 {i}", "hpid": str(i)} for i in range(20)]
    check(len(h.keep_my_sgg(items, "시험")) == 20, f"대전 {gu}: 우리 구 주소 20곳 모두 남음(뺀 것 0)")

print("③ 지역 검사 기준(>5% 실패, 2~5% 경고, 2% 이하 통과)")


def run_check(cityname, files):
    d = tempfile.mkdtemp()
    for fn, obj in files.items():
        json.dump(obj, open(os.path.join(d, fn), "w", encoding="utf-8"), ensure_ascii=False)
    rep = os.path.join(d, "_r.json")
    subprocess.run([sys.executable, "tools/check_region.py", "--dir", d, "--report", rep], cwd=ROOT, env=dict(os.environ, CITY=cityname), capture_output=True)
    return json.load(open(rep, encoding="utf-8"))["files"]


def acas(n_mine, n_other, mine="서구", other="달서구", sido="대구광역시"):
    return {"academies": [{"n": f"학원{i}", "a": f"{sido} {mine} 가짜로 {i}"} for i in range(n_mine)] +
            [{"n": f"남학원{i}", "a": f"{sido} {other} 가짜로 {i}"} for i in range(n_other)]}


def hosps(n_mine, n_other, other="달서구", lat=35.87, lon=128.56):
    return {"clinics": [{"n": f"의원{i}", "a": f"가짜로 {i}", "y": lat, "x": lon, "t": "053-000-0000"} for i in range(n_mine)] +
            [{"n": f"남의원{i}", "a": f"{other} 가짜로 {i}", "y": lat, "x": lon, "t": "053-000-0000"} for i in range(n_other)]}


r = run_check("대구서구", {"academies.json": acas(90, 10), "hospitals.json": hosps(175, 631)})
check(r["academies.json"]["result"] == "실패" and r["academies.json"]["counts"]["gu"] == 10, "학원 다른 구 10% → 실패(예전엔 '서구'⊂'달서구'로 통과)")
check(r["hospitals.json"]["result"] == "실패" and r["hospitals.json"]["counts"]["gu"] == 631, "병원 의원 806 중 달서구 631(직전 재현) → 실패")
r = run_check("대구서구", {"academies.json": acas(96, 4), "hospitals.json": hosps(97, 3)})
check(r["academies.json"]["result"] == "통과" and "경고" in r["academies.json"]["reason"], "학원 다른 구 4% → 통과 + 경고")
check(r["hospitals.json"]["result"] == "통과" and "경고" in r["hospitals.json"]["reason"], "병원 다른 구 3% → 통과 + 경고")
r = run_check("대구서구", {"academies.json": acas(99, 1)})
check(r["academies.json"]["result"] == "통과" and "경고" not in r["academies.json"]["reason"], "학원 다른 구 1% → 통과(경고 없음)")
r = run_check("대구서구", {"kinder.json": {"kinders": [{"addr": "대구광역시 서구 가짜로 1"}] * 50 + [{"addr": "대구광역시 달서구 가짜로 1"}]}})
check(r["kinder.json"]["result"] == "실패", "유치원 다른 구 1건 → 실패(기존 1건도 불허 유지)")

print("④ 대전 5개 구 운영 data/ 재판정 = 수정 전과 같음")
# 수정 전(origin/main 의 check_region)으로 2026-12-29 에 돌린 결과: 35파일 모두 '통과'. 학원 다른 구 건수(예전 'warn')는 아래와 같았다.
BEFORE_ACA_OTHER = {"djdonggu": 4, "djjunggu": 1, "djseogu": 11, "yuseong": 11, "daedeok": 4}
for d, k in (("djdonggu", "대전동구"), ("djjunggu", "대전중구"), ("djseogu", "대전서구"), ("yuseong", "유성"), ("daedeok", "대덕")):
    src = os.path.join(ROOT, "data", d)
    if not os.path.isdir(src):
        check(False, f"{d}: data/ 없음"); continue
    rep = tempfile.mktemp(suffix=".json")
    subprocess.run([sys.executable, "tools/check_region.py", "--dir", src, "--report", rep], cwd=ROOT, env=dict(os.environ, CITY=k), capture_output=True)
    files = json.load(open(rep, encoding="utf-8"))["files"]
    bad = [f for f, v in files.items() if v["result"] != "통과"]
    check(not bad, f"{d}: {len(files)}파일 모두 통과(격리 0) {bad if bad else ''}")
    aca = files.get("academies.json", {}).get("counts", {})
    check(aca.get("gu", 0) + aca.get("warn", 0) == BEFORE_ACA_OTHER[d], f"{d}: 학원 다른 구 {aca.get('gu', 0)}건 = 수정 전 {BEFORE_ACA_OTHER[d]}건")
    check(files.get("hospitals.json", {}).get("counts", {}).get("gu", 0) == 0, f"{d}: 병원 다른 구 0건")

print(f"\n결과: 통과 {ok} / 실패 {fail}")
sys.exit(1 if fail else 0)
