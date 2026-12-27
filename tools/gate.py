#!/usr/bin/env python3
"""공개 전 자료 검문(gate) v06후보 — (2026-11-03, 024·025) 변경 감지(change_guard v02): 직전 공개본과 기록 단위 비교, 의미 변경은 바뀐 칸을 비우고 '확인 중' 표시(병원) 또는 비공개(혜택·학교·학원), 사라진 기록은 즉시 비공개, 기한(reconfirm_days) 안에 확인 없으면 비공개(review/<구>/_reverify.json), 변경 전후를 ops/changes/<구>.json 에 기록. 공개 파일의 갱신일(updated)을 _status 에 기록(감시용). 정책 제외 시·도(서울·경기, tools/safety_policy.json)는 공개 안 함. v05후보 — (2026-11-03 오후) --review <폴더>: 공개 보류·검사 실패·제외 파일을 비공개 검토 폴더에 보존(앱은 읽지 않음, 급식·특목·날씨 원문 대조용). v04 — (2026-11-03) 검사일을 한국 시간 기준으로, `_`로 시작하는 보조 파일(_status/_region_check)은 검사 대상에서 제외, 지역 검사(check_region.py) 결과를 상태에 함께 기록. v03 — 공식 원문 확인(official_verify)이 없으면 자동 검사를 통과해도 공개 보류, 기존 공개본 유지 시에도 공식 상태·유효기간 동시 검사 — 006 안전 구조(검사→승인→공개)를 수집 파일 단위로 적용.

  python3 tools/gate.py --city yuseong --in output --out data/yuseong [--today 2026-11-02] [--dry-run] [--only weather.json]

규칙: tools/data_rules.json
- verify_status 가 publishable(확인 완료·부분 확인)이 아닌 파일 → 공개 폴더에 올리지 않고, 이미 있으면 치운다(제외).
- 공개 대상 파일은 검사: JSON 열림 / 필수 키 / 최소 건수 / 직전 공개본 대비 급감(기본 50%) / 갱신일이 오래됨.
  검사 실패 → 새 파일을 올리지 않고 직전 공개본 유지(없으면 미공개). 이유는 _status.json 과 표준출력에 남긴다.
- 결과: <out>/_status.json (파일별 상태·출처·확인일·건수·사유), 종료 코드 0(이전본 유지로 운영 지속). --strict 면 실패 시 1.
"""
import argparse, json, os, shutil, sys
from datetime import datetime, date, timedelta, timezone
KST = timezone(timedelta(hours=9))

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = json.load(open(os.path.join(HERE, "data_rules.json"), encoding="utf-8"))
try:   # 208(HYO-024·026 B안): 작은 지역 기준선 — 항목이 있는 지역·파일만 min_count 대신 기준선 규칙
    BASELINES = json.load(open(os.path.join(HERE, "region_baselines.json"), encoding="utf-8")).get("cities", {})
except Exception:
    BASELINES = {}
sys.path.insert(0, HERE)
from change_guard import guard as change_guard  # noqa: E402  (변경 감지·재검증 보류, 024)
try:
    POLICY = json.load(open(os.path.join(HERE, "safety_policy.json"), encoding="utf-8"))
except Exception:
    POLICY = {"excluded_sido": ["서울", "경기"]}


def city_sido(city_dir):
    """data 폴더 이름(또는 도시 키) → 시·도 키. regions/*.json 에서 찾는다(없으면 '')"""
    import glob
    for p in glob.glob(os.path.join(os.path.dirname(HERE), "regions", "*.json")):
        if os.path.basename(p).startswith("_"):
            continue
        try:
            r = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        for k, c in r.get("cities", {}).items():
            if c.get("dir") == city_dir or k == city_dir:
                return c.get("sido", r.get("sido_key", ""))
    return ""


def guard_summary(g):
    c = g["counts"]
    return (f"{g['guard']}: 추가 {c['added']}·단순 {c['simple']}·의미 변경 {c['meaning']}(확인중 {c.get('flagged',0)}·비공개 {c.get('excluded',0)}·만료 {c.get('expired',0)})"
            f"·삭제 {c['removed']}·승인 {c['approved']}·원복 {c.get('reverted',0)}·미해결 {c['held']}")


def parse_dt(s):
    for f in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(s)[:19], f).date()
        except Exception:
            pass
    return None


def count_of(obj, key):
    if not key:
        return None
    v = obj.get(key)
    return len(v) if isinstance(v, (list, dict)) else None


def expired(path, rule, today):
    """직전 공개본이 유효기간(valid_days)을 넘겼는지 — 넘기면 공개 제외(만료)"""
    vd = rule.get("valid_days")
    uk = rule.get("updated_key")
    if not vd or not uk or not os.path.exists(path):
        return False, None
    try:
        d = parse_dt(json.load(open(path, encoding="utf-8")).get(uk, ""))
    except Exception:
        return True, None
    if d is None:
        return True, None
    return (today - d).days > vd, d


def rec_key(r):
    """기관 단위 비교 열쇠: 공식 기관 ID(id) 우선, 없으면 이름|주소"""
    if not isinstance(r, dict): return ""
    return str(r.get("id") or "") or (str(r.get("n") or r.get("name") or "") + "|" + str(r.get("a") or r.get("address") or ""))


def keys_by_list(obj):
    """208 보완(피트 HYO-027): 파일 안 목록마다(의원·병원·약국·응급실 따로) 기관 열쇠 모음. 급식은 학교 코드."""
    out = {}
    if not isinstance(obj, dict): return out
    for k, v in obj.items():
        if isinstance(v, list) and v and all(isinstance(r, dict) for r in v):
            out[k] = {rec_key(r) for r in v} - {"", "|"}
        elif k == "schools" and isinstance(v, dict):
            out[k] = {str(x) for x in v}
    return out


# 208(피트 HYO-028): 첫 공개 때 반드시 공식 대조 기록이 있어야 하는 목록 — 의료는 4개 목록 모두
REQUIRED_OFFICIAL = {"clinics": ["clinics", "hospitals", "er", "pharm"]}


def baseline_check(obj, rule, bl, n, prev_path, path, today):
    """208 B안(HYO-024·026, 피트 HYO-027 보완 반영) → (reasons, notes)
    - 기준선 사용: 공식 목록 양방향 대조·대표 승인 기록 필수
    - 첫 공개(직전 공개본 없음): 승인된 공식 목록(official_ids, 목록별)과 수집본을 다시 양방향 대조 — 설명 안 된 빠짐·더함이 있으면 보류
    - 경보선(50%·기준선<10이면 −2)은 보류 사유일 뿐 통과 조건이 아님
    - 갱신: 직전 공개본과 목록별 기관 ID 비교 — 설명 안 된 누락 1곳부터 보류
    - 급식은 방학 예외 없음(학교·날짜·끼니 예정 자료 없이는 판단 불가 → 보류, 직전본은 유효기간까지 유지)"""
    reasons, notes = [], []
    if not (bl.get("cross_checked") is True and bl.get("approved_by") and bl.get("confirmed_at")):
        return ["기준선 미승인(공식 목록 양방향 대조·대표 승인 기록 필요) → 첫 공개 보류"], notes
    b = int(bl.get("baseline", 0)); n = n or 0
    if b == 0:
        if not bl.get("zero_ok"): reasons.append("기준선 0인데 '공식 0곳 확인(zero_ok)' 기록 없음")
    elif n < b * 0.5 or (b < 10 and n < max(1, b - 2)):
        reasons.append(f"기준선 경보: {n}건 < 기준선 {b}의 경보선")
    cur = keys_by_list(obj)
    exp_miss, exp_extra = set(bl.get("explained_missing", [])), set(bl.get("explained_extra", []))
    for lk in REQUIRED_OFFICIAL.get(rule.get("list"), [rule.get("list")]):   # 208(피트 HYO-029): 목록 키가 빠졌거나 형식이 깨졌으면 '0곳'과 구분해 보류
        v = obj.get(lk) if isinstance(obj, dict) else None
        if v is None: reasons.append(f"{lk} 목록 없음(키 누락 — 공식 0곳과 다름) → 보류")
        elif lk == "schools" and isinstance(v, dict): pass
        elif not isinstance(v, list): reasons.append(f"{lk} 목록 형식 오류({type(v).__name__}) → 보류")
        else:
            bad = sum(1 for r in v if not isinstance(r, dict) or rec_key(r) in ("", "|"))
            if bad: reasons.append(f"{lk} 형식이 깨졌거나 식별값 없는 행 {bad}개 → 보류")
    for lk, v in (obj.items() if isinstance(obj, dict) else []):   # 208(피트 HYO-028): 같은 기관 ID가 두 번 들어간 수집본 보류
        if isinstance(v, list) and v and all(isinstance(r, dict) for r in v):
            ks = [rec_key(r) for r in v]; dup = sorted({k for k in ks if k and ks.count(k) > 1})
            if dup: reasons.append(f"{lk} 같은 기관 ID 중복 {len(dup)}개(예: {', '.join(dup[:3])})")
    has_prev = bool(prev_path and os.path.exists(prev_path))
    if not has_prev:
        off = bl.get("official_ids")
        need = REQUIRED_OFFICIAL.get(rule.get("list"), [rule.get("list")])
        if not isinstance(off, dict) or not off:
            reasons.append("첫 공개: 승인된 공식 목록(official_ids) 기록 없음 → 보류")
        elif [k for k in need if k not in off]:
            reasons.append(f"첫 공개: 공식 목록 대조 기록이 없는 목록 {[k for k in need if k not in off]} → 보류(의료는 의원·병원·응급실·약국 모두 필요)")
        else:
            for lk, ids in off.items():
                got, want = cur.get(lk, set()), set(map(str, ids))
                miss, extra = want - got - exp_miss, got - want - exp_extra
                if miss: reasons.append(f"첫 공개 대조({lk}): 공식 목록에 있으나 수집 안 됨 {len(miss)}곳(예: {', '.join(sorted(miss)[:3])})")
                if extra: reasons.append(f"첫 공개 대조({lk}): 공식 목록에 없는 수집 {len(extra)}곳(예: {', '.join(sorted(extra)[:3])})")
    else:
        try:
            prev = keys_by_list(json.load(open(prev_path, encoding="utf-8")))
            for lk, pk in prev.items():
                gone = pk - cur.get(lk, set()) - exp_miss
                if gone: reasons.append(f"직전 공개본 대비 {lk} 설명 안 된 누락 {len(gone)}곳(예: {', '.join(sorted(gone)[:3])}) → 확인 전 새 판 보류")
        except Exception as e:
            reasons.append(f"직전 공개본 비교 실패: {e}")
    return reasons, notes


def check(path, rule, prev_path, today, city_key=None, fn=None):
    """검사 결과 (ok, reasons, count)"""
    reasons = []
    try:
        obj = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        return False, [f"JSON 못 읽음: {e}"], None
    if not isinstance(obj, dict):
        return False, ["최상위가 객체(dict)가 아님"], None
    for k in rule.get("required", []):
        if k not in obj:
            reasons.append(f"필수 키 없음: {k}")
    n = count_of(obj, rule.get("list"))
    mn = rule.get("min_count")
    bl = (BASELINES.get(city_key) or {}).get(fn) if city_key and fn else None
    check.notes = []
    if bl is not None:   # 208 B안: 기준선이 있는 작은 지역은 min_count 대신 기준선 규칙
        rb, nb = baseline_check(obj, rule, bl, n, prev_path, path, today); reasons += rb; check.notes = nb
    elif mn is not None and (n is None or n < mn):
        reasons.append(f"건수 부족: {n} < {mn}")
    ir, ia = rule.get("item_required"), rule.get("item_allowed")   # 303(피트 c570ec): 목록 한 건씩 형식·허용값 검사(선택 규칙)
    if (ir or ia) and rule.get("list"):
        items = obj.get(rule["list"]) if isinstance(obj, dict) else None
        if not isinstance(items, list):
            reasons.append(f"목록 형식 오류: {rule['list']}")
        else:
            bad = [i for i, it in enumerate(items) if not isinstance(it, dict) or any(not isinstance(it.get(k), str) or not it.get(k).strip() for k in (ir or []))]
            if bad:
                reasons.append(f"항목 형식 오류 {len(bad)}건(필수 {','.join(ir or [])})")
            for k, allowed in (ia or {}).items():
                no = [it.get(k) for it in items if isinstance(it, dict) and it.get(k) not in allowed]
                if no:
                    reasons.append(f"허용 안 된 {k} {len(no)}건: {sorted(set(map(str, no)))[:3]}")
    uk = rule.get("updated_key")
    if uk:
        d = parse_dt(obj.get(uk, ""))
        max_age = rule.get("max_age_days", RULES.get("max_age_days", 3))
        if d is None:
            reasons.append(f"갱신일 형식 오류: {obj.get(uk)!r}")
        elif (today - d).days > max_age:
            reasons.append(f"갱신일 오래됨: {d} ({(today - d).days}일 > {max_age}일)")
        elif (d - today).days > 1:
            reasons.append(f"갱신일이 미래: {d}")
    if prev_path and os.path.exists(prev_path) and n is not None and bl is None:   # 기준선 지역은 위에서 기관 단위로 비교
        try:
            pn = count_of(json.load(open(prev_path, encoding="utf-8")), rule.get("list"))
            ratio = RULES.get("max_drop_ratio", 0.5)
            if pn and n < pn * (1 - ratio):
                reasons.append(f"직전 공개본 대비 급감: {pn} → {n} (허용 {int(ratio*100)}%)")
        except Exception:
            pass
    return not reasons, reasons, n


def keep_review(a, src, fn, why):
    """공개하지 않은 새 수집본을 비공개 검토 폴더에 복사(원문 대조·디버깅용)"""
    if not a.review or a.dry_run or not os.path.exists(src):
        return
    os.makedirs(a.review, exist_ok=True)
    shutil.copy(src, os.path.join(a.review, fn))
    meta = os.path.join(a.review, "_review.json")
    try:
        m = json.load(open(meta, encoding="utf-8"))
    except Exception:
        m = {"_설명": "비공개 검토 폴더 — gate가 공개하지 않은 새 수집본. 고객 화면에 나가지 않음. 원문 대조 뒤 data_rules 상태를 갱신하면 다음 수집부터 공개됨"}
    m[fn] = {"kept_at": a.today, "why": why}
    json.dump(m, open(meta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", required=True)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--today", default=datetime.now(KST).date().isoformat())   # 한국 날짜
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--review", default="", help="보류·실패·제외된 새 수집본을 보존할 비공개 폴더(예: review/yuseong). 앱은 data/ 만 읽는다")
    ap.add_argument("--only", nargs="*", default=None, help="이 파일들만 검문하고 _status.json 의 다른 항목은 그대로 둔다(날씨·병원처럼 일부만 수집하는 작업용)")
    ap.add_argument("--approvals", default=os.path.join(os.path.dirname(HERE), "approvals", "reverify.json"), help="재검증 승인 기록(대표·피트가 적음)")
    ap.add_argument("--changes", default=os.path.join(os.path.dirname(HERE), "ops", "changes"), help="변경 기록 폴더(ops/changes/<구>.json). 빈칸이면 기록 안 함")
    ap.add_argument("--no-guard", action="store_true", help="변경 감지를 끈다(시험용)")
    ap.add_argument("--baselines", default="", help="208: 작은 지역 기준선 파일(기본 tools/region_baselines.json, 시험용으로 바꿀 때만)")
    a = ap.parse_args()
    if a.baselines:
        global BASELINES
        BASELINES = json.load(open(a.baselines, encoding="utf-8")).get("cities", {})
    excluded = a.city if city_sido(a.city) in set(POLICY.get("excluded_sido", [])) else ""
    if excluded:
        print(f"::error::{a.city}: 정책 제외 시·도({city_sido(a.city)}) — 공개하지 않음 (tools/safety_policy.json)")
    today = date.fromisoformat(a.today)
    pub = set(RULES["publishable"])
    status, failed = {}, []
    if not a.dry_run:
        os.makedirs(a.out, exist_ok=True)

    prev_status = {}
    if a.only is not None:   # 일부만 검문 → 기존 상태 파일을 읽어 두고 그 위에 덧쓴다
        try:
            prev_status = json.load(open(os.path.join(a.out, "_status.json"), encoding="utf-8")).get("files", {})
        except Exception:
            prev_status = {}
    for fn, rule in RULES["files"].items():
        if a.only is not None and fn not in a.only:
            continue
        src, dst = os.path.join(a.inp, fn), os.path.join(a.out, fn)
        ent = {"label": rule["label"], "verify_status": rule["verify_status"], "source_org": rule.get("source_org", ""),
               "source_url": rule.get("source_url", ""), "checked_at": a.today, "published": False, "count": None, "reason": "",
               "auto_check": "", "official_verify": rule.get("official_verify", "미확인"), "verified_at": rule.get("verified_at", ""), "verified_by": rule.get("verified_by", ""),
               "valid_days": rule.get("valid_days")}
        official_ok = (not RULES.get("publish_requires_official", False)) or rule.get("official_verify", "미확인") in set(RULES.get("publishable_official", ["확인 완료", "부분 확인"]))
        if excluded:
            ent["reason"] = f"공개 제외: 정책 제외 시·도({city_sido(a.city)}) — 서울·경기는 아이랑 대상 아님"; ent["auto_check"] = "검사 안 함(정책 제외)"
            if os.path.exists(dst) and not a.dry_run:
                os.remove(dst); ent["reason"] += " (기존 공개본 치움)"
            print(f"  ⛔ {fn:16} 정책 제외")
        elif rule["verify_status"] not in pub:
            ent["reason"] = "공개 제외: " + rule.get("note", rule["verify_status"]); ent["auto_check"] = "검사 안 함(비공개 등급)"
            if os.path.exists(dst) and not a.dry_run:
                os.remove(dst); ent["reason"] += " (기존 공개본 치움)"
            print(f"  ⛔ {fn:16} 제외 — {rule.get('note','')}")
        elif not official_ok:   # 자동 검사는 하되(기록용) 공식 원문 확인 전엔 공개 보류
            ok, rs, n = check(src, rule, dst, today) if os.path.exists(src) else (None, [], None)
            ent["count"] = n; ent["auto_check"] = ("통과" if ok else "실패") if ok is not None else "수집 없음"
            ent["hold"] = True; had = os.path.exists(dst)
            if had and not a.dry_run:
                if a.review:   # 기존 공개본은 삭제하지 않고 비공개 검토 폴더에 보존(원문 검증 뒤 복귀용)
                    os.makedirs(a.review, exist_ok=True); shutil.copy(dst, os.path.join(a.review, "_prev_" + fn))
                os.remove(dst)
            ent["reason"] = f"공개 보류: 공식기관 원문 확인 {rule.get('official_verify','미확인')} (자동 검사 {ent['auto_check']}" + (": " + "; ".join(rs) if rs else "") + ") — 표본 대조 후 official_verify 갱신 필요" + (" (기존 공개본 치움)" if had else "")
            keep_review(a, src, fn, f"공개 보류(원문 {rule.get('official_verify','미확인')})")
            print(f"  ⏸ {fn:16} 보류 — 원문 {rule.get('official_verify','미확인')} / 자동 {ent['auto_check']}")
        elif not os.path.exists(src):
            if os.path.exists(dst):
                ex, d = expired(dst, rule, today)
                if ex:
                    if not a.dry_run: os.remove(dst)
                    ent.update(published=False, auto_check="만료", reason=f"새 수집 없음 + 직전 공개본 만료({d}, 유효 {rule.get('valid_days')}일) → 공개 제외")
                    print(f"  ⌛ {fn:16} 만료 — 이전본 {d} (유효 {rule.get('valid_days')}일) → 공개 제외")
                else:
                    ok, rs, n = check(dst, rule, None, today)
                    ent.update(published=True, count=n, auto_check="통과(이전본)", reason="새 수집 없음 — 직전 공개본 유지" + ("" if ok else " (주의: " + "; ".join(rs) + ")"))
                    print(f"  ◻ {fn:16} 새 수집 없음 → 이전본 유지 ({n}건)")
            else:
                ent["reason"] = "수집 파일 없음·공개본도 없음"
                print(f"  ◻ {fn:16} 없음")
        else:
            g = None
            if os.path.exists(dst) and not a.no_guard:   # 직전 공개본이 있으면 기록 단위 변경 감지 → 의미 변경은 직전본 값으로 되돌려 공개(재검증 대기)
                g = change_guard(a.city, fn, src, dst, a.today, a.review, a.approvals, a.changes, dry_run=a.dry_run)
                ent["change_check"] = guard_summary(g); ent["reverify_pending"] = g["counts"]["held"]
                if g["counts"]["held"]:
                    print(f"  ⚠ {fn:16} 재검증 미해결 {g['counts']['held']}건(확인중 표시 {g['counts'].get('flagged',0)}·비공개 {g['counts'].get('excluded',0)}) — review/_reverify.json")
                if g.get("outage", {}).get("suspected"):   # 028: 원천 누락 의심 — 사라진 기록을 유지했음을 상태에 남긴다(감시·관리자에서 봄)
                    ent["source_outage"] = g["outage"]["reason"]
                    print(f"  ⚠ {fn:16} 원천 누락 의심 — {g['outage']['reason']} (유지 {g['counts'].get('outage_kept',0)}건)")
            if g and g["file_hold"]:
                failed.append(fn)
                keep_review(a, src, fn, "변경 감지 파일 보류: " + g["file_hold_reason"])
                try: ent["count"] = count_of(json.load(open(dst, encoding="utf-8")), rule.get("list"))
                except Exception: pass
                ent.update(published=True, auto_check="보류(의미 변경 과다)", reason="변경 감지 파일 보류: " + g["file_hold_reason"] + " → 직전 공개본 유지")
                print(f"  ❌ {fn:16} 의미 변경 과다 — {g['file_hold_reason']} → 이전본 유지")
                status[fn] = ent
                continue
            if rule.get("exclude_records") and not a.dry_run:   # 205(2026-12-12): 공식 자료끼리 값이 어긋난 기관 등은 확인 전까지 이 기록만 공개 제외(검색·상세·전화 모두)
                try:
                    J = json.load(open(src, encoding="utf-8")); gone = []
                    for xr in rule["exclude_records"]:
                        if xr.get("city") and xr["city"] != a.city: continue   # 205: 그 구·군 기록만(다른 지역 같은 이름 보호)
                        L = J.get(xr.get("list", rule.get("list")))
                        if isinstance(L, list):
                            keep_l = [r for r in L if not (isinstance(r, dict) and r.get("n") == xr.get("n"))]
                            if len(keep_l) != len(L): gone.append(xr.get("n"))
                            J[xr.get("list", rule.get("list"))] = keep_l
                    json.dump(J, open(src, "w", encoding="utf-8"), ensure_ascii=False)
                    if gone: ent["excluded_records"] = gone; print(f"  ⊘ {fn:16} 기록 제외 {len(gone)}건 — {', '.join(gone)}")
                except Exception as e:
                    print(f"  ⚠ {fn:16} 기록 제외 실패: {e}")
            ok, rs, n = check(src, rule, dst, today, a.city, fn)
            ent["count"] = n
            if getattr(check, "notes", None): ent["note"] = "; ".join(check.notes); print(f"  ℹ {fn:16} {ent['note']}")
            _bl = (BASELINES.get(a.city) or {}).get(fn) or {}
            if ok:
                if not a.dry_run:
                    shutil.copy(src, dst)
                ent.update(published=True, auto_check="통과", reason="검사 통과")
                if _bl.get("zero_lists") and _bl.get("cross_checked") is True and _bl.get("approved_by"):   # 208(피트 HYO-027): 승인·검문 통과한 판에만 '공식 0곳' 표식
                    try: _J = json.load(open(src, encoding="utf-8"))
                    except Exception: _J = {}
                    ent["zero_confirmed"] = {k: v for k, v in _bl["zero_lists"].items() if isinstance(_J.get(k), list) and not _J.get(k)}
                print(f"  ✅ {fn:16} 공개 ({n}건)")
            else:
                failed.append(fn)
                keep_review(a, src, fn, "자동 검사 실패: " + "; ".join(rs))
                keep = os.path.exists(dst)
                ex, d = expired(dst, rule, today) if keep else (False, None)
                if keep and ex:
                    if not a.dry_run: os.remove(dst)
                    ent.update(published=False, auto_check="실패+만료", reason="검사 실패: " + "; ".join(rs) + f" → 직전 공개본도 만료({d}, 유효 {rule.get('valid_days')}일) → 공개 제외")
                    print(f"  ❌⌛ {fn:16} 실패 + 이전본 만료({d}) → 공개 제외")
                else:
                    if keep:   # 공개된 것은 직전본이므로 건수도 직전본 기준
                        try: ent["count"] = count_of(json.load(open(dst, encoding="utf-8")), rule.get("list"))
                        except Exception: pass
                    ent.update(published=keep, auto_check="실패", reason="검사 실패: " + "; ".join(rs) + (" → 직전 공개본 유지" if keep else " → 미공개"))
                    print(f"  ❌ {fn:16} 실패 — {'; '.join(rs)} → {'이전본 유지' if keep else '미공개'}")
        if ent.get("published") and rule.get("updated_key") and os.path.exists(dst):   # 감시(monitor)가 만료를 셀 수 있게 공개본의 갱신일 기록
            try:
                d = parse_dt(json.load(open(dst, encoding="utf-8")).get(rule["updated_key"], ""))
                ent["updated"] = d.isoformat() if d else ""
            except Exception:
                ent["updated"] = ""
        status[fn] = ent

    # 규칙에 없는 파일은 공개하지 않는다(알 수 없는 자료)
    for fn in sorted(os.listdir(a.inp)):
        if a.only is not None and fn not in a.only:
            continue
        if fn.endswith(".json") and fn not in RULES["files"] and not fn.startswith("_"):
            print(f"  ⛔ {fn:16} 규칙 없음 — 공개하지 않음")
            status[fn] = {"label": fn, "verify_status": "제외", "published": False, "reason": "규칙에 없는 파일", "checked_at": a.today}
    rc = os.path.join(a.inp, "_region_check.json")   # check_region.py 결과가 있으면 파일별로 붙인다
    region = {}
    if os.path.exists(rc):
        try:
            region = json.load(open(rc, encoding="utf-8")).get("files", {})
        except Exception:
            region = {}
    for fn, r in region.items():
        if fn in status:
            status[fn]["region_check"] = r.get("result", "")
            if r.get("result") == "실패":
                status[fn]["reason"] = (status[fn].get("reason", "") + f" | 지역 섞임 의심: {r.get('reason','')} → 새 수집본 격리").strip(" |")
    if prev_status:
        merged = dict(prev_status); merged.update(status); status = merged
    if not a.dry_run:
        json.dump({"city": a.city, "checked_at": a.today, "files": status}, open(os.path.join(a.out, "_status.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    pubn = sum(1 for v in status.values() if v.get("published"))
    print(f"{a.city}: 공개 {pubn}개 / 제외·미공개 {len(status)-pubn}개 / 검사 실패 {len(failed)}개 {failed if failed else ''}")
    if failed:
        print(f"::warning::{a.city} 검사 실패 {failed} — 직전 공개본 유지")
        if a.strict:
            sys.exit(1)


if __name__ == "__main__":
    main()
