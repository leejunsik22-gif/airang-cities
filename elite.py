"""전국 특목고·자사고 목록 수집기 (나이스 학교기본정보)

고등학교 구분(HS_SC_NM)과 특수목적고 계열(SPCLY_PURPS_HS_ORD_NM)로
자사고(전국단위/광역단위), 외국어고, 국제고, 과학고, 영재학교를 골라 output/elite.json 으로 저장한다.
"""

import json
try:
    import city as _cc
    HOME = _cc.SIDO_NAME          # 우리 시도 학교를 먼저 (경기 / 서울)
except (ImportError, SystemExit):
    HOME = "경기"
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
API = "https://open.neis.go.kr/hub/schoolInfo"
KEY = os.environ.get("NEIS_KEY", "")
OFFICES = {"B10": "서울", "C10": "부산", "D10": "대구", "E10": "인천", "F10": "광주", "G10": "대전",
           "H10": "울산", "I10": "세종", "J10": "경기", "K10": "강원", "M10": "충북", "N10": "충남",
           "P10": "전북", "Q10": "전남", "R10": "경북", "S10": "경남", "T10": "제주"}
# 전국단위 자사고 10곳 (2026학년도 기준)
NATIONAL = ["용인한국외국어대학교부설고등학교", "상산고등학교", "민족사관고등학교", "하나고등학교", "북일고등학교",
            "포항제철고등학교", "광양제철고등학교", "김천고등학교", "인천하늘고등학교", "현대청운고등학교"]
# 영재학교 8곳
GIFTED = ["서울과학고등학교", "경기과학고등학교", "대구과학고등학교", "대전과학고등학교", "광주과학고등학교",
          "한국과학영재학교", "세종과학예술영재학교", "인천과학예술영재학교"]
# 광역단위 자사고 22곳 (2026학년도: 서울 14 + 서울 밖 8) — 나이스 구분값은 일반고 전환이 늦게 반영돼 목록으로 확인
REGIONAL = {("서울", n) for n in ["경희고", "배재고", "보인고", "선덕고", "세화고", "세화여자고", "신일고", "양정고", "이화여자고",
                                   "중동고", "중앙고", "한양대사범대학부속고", "한양대학교사범대학부속고", "현대고", "휘문고"]} | {
    ("부산", "해운대고"), ("부산", "부일고"), ("부산", "부일외국어고"), ("대구", "계성고"), ("대전", "대전대성고"),
    ("대전", "대전대신고"), ("인천", "인천포스코고"), ("경기", "안산동산고"), ("충남", "충남삼성고")}
SHORT = {"용인한국외국어대학교부설고등학교": "외대부고"}
NAME_ONLY = []   # 이름만 비슷해 뺀 학교(실행 때 채움)
# 299(2026-12-27, 공식 자료 대조): 이름에 '과학고·외국어고·국제고'가 들어가지만 그 유형의 특목고가 아닌 학교 — 목록에서 뺀다.
#   근거: 과학고 20교(2026학년도 입학요강) · 외고 28교·국제고 8교·자사고 32교(교육부 2026-03-01 기준, 언론 보도 인용) 수와 대조 + 학교별 확인
NOT_ELITE = {
    "공군항공과학고등학교": "공군 부사관 양성 학교(과학고 아님)",
    "울산스포츠과학고등학교": "체육 계열 학교(과학고 아님)",
    "전남생명과학고등학교": "농업 계열 학교(과학고 아님)",
    "강원외국어고등학교": "농촌형 자율학교 — 일반고(외고 아님)",
    "진주외국어고등학교": "일반 인문계고가 외고 이름 사용(경남교육청, 2014)",
    "국제고등학교": "광주 사립 일반고 이름(국제고 8교에 없음)",
    "전남미래국제고등학교": "2026 개교 이주배경·유학생 학교(국제고 8교에 없음)",
}
# 공식 수(대조용) — 다르면 경고만 하고 저장은 함(새 지정·전환을 사람이 확인)
EXPECT = {"영재학교": 8, "과학고": 20, "자사고(전국)": 10, "외고": 28, "국제고": 8, "자사고(광역)": 22}


def page(office, idx):
    params = {"KEY": KEY, "Type": "json", "pIndex": idx, "pSize": 1000, "ATPT_OFCDC_SC_CODE": office}
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=40) as res:
                data = json.loads(res.read().decode("utf-8"))
            if "schoolInfo" not in data:
                code = data.get("RESULT", {}).get("CODE", "")
                if code == "INFO-200":
                    return [], 0
                raise RuntimeError(str(data.get("RESULT")))
            total, rows = 0, []
            for part in data["schoolInfo"]:
                if "head" in part:
                    total = part["head"][0].get("list_total_count", 0)
                if "row" in part:
                    rows = part["row"]
            return rows, total
        except Exception as e:
            print(f"  {office} {idx}쪽 다시 시도 {i + 1}/3: {e}")
            time.sleep(4)
    raise RuntimeError(f"{office} 접속 실패")


def kind_of(r, sido=""):
    name = r.get("SCHUL_NM") or ""
    short = name.replace("고등학교", "고")
    hs = r.get("HS_SC_NM") or ""
    line = r.get("SPCLY_PURPS_HS_ORD_NM") or ""
    if "학력인정" in name or hs == "특성화고" or name in NOT_ELITE:
        return ""
    if name in GIFTED:
        return "영재학교"
    if name in NATIONAL:
        return "자사고(전국)"
    if (sido, short) in REGIONAL:
        return "자사고(광역)"
    # 300 보완(피트 c4c0de v01): 이름만으로는 고르지 않는다 — 나이스 고등학교 구분이 '특목고'일 때만.
    #   계열(SPCLY_PURPS_HS_ORD_NM)은 대전외고·대전동신과학고처럼 비어 있는 학교가 있어(12-27 실제 실행) 계열 또는 이름으로 종류를 정함.
    #   예) 일반고·특성화고가 '○○외국어고/과학고등학교' 이름을 써도 넣지 않음(NAME_ONLY 로 따로 모아 출력)
    if hs != "특목고":
        return ""
    if "외국어" in line or (not line and name.endswith("외국어고등학교")):
        return "외고"
    if "국제" in line or (not line and name.endswith("국제고등학교")):
        return "국제고"
    if "과학" in line or (not line and name.endswith("과학고등학교")):
        return "과학고"
    return ""


def name_only(r):
    """이름은 외고·국제고·과학고처럼 보이지만 나이스 구분이 맞지 않아 뺀 학교(사람 확인용)"""
    name = r.get("SCHUL_NM") or ""
    return bool(name.endswith(("외국어고등학교", "국제고등학교", "과학고등학교"))) and not kind_of(r) and name not in NOT_ELITE and "학력인정" not in name


def main():
    if not KEY:
        raise SystemExit("NEIS_KEY가 없습니다.")
    out, seen_kinds = [], {}
    for office, sido in OFFICES.items():
        idx, got = 1, 0
        while True:
            rows, total = page(office, idx)
            for r in rows:
                k = kind_of(r, sido)
                if r.get("HS_SC_NM"):
                    seen_kinds[(r.get("HS_SC_NM"), r.get("SPCLY_PURPS_HS_ORD_NM") or "")] = seen_kinds.get((r.get("HS_SC_NM"), r.get("SPCLY_PURPS_HS_ORD_NM") or ""), 0) + 1
                if not k:
                    if name_only(r):
                        NAME_ONLY.append((sido, r.get("SCHUL_NM"), r.get("HS_SC_NM") or "", r.get("SPCLY_PURPS_HS_ORD_NM") or ""))
                    continue
                name = r.get("SCHUL_NM") or ""
                out.append({
                    "code": r.get("SD_SCHUL_CODE"), "office": office, "n": name,
                    "short": SHORT.get(name, name.replace("고등학교", "고").replace("학교", "")),
                    "kind": k, "sido": sido, "sigungu": (r.get("LCTN_SC_NM") or ""),
                    "addr": " ".join(((r.get("ORG_RDNMA") or "") + " " + (r.get("ORG_RDNDA") or "")).split()),
                    "fond": r.get("FOND_SC_NM") or "", "coedu": r.get("COEDU_SC_NM") or "",
                    "hp": (r.get("HMPG_ADRES") or "").strip(), "tel": r.get("ORG_TELNO") or "",
                    "term": r.get("ENE_BFE_SEHF_SC_NM") or "",
                })
            got += len(rows)
            if not rows or got >= total:
                break
            idx += 1
            time.sleep(0.3)
        print(f"{sido}: 학교 {got}곳 확인")
        time.sleep(0.3)
    names = {s["n"] for s in out}
    for g in GIFTED + NATIONAL:
        if g not in names:
            print("  나이스 목록에 없음(이름 확인 필요):", g)
    if len(out) < 50:
        print("고등학교 구분 값 예시:", sorted(seen_kinds.items(), key=lambda x: -x[1])[:15])
        raise SystemExit(f"특목·자사고가 {len(out)}곳뿐이라 저장하지 않습니다")
    order = ["영재학교", "과학고", "자사고(전국)", "외고", "국제고", "자사고(광역)"]
    out.sort(key=lambda s: (order.index(s["kind"]), s["sido"] != HOME, s["sido"], s["n"]))
    counts = {k: sum(1 for s in out if s["kind"] == k) for k in order}
    for x in NAME_ONLY:
        print("  이름만 비슷해 뺀 학교(나이스 구분 확인):", " · ".join(x))
    bad = [(k, counts.get(k, 0), n) for k, n in EXPECT.items() if counts.get(k, 0) != n]
    for k, got_n, n in bad:
        print(f"  ⚠ {k} {got_n}곳 — 공식 수 {n}곳과 다름(새 지정·전환인지 사람 확인 필요)")
    if bad:   # 300 보완: 공식 수와 다르면 저장하지 않음(지난 자료 유지) — 사람이 EXPECT·NOT_ELITE 를 확인한 뒤 다시 수집
        raise SystemExit("공식 학교 수와 달라 저장하지 않습니다")
    os.makedirs("output", exist_ok=True)
    result = {"updated_at": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S"),
              "source": "나이스 교육정보 개방포털 학교기본정보", "counts": counts, "schools": out}
    with open("output/elite.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print("저장:", counts)
    print("고등학교 구분 값:", sorted(seen_kinds.items(), key=lambda x: -x[1])[:20])


if __name__ == "__main__":
    main()
