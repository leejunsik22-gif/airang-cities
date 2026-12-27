"""299: 특목·자사고 목록에서 이름만 비슷한 일반 학교를 빼는지 (가상 행)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import elite as e
fails = []
def chk(ok, msg): print(("통과 | " if ok else "실패 | ") + msg); (None if ok else fails.append(msg))
row = lambda n, hs="특목고", line="": {"SCHUL_NM": n, "HS_SC_NM": hs, "SPCLY_PURPS_HS_ORD_NM": line}
for n in e.NOT_ELITE:
    chk(e.kind_of(row(n, "일반고"), "x") == "" and e.kind_of(row(n, "특목고", "과학계열"), "x") == "", f"{n} 빠짐")
chk(e.kind_of(row("대전동신과학고등학교", "특목고", "과학계열"), "대전") == "과학고", "대전동신과학고 = 과학고")
chk(e.kind_of(row("대전외국어고등학교", "특목고", "외국어계열"), "대전") == "외고", "대전외고 = 외고")
chk(e.kind_of(row("세종국제고등학교", "특목고", "국제계열"), "세종") == "국제고", "세종국제고 = 국제고")
chk(e.kind_of(row("대전대성고등학교", "자율고"), "대전") == "자사고(광역)", "대전대성고 = 광역 자사고")
chk(e.kind_of(row("대전과학고등학교", "특목고", "과학계열"), "대전") == "영재학교", "대전과학고 = 영재학교")
chk(sum(e.EXPECT.values()) == 96, "공식 수 합계 96")
print("합계: 실패", len(fails))
