"""323 동네 할인 시험 정리기 (staging 전용, 운영 data/ 에 쓰지 않음).
staging/323/raw/ 의 공식 파일을 읽어 구별 staging/323/<gu>/deals_draft.json 을 만든다.
- 꿈나무사랑카드(15178228, xlsx): 분야·업체명·소재지·우대내용 (전화번호는 버림)
- 착한가격업소(15172358, csv): 대전만, 업종·업소명·주소·대표 메뉴 1개와 가격
- 온통대전 가맹점(15178402, csv): 9만 건이라 구별 건수·업종 통계만 (목록은 넣지 않음)
원본 파일이 없으면 아무것도 쓰지 않고 끝낸다. 사람 이름·연락처는 담지 않는다."""
import csv, io, json, os, re, sys, zipfile, xml.etree.ElementTree as ET
from collections import Counter
RAW = "staging/323/raw"; OUT = "staging/323"
GU = {"동구": "djdonggu", "중구": "djjunggu", "서구": "djseogu", "유성구": "yuseong", "대덕구": "daedeok"}
CHECKED = os.environ.get("CHECKED", "2027-01-02")

def gu_of(addr):
    for g in GU:
        if re.search(r"(^|\s|대전광역시\s*)" + g + r"(\s|$)", addr or ""):
            return g
    return None

def xlsx_rows(path):
    z = zipfile.ZipFile(path); ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    for n in sorted(x for x in z.namelist() if x.startswith("xl/worksheets/sheet")):
        for row in ET.fromstring(z.read(n)).iter("{%s}row" % ns["m"]):
            vals = []
            for c in row.findall("m:c", ns):
                v = c.find("m:v", ns); t = c.get("t")
                s = (ss[int(v.text)] if t == "s" and v is not None else (v.text if v is not None else ""))
                if t == "inlineStr":
                    s = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
                vals.append((s or "").strip())
            yield n, vals

def find(prefix):
    for f in sorted(os.listdir(RAW)) if os.path.isdir(RAW) else []:
        if f.startswith(prefix):
            return os.path.join(RAW, f)

def main():
    per = {g: {"kkum": [], "goodprice": [], "ontong": None} for g in GU}
    src = {}
    p = find("15178228")
    if p:
        seen = {}
        for sheet, v in xlsx_rows(p):
            if len(v) >= 5 and v[1] in GU:   # 연번,자치구,업체명,소재지,우대내용
                seen[(v[1], v[2], v[3])] = {"name": v[2], "addr": v[3], "benefit": v[4]}
        for (g, _, _), r in seen.items():
            per[g]["kkum"].append(r)
        src["kkum"] = {"dataset": "data.go.kr/data/15178228", "rows": len(seen)}
    p = find("15172358")
    if p:
        t = open(p, encoding="utf-8-sig", errors="replace").read(); n = 0
        for r in csv.DictReader(io.StringIO(t)):
            if r.get("광역", "").startswith("대전") and r.get("기초") in GU:
                per[r["기초"]]["goodprice"].append({"cat": r.get("업종1(대분류)"), "name": r.get("업소명"), "addr": r.get("주소"),
                    "menu": r.get("착한가격메뉴 품목1"), "price": r.get("착한가격메뉴 가격1")}); n += 1
        src["goodprice"] = {"dataset": "data.go.kr/data/15172358", "rows": n}
    p = find("15178402")
    if p:
        t = open(p, encoding="utf-8-sig", errors="replace").read(); cnt = {g: Counter() for g in GU}
        for r in csv.DictReader(io.StringIO(t)):
            g = gu_of(r.get("주소", ""))
            if g: cnt[g][(r.get("업종명") or "").strip()] += 1
        for g in GU:
            per[g]["ontong"] = {"total": sum(cnt[g].values()), "top": cnt[g].most_common(15)}
        src["ontong"] = {"dataset": "data.go.kr/data/15178402"}
    if not src:
        print("no raw files - nothing written"); return
    for g, code in GU.items():
        os.makedirs(f"{OUT}/{code}", exist_ok=True)
        json.dump({"gu": g, "checked": CHECKED, "public": False, "note": "323 시험 자료 — 공개 금지, 공식 원문 확인 전", **per[g]},
                  open(f"{OUT}/{code}/deals_draft.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(src, open(f"{OUT}/build_result.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("built", src)

if __name__ == "__main__":
    main()
