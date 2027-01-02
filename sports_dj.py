"""효숲 대전 체육센터 수집기 (308, 시험판)

공식 보정표(ops/sports308/official_v03.json — 대전시·구 누리집과 구가 낸 공공데이터로 확인한 공공 체육시설)에서
이 구의 '공개 후보'만 골라 output/sports.json 으로 쓴다.
- 국민체육진흥공단 공공체육시설 API 는 전화·주소 오류가 많아(308 대조: 전화 13곳 중 6곳만 일치) 화면 값으로 쓰지 않는다.
  공단 자료는 새 시설이 생겼는지 알아보는 용도로만 따로 쓴다(이 파일에서는 호출하지 않음 — 바깥 요청 0).
- 전화는 공식 출처에 번호가 있을 때만 넣는다. 주소가 미확인이거나 공식 출처끼리 다르면 넣지 않는다.
- 강좌(programs)는 아직 없음 → 화면은 '센터 안내'만 보여 준다.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

import city

KST = timezone(timedelta(hours=9))
HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "ops", "sports308", "official_v03.json")
OUT = os.environ.get("OUT_DIR", "output")


def tags_of(name):
    t = []
    if re.search(r"수영", name): t.append("수영")
    if re.search(r"국민체육센터|문화체육센터|스포츠센터|복지센터|어울림센터|체육센터", name): t.append("체육센터")
    if re.search(r"체육관", name): t.append("체육관")
    return t or ["체육시설"]


def build(table=None, area=None):
    table = table or json.load(open(TABLE, encoding="utf-8"))
    area = area or city.AREA
    centers = []
    for i, r in enumerate(table["rows"]):
        if r["gu"] != area or not r.get("publish_candidate") or not r.get("official_addr"):
            continue
        if not r["addr_check"].startswith("일치") and r["addr_check"] != "공식만 있음":
            continue
        s = (r.get("sources") or [{}])[0]
        centers.append({
            "id": f"c{i}", "name": r["official_name"], "area": area, "addr": r["official_addr"],
            "tel": r["official_tel"] if r.get("show_tel") and r.get("official_tel") else "",
            "tags": tags_of(r["official_name"]), "hours": "", "closed": "", "web": "", "apply": "",
            "src": s.get("name", ""), "src_url": s.get("url", ""), "checked": r.get("checked", ""),
        })
    centers.sort(key=lambda c: c["name"])
    # 322: 갱신일 = 보정표를 공식 출처로 마지막 확인한 날(오늘 날짜를 찍지 않음 — 319 혜택 버그와 같은 함정 방지)
    last = max((r.get("checked") or "") for r in table["rows"]) or datetime.now(KST).strftime("%Y-%m-%d")
    return {"updated": last, "centers": centers, "programs": [],
            "centers_only": True, "source": "대전광역시·구 누리집, 구 제공 공공데이터(공식 보정표 308)",
            "table": os.path.basename(TABLE)}


if __name__ == "__main__":
    d = build()
    os.makedirs(OUT, exist_ok=True)
    json.dump(d, open(os.path.join(OUT, "sports.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{city.AREA} 체육센터 {len(d['centers'])}곳 (전화 {sum(1 for c in d['centers'] if c['tel'])}곳)")
