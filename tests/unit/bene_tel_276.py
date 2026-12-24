#!/usr/bin/env python3
"""276 혜택 단위 시험 — 가짜 응답(공공 API 호출 0회)으로 확인한다.

  python3 tests/unit/bene_tel_276.py      (저장소 맨 위에서)

1) 목록 XML 의 servDtlLink '&amp;' 가 한 번만 풀려 '&' 로 저장되는지
2) 지자체 상세조회 가짜 응답(inqplCtadrList)에서 문의 전화가 채워지는지 (예시 번호는 대표가 복지로 화면에서 본 번호)
3) 상세 실패·문의처 없음이면 빈칸 그대로(지어내지 않음), 3번 연속 실패면 멈추는지
4) 나라 사업(scope=nat)은 상세조회를 하지 않는지
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
os.environ.setdefault("CITY", "대전중구")
import benefits as B  # noqa: E402

B.time.sleep = lambda s: None   # 시험에서는 기다리지 않음

LIST_XML = """<?xml version="1.0" encoding="UTF-8"?><wantedList><totalCount>2</totalCount>
<servList><servId>WLF00001230</servId><servNm>다자녀 &amp; 출산 가정 지원</servNm><servDgst>출산 가정 &lt;지원&gt;</servDgst>
<bizChrDeptNm>대전광역시 대덕구 여성가족과</bizChrDeptNm><lifeNmArray>임신 · 출산,영유아</lifeNmArray><inqNum>532</inqNum>
<servDtlLink>https://www.bokjiro.go.kr/ssis-tbu/twataa/wlfareInfo/moveTWAT52011M.do?wlfareInfoId=WLF00001230&amp;wlfareInfoReldBztpCd=02</servDtlLink></servList>
<servList><servId>WLF00000881</servId><servNm>아동 급식 지원</servNm><servDgst>아동 급식</servDgst>
<bizChrDeptNm>대전광역시 교육청소년과</bizChrDeptNm><lifeNmArray>아동</lifeNmArray><inqNum>9</inqNum>
<servDtlLink><![CDATA[https://www.bokjiro.go.kr/x.do?wlfareInfoId=WLF00000881&wlfareInfoReldBztpCd=02]]></servDtlLink></servList>
</wantedList>"""

DTL = {
    # 문의처 이름 + 연락처(일반 모양)
    "WLF00001230": "<wantedDtl><servId>WLF00001230</servId><inqplCtadrList><wlfareInfoDtlCd>010</wlfareInfoDtlCd>"
                   "<wlfareInfoReldNm>대덕구청 여성가족과</wlfareInfoReldNm><wlfareInfoReldCn>042-611-2437</wlfareInfoReldCn></inqplCtadrList>"
                   "<inqplCtadrList><wlfareInfoReldNm>보건복지상담센터</wlfareInfoReldNm><wlfareInfoReldCn>129</wlfareInfoReldCn></inqplCtadrList></wantedDtl>",
    # 칸 이름이 바뀌어 온 경우(번호가 Nm 쪽) + 괄호 모양
    "WLF00000881": "<wantedDtl><inqplCtadrList><wlfareInfoReldNm>042)270-4784</wlfareInfoReldNm><wlfareInfoReldCn>대전광역시 교육청소년과</wlfareInfoReldCn></inqplCtadrList></wantedDtl>",
    "WLF_NOCONTACT": "<wantedDtl><servId>WLF_NOCONTACT</servId></wantedDtl>",
}

ok = fail = 0


def check(cond, msg):
    global ok, fail
    if cond:
        ok += 1; print("  통과", msg)
    else:
        fail += 1; print("  실패", msg)


# 1) 링크 이중 표기
its = B.items(LIST_XML, "servList")
rows = [B.row(it, "local") for it in its]
check(rows[0]["link"].endswith("WLF00001230&wlfareInfoReldBztpCd=02") and "&amp;" not in rows[0]["link"], "링크 '&amp;' → '&' 한 번만 풀림")
check(rows[1]["link"].endswith("WLF00000881&wlfareInfoReldBztpCd=02"), "CDATA 링크도 그대로")
check(rows[0]["n"] == "다자녀 & 출산 가정 지원" and rows[0]["sum"] == "출산 가정 <지원>", "이름·요약 글자 표기 풀림(화면은 esc 로 다시 막음)")
check(rows[0]["tel"] == "" and rows[1]["tel"] == "", "지자체 목록만으로는 전화 빈칸(inqNum 조회수는 안 씀)")

# 2) 상세조회로 전화 채우기
calls = []
def fake(sid):
    calls.append(sid)
    return DTL[sid]
rows[1]["scope"] = "sido"
nat = {"id": "WLF_NAT", "scope": "nat", "tel": "", "n": "나라"}
n, done = B.fill_local_tel(rows + [nat], fetch=fake)
check(rows[0]["tel"] == "042-611-2437" and rows[0]["telTxt"] == "대덕구청 여성가족과 042-611-2437", "구 사업 전화 채움 042-611-2437")
check(rows[1]["tel"] == "042-270-4784", "시 사업 전화 채움 042-270-4784 (칸 바뀜·괄호 모양)")
check("WLF_NAT" not in calls and (n, done) == (2, 2), f"나라 사업은 상세조회 안 함 (호출 {n}, 채움 {done})")

# 3) 문의처 없음·실패
r3 = [{"id": "WLF_NOCONTACT", "scope": "local", "tel": "", "telTxt": ""}]
B.fill_local_tel(r3, fetch=fake)
check(r3[0]["tel"] == "" and r3[0]["telTxt"] == "", "문의처 없으면 빈칸 그대로")
cnt = []
def boom(sid):
    cnt.append(sid); raise RuntimeError("timeout")
r4 = [{"id": f"W{i}", "scope": "local", "tel": ""} for i in range(6)]
n, done = B.fill_local_tel(r4, fetch=boom)
check(len(cnt) == 3 and done == 0 and all(r["tel"] == "" for r in r4), f"3번 연속 실패면 멈춤 (호출 {len(cnt)}회)")

# 4) 전화 모양
check(B.find_tel("문의 042 611 2437") == "042-611-2437" and B.find_tel("1577-1234") == "1577-1234" and B.find_tel("129") == "129"
      and B.find_tel("제120호") == "", "전화 모양 고르기(띄어쓰기·15XX·세 자리·문장 속 숫자 제외)")

# 5) main() 전체 흐름(가짜 서버): 목록 → 아이 사업 고르기 → 상세 전화 → output/benefits.json
import json, tempfile  # noqa: E402
NAT_XML = "<r><totalCount>1</totalCount><servList><servId>WLF_N1</servId><servNm>첫만남이용권 아동 지원</servNm><servDgst>출생 아동</servDgst>" \
          "<jurMnofNm>보건복지부</jurMnofNm><lifeArray>영유아</lifeArray><rprsCtadr>129</rprsCtadr>" \
          "<servDtlLink>https://www.bokjiro.go.kr/a.do?wlfareInfoId=WLF_N1&amp;wlfareInfoReldBztpCd=01</servDtlLink></servList></r>"
LOC1 = LIST_XML.replace("<totalCount>2</totalCount>", "<totalCount>1</totalCount>").split("<servList><servId>WLF00000881")[0] + "</wantedList>"
def fake_get(url, params, tries=3):
    if url == B.NAT: return NAT_XML
    if url == B.LOC_DTL: return DTL[params["servId"]]
    if url == B.LOC: return LOC1 if params.get("sggNm") else "<r><totalCount>0</totalCount></r>"
    raise AssertionError(url)
B.get = fake_get; B.KEY = "가짜"
cwd = os.getcwd(); tmp = tempfile.mkdtemp(prefix="bene276_")
try:
    os.chdir(tmp); B.main()
    out = json.load(open("output/benefits.json", encoding="utf-8"))
finally:
    os.chdir(cwd)
loc = [x for x in out["items"] if x["scope"] == "local"]
check(len(loc) == 1 and loc[0]["tel"] == "042-611-2437", "main(): 구 사업 전화가 저장 파일에 들어감")
check(not any("&amp;" in x["link"] for x in out["items"]), "main(): 저장 파일 링크에 '&amp;' 없음")
check(any(x["scope"] == "nat" and x["tel"] == "129" for x in out["items"]), "main(): 나라 사업 전화(rprsCtadr)는 그대로")

print(f"bene_tel_276: 통과 {ok} / 실패 {fail}")
sys.exit(1 if fail else 0)
