"""259 증빙(피트 1a2e1b 3장): 옛 분류(main elite.py) ↔ 새 분류(이 가지) 학교별 차이와, 고정 목록(영재·자사고)의 나이스 값.
읽기 전용 — 나이스 schoolInfo 실호출, 결과는 로그에만(저장소에 안 올림). 학교 기관 공개 정보만 출력."""
import importlib.util, json, os, sys, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.getcwd())
def load(path, name):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
new = load("elite.py", "elite_new"); old = load("/tmp/elite_old.py", "elite_old")
KST = timezone(timedelta(hours=9)); at = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
diff, fixed = [], []
fixed_names = set(new.GIFTED) | set(new.NATIONAL)
for office, sido in new.OFFICES.items():
    idx, got = 1, 0
    while True:
        rows, total = new.page(office, idx)
        for r in rows:
            a, b = old.kind_of(r, sido), new.kind_of(r, sido)
            row = {"office": office, "sido": sido, "code": r.get("SD_SCHUL_CODE"), "name": r.get("SCHUL_NM"), "HS_SC_NM": r.get("HS_SC_NM") or "", "SPCLY_PURPS_HS_ORD_NM": r.get("SPCLY_PURPS_HS_ORD_NM") or "", "LOAD_DTM": r.get("LOAD_DTM") or ""}
            if a != b: diff.append({**row, "old": a, "new": b})
            if r.get("SCHUL_NM") in fixed_names or (sido, (r.get("SCHUL_NM") or "").replace("고등학교", "고")) in new.REGIONAL: fixed.append({**row, "new": b})
            if b in ("과학고", "외고", "국제고") and not row["SPCLY_PURPS_HS_ORD_NM"]: row["note"] = "계열 값 비어 이름으로 분류"; diff.append({**row, "old": a, "new": b, "only_note": True})
        got += len(rows)
        if not rows or got >= total: break
        idx += 1; time.sleep(0.3)
    time.sleep(0.3)
print("RESULT_JSON " + json.dumps({"checked_at": at, "api": "https://open.neis.go.kr/hub/schoolInfo", "diff": diff, "fixed_lists": fixed}, ensure_ascii=False))
