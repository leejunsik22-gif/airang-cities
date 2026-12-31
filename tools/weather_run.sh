#!/usr/bin/env bash
# 318(2026-12-31 대표 승인·피트 보완 조건): 대전 5개 구 날씨 수집 순서·시간 예산·결과 기록
#  - 전체 시간 예산 WX_BUDGET 초(기본 840 = 14분) — 작업 제한 20분 전에 스스로 끝내고 결과를 기록
#  - 앞 구가 '서버 연결 장애'면 다음 구는 빠른 확인(WX_QUICK=1: 첫 요청 1번·10초)으로 같은 장애인지 확인
#  - 연결 장애가 연속 3개 구에서 확인되면 남은 구는 '미시도(서버 연결 장애)'로 기록(무조건 건너뛰지 않음)
#  - 실패·미시도 구는 출력 파일이 없어 검문(gate)이 직전 공개본·review 본을 그대로 둠
#  - 결과: logs/weather_run.json (구별 성공 / 수집 실패 / 미시도 + 이유) · 실패 구 목록은 $GITHUB_ENV 의 FAILED
# 사용: bash tools/weather_run.sh   (저장소 맨 위에서)
set -u -o pipefail
BUDGET=${WX_BUDGET:-840}
PY=${WX_PY:-python3}
START=$(date +%s)
export WX_DEADLINE=$((START + BUDGET))
CONN_LIMIT=${WX_CONN_LIMIT:-3}
PAIRS=${WX_PAIRS:-"대전동구:djdonggu 대전중구:djjunggu 대전서구:djseogu 유성:yuseong 대덕:daedeok"}
mkdir -p logs; : > logs/weather.txt; : > logs/.weather_run.tsv
FAILED=""; CONN=0
for pair in $PAIRS; do
  c=${pair%%:*}; d=${pair##*:}; rm -rf output; mkdir -p output
  left=$((WX_DEADLINE - $(date +%s)))
  if [ "$left" -lt 60 ]; then
    res="미시도"; why="시간 예산 소진(남은 ${left}초)"
  elif [ "$CONN" -ge "$CONN_LIMIT" ]; then
    res="미시도"; why="서버 연결 장애 — 앞의 ${CONN}개 구 연속 응답 없음"
  else
    q=0; [ "$CONN" -gt 0 ] && q=1
    rc=0; CITY=$c WX_QUICK=$q $PY -u weather.py 2>&1 | tee -a logs/weather.txt || rc=$?
    case $rc in
      0) res="성공"; why=""; CONN=0 ;;
      3) res="수집 실패"; why="서버 연결 장애(응답 없음)$([ $q = 1 ] && echo ' · 빠른 확인')"; CONN=$((CONN + 1)) ;;
      4) res="미시도"; why="시간 예산 — 요청 중단" ;;
      2) res="수집 실패"; why="자료 부족(기상청 응답은 옴)"; CONN=0 ;;
      *) res="수집 실패"; why="기타 오류(종료 코드 $rc)" ;;
    esac
  fi
  [ "$res" = "성공" ] || { echo "::warning::$c 날씨 $res — $why (직전 공개본 유지)"; FAILED="$FAILED $c"; }
  printf '%s\t%s\t%s\t%s\n' "$d" "$c" "$res" "$why" >> logs/.weather_run.tsv
  $PY tools/gate.py --city $d --in output --out data/$d --only weather.json --review review/$d || echo "::warning::$c 날씨 검문 실패"   # 날씨 항목만 갱신(다른 자료 상태는 보존)
done
END=$(date +%s)
$PY - "$START" "$END" "$BUDGET" <<'PYEOF'
import json, sys
from datetime import datetime, timezone, timedelta
s, e, b = map(int, sys.argv[1:4]); KST = timezone(timedelta(hours=9))
res = {}
for ln in open("logs/.weather_run.tsv", encoding="utf-8"):
    d, c, r, w = (ln.rstrip("\n").split("\t") + [""] * 4)[:4]
    res[d] = {"area": c, "result": r, "reason": w}
summ = {k: sum(1 for v in res.values() if v["result"] == k) for k in ("성공", "수집 실패", "미시도")}
json.dump({"run_at": datetime.fromtimestamp(s, KST).strftime("%Y-%m-%d %H:%M"), "elapsed_s": e - s, "budget_s": b,
           "summary": summ, "results": res,
           "note": "성공=새 날씨 반영 · 수집 실패=시도했으나 못 받음 · 미시도=시간 예산·연속 연결 장애로 요청 안 함 — 실패·미시도 구는 직전 공개본 유지"},
          open("logs/weather_run.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("날씨 수집 결과:", summ, f"({e - s}초 / 예산 {b}초)")
PYEOF
rm -f logs/.weather_run.tsv
[ -n "${GITHUB_ENV:-}" ] && echo "FAILED=$FAILED" >> "$GITHUB_ENV"
echo "FAILED=$FAILED"
exit 0
