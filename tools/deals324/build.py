"""324 동네 할인(공식) 시험 정리기 — staging 전용(운영 data/ 에 쓰지 않음).
입력: staging/324/raw/ 의 공식 파일 정리본(대표 PC 내장 브라우저로 공공데이터포털 '파일 데이터'를 받아 브라우저 안에서 필요한 칸만 뽑음)
 - kkum_*.tsv  : 대전광역시_다자녀 우대제(꿈나무사랑카드) 참여업체 현황_20261113 (data.go.kr 15178228, 비식별화 버전 — 전화 칸 없음)
 - goodprice_*.tsv : 행정안전부_착한가격업소 등록현황_20260930 (data.go.kr 15172358) 중 대전만
출력: staging/324/<구>/deals.json (kind=official) + staging/324/_region_check.json
원칙: 사람 이름·개인 연락처 없음(원본에 전화 칸 없음), 주소의 구와 표의 구가 다르면 그 구 목록에서 빼고 기록, 지어내지 않음."""
import json, os, re, sys
from collections import Counter
R = "staging/324/raw"; OUT = "staging/324"
CHECKED = os.environ.get("CHECKED", "2027-01-02")
CODE = {"D": ("djdonggu", "동구"), "J": ("djjunggu", "중구"), "W": ("djseogu", "서구"), "Y": ("yuseong", "유성구"), "B": ("daedeok", "대덕구")}
CITY = {"djdonggu": "대전 동구", "djjunggu": "대전 중구", "djseogu": "대전 서구", "yuseong": "유성", "daedeok": "대덕"}
KCAT = {1: "공공시설", 2: "어린이집", 3: "유치원", 4: "학원·독서실", 5: "유아용품", 6: "태권도·체육", 7: "서점·문구", 8: "이용·미용", 9: "음식점", 10: "사진관", 11: "제과점", 12: "자동차", 13: "안경", 14: "꽃집", 15: "건강·레저", 16: "기타"}
SRC = {
  "kkum": {"name": "다자녀 우대(꿈나무사랑카드) 참여업체", "org": "대전광역시", "data": "대전광역시_다자녀 우대제(꿈나무사랑카드) 참여업체 현황_20261113", "url": "https://www.data.go.kr/data/15178228/fileData.do", "base": "2026-11-13", "checked": CHECKED, "note": "꿈나무사랑카드(대전 다자녀 가정 카드)를 보여 주면 받는 우대예요."},
  "good": {"name": "착한가격업소", "org": "행정안전부", "data": "행정안전부_착한가격업소 등록현황_20260930", "url": "https://www.data.go.kr/data/15172358/fileData.do", "base": "2026-09-30", "checked": CHECKED, "note": "지자체가 물가 안정에 기여한다고 지정한 가게예요. 메뉴 가격은 지정 당시 신고 가격이에요."},
}
PHONE = re.compile(r"01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}")
def rows(prefix):
    fs = [x for x in sorted(os.listdir(R)) if x.startswith(prefix) and x.endswith(".tsv")]  # 325: 이름의 기준일이 가장 늦은 판을 쓴다
    f = fs[-1] if fs else None
    if not f: return []
    L = open(os.path.join(R, f), encoding="utf-8").read().splitlines()[1:]
    return [l.split("\t") for l in L if l.strip()]
def addr_gu(a):
    m = re.match(r"\s*(?:대전(?:광역시)?\s*)?(동구|중구|서구|유성구|대덕구)(?=\s|[가-힣]|\d)", a or "")
    return m.group(1) if m else None
def set_good_version():
    """325: 착한가격업소 판(기준일)을 파일 이름에서 읽어 출처 표시에 반영."""
    fs = [x for x in sorted(os.listdir(R)) if x.startswith("goodprice_") and x.endswith(".tsv")]
    m = re.search(r"_(20\d{6})_", fs[-1]) if fs else None
    if m:
        d = m.group(1); SRC["good"]["base"] = f"{d[:4]}-{d[4:6]}-{d[6:]}"; SRC["good"]["data"] = f"행정안전부_착한가격업소 등록현황_{d}"
    lg = os.path.join(R, "goodprice_fetch_log.json")
    if os.path.exists(lg):
        SRC["good"]["how"] = "공공데이터포털 파일 자동변환 API로 자동 받기"
def main():
    set_good_version()
    per = {g: [] for g, _ in CODE.values()}; city_wide = []; rc = {"checked": CHECKED, "moved_out": [], "no_gu_in_addr": [], "phone_removed": 0}
    def put(code, item):
        g, gname = CODE[code]; ag = addr_gu(item["addr"])
        if PHONE.search(item.get("benefit", "") + item.get("menus", "")):
            rc["phone_removed"] += 1; item["benefit"] = PHONE.sub("", item.get("benefit", "")); item["menus"] = PHONE.sub("", item.get("menus", ""))
        if ag and ag != gname:
            rc["moved_out"].append({"src": item["src"], "name": item["name"], "list_gu": gname, "addr_gu": ag, "addr": item["addr"]}); return
        if not ag:
            rc["no_gu_in_addr"].append({"src": item["src"], "name": item["name"], "list_gu": gname, "addr": item["addr"]}); item["addr_note"] = "주소에 구 이름 없음(원본 그대로)"
        per[g].append(item)
    for r in rows("kkum_"):
        code, cat, name, addr, ben = (r + [""] * 5)[:5]
        it = {"src": "kkum", "cat": KCAT.get(int(cat), "기타"), "name": name, "addr": addr, "benefit": ben}
        if code == "S": city_wide.append(it); continue
        put(code, it)
    for r in rows("goodprice_"):
        code, cat, name, addr, menus = (r + [""] * 5)[:5]
        put(code, {"src": "good", "cat": cat.replace("_", "·"), "name": name, "addr": addr, "menus": menus})
    summ = {}
    for g, items in per.items():
        os.makedirs(f"{OUT}/{g}", exist_ok=True)
        j = {"kind": "official", "city": CITY[g], "updated": max(s["base"] for s in SRC.values()), "checked": CHECKED, "sources": SRC,
             "city_wide": city_wide, "items": items, "preview_only": "324 시험 — 운영 공개 아님"}
        json.dump(j, open(f"{OUT}/{g}/deals.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        summ[g] = dict(Counter(x["src"] for x in items))
    rc["summary"] = summ; rc["city_wide"] = len(city_wide)
    json.dump(rc, open(f"{OUT}/_region_check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"summary": summ, "city_wide": len(city_wide), "moved_out": len(rc["moved_out"]), "no_gu": len(rc["no_gu_in_addr"]), "phone_removed": rc["phone_removed"]}, ensure_ascii=False))
if __name__ == "__main__": main()
