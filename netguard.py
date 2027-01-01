"""319(2027-01-02): 공공데이터포털 수집기 공통 '연결 지킴이' — 병원(hospitals.py)·혜택(benefits.py)이 같이 쓴다.
배경: 12-24 이후 공공데이터포털·복지로 '연결 시간 초과'가 잦음. 예전 수집기는 요청 하나에 60초 × 3번을 기다려,
서버가 멈추면 한 구에서만 16분을 쓰고 끝내 실패했다(12-27·01-01 유성). 이 모듈이 정하는 것:
  ① 요청 하나 제한 시간(기본 20초) ② 한 번 실행의 전체 시간 예산(기본 300초 — 예산이 모자라면 새 요청을 시작하지 않음)
  ③ 연결 장애(시간 초과·연결 끊김)가 연달아 STREAK 번(기본 3)이면 남은 요청은 '미시도'로 멈춤 — 한 번 실패로 바로 포기하지 않음
  ④ 결과를 '성공 / 수집 실패 / 미시도' 로 나눠 logs/collect_<폴더>.json 에 남김(관리자·감시가 읽음)
318(날씨)과 같은 원칙이다. 318 은 weather.py 안에 따로 구현돼 있고 이 파일과 겹치지 않는다(반영 순서 무관).
비밀값(키)·주소·응답 본문은 기록하지 않는다 — 오류는 종류만."""
import http.client
import json
import os
import socket
import ssl
import time
import urllib.error
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))


def _env_f(name, default):
    try:
        return float(os.environ.get(name, "") or default)
    except ValueError:
        return float(default)


def conn_error(e):
    """연결 장애인가(다시 해 볼 수는 있지만 서버·길이 막힌 것): 시간 초과·연결 끊김·연결 거절·SSL 악수 시간 초과.
    HTTP 응답(403·500 등)은 서버가 '대답은 한' 것이라 연결 장애가 아니다."""
    if isinstance(e, urllib.error.HTTPError):
        return False
    if isinstance(e, urllib.error.URLError):
        r = e.reason
        return isinstance(r, (TimeoutError, socket.timeout, ConnectionError, OSError)) or "timed out" in str(r).lower()
    if getattr(e, "conn", None) is True:   # 수집기가 감싼 안전 오류(_SafeErr)가 들고 온 표시
        return True
    return isinstance(e, (TimeoutError, socket.timeout, ConnectionError, http.client.RemoteDisconnected,
                          http.client.IncompleteRead, ssl.SSLError))


class Skip(RuntimeError):
    """미시도 — 고정 문구만 담음(주소·키 없음)"""


class Guard:
    def __init__(self, budget_s=300, req_timeout=20, streak=3, quick=None, clock=None):
        self.clock = clock or time.monotonic
        self.budget = _env_f("COLLECT_BUDGET_S", budget_s)
        self.req_timeout = _env_f("COLLECT_REQ_TIMEOUT", req_timeout)
        self.limit = int(_env_f("COLLECT_STREAK", streak))
        if quick is None:
            quick = os.environ.get("COLLECT_QUICK", "") == "1"
        # 빠른 확인: 같은 작업에서 앞 수집기가 이미 연결 장애를 봤으면, 첫 요청이 또 연결 장애일 때 바로 멈춤(성공하면 평소대로)
        self.streak = self.limit - 1 if quick and self.limit > 1 else 0
        self.quick = bool(quick)
        self.t0 = self.clock()
        self.calls = self.ok = self.conn_fail = self.other_fail = self.skipped = 0
        self.budget_hit = False
        self.stop_why = ""

    def left(self):
        return self.budget - (self.clock() - self.t0)

    def begin(self):
        """요청 하나를 시작해도 되나 — 되면 이번 요청의 제한 시간(초)을 돌려주고, 안 되면 Skip"""
        if self.streak >= self.limit:
            self.skipped += 1
            self.stop_why = self.stop_why or f"연결 장애 {self.limit}번 연속"
            raise Skip(f"[안전] 미시도 — {self.stop_why}")
        left = self.left()
        if left < min(self.req_timeout, 5):
            self.skipped += 1
            self.budget_hit = True
            self.stop_why = self.stop_why or "시간 예산 소진"
            raise Skip(f"[안전] 미시도 — {self.stop_why}")
        self.calls += 1
        return max(1.0, min(self.req_timeout, left))

    def done(self, err=None):
        if err is None:
            self.ok += 1
            self.streak = 0
        elif conn_error(err):
            self.conn_fail += 1
            self.streak += 1
        else:
            self.other_fail += 1
            self.streak = 0

    def verdict(self, saved, partial=""):
        """(결과, 이유, 종료 코드): 0 성공 / 2 수집 실패(자료 부족·응답 오류) / 3 수집 실패(서버 연결 장애) / 4 미시도(시간 예산)"""
        if saved:
            return "성공", partial, 0
        if self.budget_hit and self.ok == 0:
            return "미시도", "시간 예산 소진", 4
        if self.conn_fail and self.ok == 0:
            return "수집 실패", "서버 연결 장애(시간 초과·연결 끊김)", 3
        return "수집 실패", "자료 부족 또는 응답 오류", 2

    def stats(self):
        return {"calls": self.calls, "ok": self.ok, "conn_fail": self.conn_fail, "other_fail": self.other_fail,
                "skipped": self.skipped, "quick": self.quick, "budget_s": self.budget, "req_timeout_s": self.req_timeout}


def record(kind, folder, area, result, reason, stats, path=None):
    """logs/collect_<폴더>.json 에 이번 결과를 합쳐 적는다(구마다 파일 하나 — 동시에 도는 작업끼리 충돌 없음)."""
    if not folder:
        return None
    path = path or os.path.join("logs", f"collect_{folder}.json")
    try:
        cur = json.load(open(path, encoding="utf-8"))
        if not isinstance(cur, dict):
            cur = {}
    except (OSError, ValueError):
        cur = {}
    now = datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    cur.update(folder=folder, area=area, run_at=now)
    cur[kind] = {"result": result, "reason": reason, "at": now, **(stats or {})}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=1)
    return path
