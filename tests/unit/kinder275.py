"""275(피트 필수 ②④): 유치원 수집기 — 값 없음은 None(0 아님), 원장 이름은 저장하지 않음. 가짜 응답으로 실행(키·인터넷 불필요).
실행: CITY=유성 KINDER_KEY=x python3 tests/unit/kinder275.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ.setdefault("CITY", "유성"); os.environ.setdefault("KINDER_KEY", "x")
import kinder
BASIC = [{"kindercode": "k1", "kindername": "시험유치원", "establish": "공립(병설)", "addr": "대전광역시 유성구 시험로 1 (봉명동)", "telno": "042-000-0000",
          "ldgrname": "홍길동", "prmstfcnt": "", "ag3fpcnt": "10", "ag4fpcnt": "", "ag5fpcnt": "0", "mixfpcnt": None, "spcnfpcnt": "-",
          "ppcnt3": "7", "ppcnt4": "", "ppcnt5": "0", "mixppcnt": "", "shppcnt": "", "clcnt3": "1", "pbnttmng": "20262"}]
kinder.call = lambda api, sgg: BASIC if api == "basicInfo2.do" else [{"kindercode": "k1", "vhcl_oprn_yn": "Y", "opra_vhcnt": ""}] if api == "schoolBus.do" else []
kinder.dong_finder = lambda: (lambda gu, addr: "")
d = tempfile.mkdtemp(); os.chdir(d); kinder.main()
k = json.load(open("output/kinder.json"))["kinders"][0]
fails = []
def chk(ok, msg): (print("통과 |", msg) if ok else (print("실패 |", msg), fails.append(msg)))
chk("head" not in k and "홍길동" not in json.dumps(k, ensure_ascii=False), "원장 이름 저장 안 함")
chk(k["capBy"]["4"] is None and k["capBy"]["mix"] is None and k["capBy"]["sp"] is None, "정원 값 없음 → None")
chk(k["capBy"]["5"] == 0 and k["kids"]["5"] == 0, "원문 0 은 0 그대로")
chk(k["cap"] is None, "v3: 총정원 빈칸 + 나이별 일부 값 없음 → 합계도 None(부분 합계 금지)")
chk(kinder.nsum([1, 2, 3]) == 6 and kinder.nsum([1, None]) is None and kinder.nsum([]) is None, "v3: nsum 하나라도 없으면 None")
chk(k["kids"]["4"] is None, "현원 값 없음 → None")
chk(k["bus"]["cnt"] is None, "차량 대수 값 없음 → None")
print("합계:", "실패", len(fails)) ; sys.exit(1 if fails else 0)
