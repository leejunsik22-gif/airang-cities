"""325(2027-01-02) 착한가격업소 자동 받기 — 공공데이터포털 '파일 자동변환 API'(api.odcloud.kr, 활용신청 승인 2027-01-02).
- 최신 판(분기 파일)은 공개 명세(infuser.odcloud.kr)에서 찾는다. 키 필요 없음.
- 자료는 전국 전체를 1000줄씩 받아 대전만 남긴다(API 에 지역 거르기 칸 없음).
- 결과: staging/324/raw/goodprice_15172358_<기준일>_daejeon.tsv (build.py 가 읽는 형식과 같음)
- 키(DATA_KEY)는 출력·파일 어디에도 쓰지 않는다. 실패하면 원래 파일을 건드리지 않고 0 이 아닌 값으로 끝난다(예비: 대표 PC 월간 받기).
"""
import json, os, re, sys, time, urllib.parse, urllib.request
NS = "15172358/v1"; R = "staging/324/raw"
KEY = os.environ.get("DATA_KEY", "").strip()
GU = {"동구": "D", "중구": "J", "서구": "W", "유성구": "Y", "대덕구": "B"}
UA = {"User-Agent": "hyoforest-deals/325"}
def get(url, t=30, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t) as r:
                return json.loads(r.read())
        except Exception as e:
            last = str(e).replace(KEY, "[키]") if KEY else str(e)
            print(f"  다시 시도 {i+1}/{tries}: {type(e).__name__} {last[:100]}"); time.sleep(5 * (i + 1))
    raise SystemExit(f"받기 실패: {last[:150]}")
def latest():
    spec = get(f"https://infuser.odcloud.kr/oas/docs?namespace={NS}")
    ps = [(v.get("get", {}).get("summary", ""), p) for p, v in spec.get("paths", {}).items()]
    ps = [(m.group(1), p, s) for s, p in ps if (m := re.search(r"_(\d{8})\s*$", s))]
    if not ps: raise SystemExit("명세에 판이 없음")
    return max(ps)
def price(v):
    s = str(v or "").strip().replace(",", "")
    return str(int(float(s))) if re.fullmatch(r"\d+(\.0+)?", s) else s
def main():
    if not KEY: raise SystemExit("DATA_KEY 없음")
    base, path, title = latest(); print("최신 판:", title)
    rows, page, total = [], 1, None
    while True:
        q = urllib.parse.urlencode({"page": page, "perPage": 1000, "returnType": "JSON", "serviceKey": KEY})
        d = get("https://api.odcloud.kr/api" + path + "?" + q)
        data = d.get("data") or []; total = d.get("totalCount", 0)
        rows += data
        if not data or len(rows) >= total: break
        page += 1
    if len(rows) != total: raise SystemExit(f"받은 줄 수 {len(rows)} ≠ 전체 {total}")
    out = []  # 주소는 324 화면과 같은 꼴(구 이름부터)로 "대전광역시"를 뗀다
    for r in rows:
        if "대전" not in str(r.get("광역", "")): continue
        g = GU.get(str(r.get("기초", "")).strip())
        if not g: print("  구 이름 모름:", r.get("기초")); continue
        menus = []
        for i in range(1, 5):
            n = str(r.get(f"착한가격메뉴 품목{i}") or "").strip()
            if n: menus.append(f"{n} {price(r.get(f'착한가격메뉴 가격{i}'))}".strip())
        clean = lambda s: re.sub(r"[\t\r\n]+", " ", str(s or "")).strip()
        out.append([g, clean(r.get("업종2(세분류)") or r.get("업종1(대분류)")), clean(r.get("업소명")), re.sub(r"^대전(광역시)?\s+", "", clean(r.get("주소"))), "·".join(clean(m) for m in menus)])
    if len(out) < 100: raise SystemExit(f"대전 {len(out)}곳 — 너무 적어 저장 안 함")
    os.makedirs(R, exist_ok=True)
    f = f"{R}/goodprice_15172358_{base}_daejeon.tsv"
    with open(f, "w", encoding="utf-8") as fp:
        fp.write("gu\tcat\tname\taddr\tmenus\n"); fp.writelines("\t".join(x) + "\n" for x in out)
    print(f"전국 {total}건 → 대전 {len(out)}곳 저장: {f}")
    json.dump({"source": "api.odcloud.kr " + NS, "version": title, "base": base, "total": total, "daejeon": len(out),
               "fetched_at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 9 * 3600))},
              open(f"{R}/goodprice_fetch_log.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
if __name__ == "__main__": main()
