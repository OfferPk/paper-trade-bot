"""Lagatar paper scan service — scheduled agent runs ke baghair.

Chief hukm 2026-12-31 15:38 PKT: "bot scan muse sy Kara lo us mai
koi limit ni hai laga rahy ga scan py".

Ye foreground process systemd ke neechay chalta hai:
- scalp-scan --execute har 5 minute candle band honay ke foran baad
- cohort-scan --execute har :01 aur :31 PKT (30 minute candle close)

Har job alag subprocess hai taake ek scan hang ho to timeout par
rukay aur service zinda rahe. Duplicate hifazat cli ke shared
scan_guard lock/slot se aati hai, is liye scheduled scan aur service
ek saath aa jayen tab bhi ek hi slot chalega.

Sirf paper/shadow farzi paisa. Asal paisa, login ya order ka koi
rasta yahan nahi; tamam gates asal cli command ke andar barqarar hain.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_DIR = Path(
    "/home/hatch/workspace/goals/paper-trade-seekhna-farzi-paisa/"
    "hidden_files")
SCALP_OFFSET_SECONDS = 5
COHORT_OFFSET_SECONDS = 60
# Cohort entry signal-age hadd 120 second hai; service sirf usi
# khirki mein cohort chalati hai. Der ho jaye to agla slot, purani
# candle par zabardasti entry nahi.
COHORT_WINDOW_SECONDS = 110
SCALP_WINDOW_SECONDS = 240
JOB_TIMEOUT_SECONDS = 240
MAX_LOG_BYTES = 10 * 1024 * 1024
SUMMARY_RE = re.compile(
    r"(entry|exit|khuli|band|win|lose|balance|wallet|signal|"
    r"liquidation|kill|daily|portfolio|total trade)",
    re.IGNORECASE)


def _floor(now: datetime, minutes: int) -> datetime:
    local = now.astimezone(PKT)
    return local.replace(minute=(local.minute // minutes) * minutes,
                         second=0, microsecond=0)


def due_jobs(now: datetime) -> list[tuple[str, datetime]]:
    """Is lamhay due jobs: (command, slot_start_pkt)."""
    local = now.astimezone(PKT)
    jobs: list[tuple[str, datetime]] = []
    cohort_slot = _floor(local, 30)
    cohort_age = (local - cohort_slot).total_seconds()
    if COHORT_OFFSET_SECONDS <= cohort_age <= COHORT_WINDOW_SECONDS:
        jobs.append(("cohort-scan", cohort_slot))
    scalp_slot = _floor(local, 5)
    scalp_age = (local - scalp_slot).total_seconds()
    if SCALP_OFFSET_SECONDS <= scalp_age <= SCALP_WINDOW_SECONDS:
        jobs.append(("scalp-scan", scalp_slot))
    return jobs


def next_due(now: datetime) -> datetime:
    """Agla scan waqt PKT (scalp ya cohort, jo pehle aaye)."""
    local = now.astimezone(PKT)
    candidates: list[datetime] = []
    for minutes, offset in ((5, SCALP_OFFSET_SECONDS),
                            (30, COHORT_OFFSET_SECONDS)):
        slot = _floor(local, minutes)
        due = slot + timedelta(seconds=offset)
        if due <= local:
            due += timedelta(minutes=minutes)
        candidates.append(due)
    return min(candidates)


def _atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


class ContinuousScanner:
    def __init__(self, log_dir: Path, repo_root: Path = REPO_ROOT,
                 python: str = sys.executable):
        self.log_dir = Path(log_dir)
        self.repo_root = Path(repo_root)
        self.python = python
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.log_dir / "continuous-scan.jsonl"
        self.human_log_path = self.log_dir / "continuous-scan.log"
        self.state_path = self.log_dir / "continuous-scan-state.json"
        self.stop_requested = False
        self.started_at = datetime.now(PKT)
        self.last_jobs: dict[str, dict] = {}
        self._seen_slots: set[str] = set()

    # -- logging ---------------------------------------------------
    def _rotate_human_log(self) -> None:
        try:
            if self.human_log_path.stat().st_size < MAX_LOG_BYTES:
                return
        except OSError:
            return
        for idx in range(4, 0, -1):
            src = self.human_log_path.with_name(
                f"{self.human_log_path.name}.{idx}")
            dst = self.human_log_path.with_name(
                f"{self.human_log_path.name}.{idx + 1}")
            if src.exists():
                os.replace(src, dst)
        os.replace(self.human_log_path,
                   self.human_log_path.with_name(
                       f"{self.human_log_path.name}.1"))

    def log_event(self, event: dict, output: str = "") -> None:
        event = dict(event)
        event.setdefault("at_pkt", datetime.now(PKT).isoformat())
        event.setdefault("paper_only", True)
        with self.index_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self._rotate_human_log()
        with self.human_log_path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n[{event['at_pkt']}] {event.get('event')} "
                     f"{event.get('command', '')} "
                     f"slot={event.get('slot_start_pkt', '')} "
                     f"status={event.get('status', '')} "
                     f"exit={event.get('exit_code', '')}\n")
            if output:
                fh.write(output)
                if not output.endswith("\n"):
                    fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        print(f"[{event['at_pkt']}] {event.get('event')} "
              f"{event.get('command', '')} {event.get('status', '')}",
              flush=True)

    def write_state(self, status: str = "running") -> None:
        now = datetime.now(PKT)
        _atomic_write_json(self.state_path, {
            "paper_only": True,
            "service": "paper-trade-continuous-scan",
            "status": status,
            "pid": os.getpid(),
            "started_at_pkt": self.started_at.isoformat(),
            "heartbeat_at_pkt": now.isoformat(),
            "next_due_pkt": next_due(now).isoformat(),
            "cadence": {
                "scalp-scan": "har 5 minute, candle close +5 second",
                "cohort-scan": "har :01 aur :31 PKT",
            },
            "last_jobs": self.last_jobs,
            "index_log": str(self.index_path),
            "human_log": str(self.human_log_path),
        })

    # -- jobs ------------------------------------------------------
    def run_job(self, command: str, slot: datetime) -> dict:
        slot_key = f"{command}:{slot.isoformat()}"
        started = datetime.now(PKT)
        cmd = [self.python, "-m", "paper_trade_bot.cli",
               command, "--execute"]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(self.repo_root / "src")
        env["TZ"] = "Asia/Karachi"
        self.log_event({
            "event": "job_start", "command": command,
            "slot_start_pkt": slot.isoformat(), "status": "started",
            "started_at_pkt": started.isoformat(),
        })
        try:
            proc = subprocess.run(
                cmd, cwd=self.repo_root, env=env, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=JOB_TIMEOUT_SECONDS, check=False)
            output = proc.stdout or ""
            exit_code = proc.returncode
            status = ("completed" if exit_code == 0 else
                      "skipped_duplicate" if exit_code == 75 else "failed")
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout.decode() if isinstance(exc.stdout, bytes)
                      else (exc.stdout or ""))
            exit_code = 124
            status = "timeout"
        finished = datetime.now(PKT)
        summary = [line.strip() for line in output.splitlines()
                   if SUMMARY_RE.search(line)][-12:]
        event = {
            "event": "job_finish", "command": command,
            "slot_start_pkt": slot.isoformat(), "status": status,
            "exit_code": exit_code,
            "started_at_pkt": started.isoformat(),
            "finished_at_pkt": finished.isoformat(),
            "duration_seconds": round(
                (finished - started).total_seconds(), 3),
            "summary_lines": summary,
        }
        self.log_event(event, output=output)
        try:
            # Exchange health snapshot taaza karo taake dashboard par
            # ghantay-war timeout/data_fail ginti dikhti rahe. Ye sirf
            # report hai; fail ho to scan par koi asar nahi.
            from .exchange_health import write_snapshot
            write_snapshot()
            from .slippage_diary import write_snapshot as _diary_snapshot
            _diary_snapshot()
            from .session_diary import write_snapshot as _session_snapshot
            _session_snapshot()
            from .market_breadth import write_snapshot as _breadth_snapshot
            _breadth_snapshot()
            from .coin_offenders import write_snapshot as _coin_snapshot
            _coin_snapshot()
            from .exit_reason_audit import write_snapshot as _exit_snapshot
            _exit_snapshot()
            from .open_trade_board import write_snapshot as _open_snapshot
            _open_snapshot()
            from .signal_balance_diary import write_snapshot as _signal_snapshot
            _signal_snapshot()
            from .cross_exchange_diary import write_snapshot as _cross_snapshot
            _cross_snapshot()
            from .portfolio_report import write_snapshot as _report_snapshot
            _report_snapshot()
            from .capital_drawdown_diary import (
                write_snapshot as _dd_snapshot)
            _dd_snapshot()
            from .sample_confidence import (
                write_snapshot as _sample_snapshot)
            _sample_snapshot()
            from .open_trade_diary import (
                write_snapshot as _diary2_snapshot)
            _diary2_snapshot()
            from .atr_bucket_diary import (
                write_snapshot as _atr_snapshot)
            _atr_snapshot()
            from .mae_mfe_diary import (
                write_snapshot as _mae_snapshot)
            _mae_snapshot()
            from .gate_pass_margin_diary import (
                write_snapshot as _gate_snapshot)
            _gate_snapshot()
            from .rsi_bucket_diary import (
                write_snapshot as _rsi_snapshot)
            _rsi_snapshot()
            from .six_diary_pack import (
                write_snapshot as _six_snapshot)
            _six_snapshot()
            from .ten_diary_pack import (
                write_snapshot as _ten_snapshot)
            _ten_snapshot()
            from .order_book_depth import (
                write_snapshot as _depth_snapshot)
            _depth_snapshot()
            from .limit_market_shadow import (
                write_snapshot as _limit_snapshot)
            # 60s fill faisla yahin deferred hota hai, entry
            # raastay par nahi — 120s hadd par asar sifar.
            _limit_snapshot(resolve=True)
            from .latency_capture import (
                write_snapshot as _latency_snapshot)
            _latency_snapshot()
            from .volume_baseline_audit import write_snapshot as _vb_snapshot
            _vb_snapshot()
            from .gate_vector_capture import write_snapshot as _gv_snapshot
            _gv_snapshot()
            from .near_miss_forward_shadow import (
                write_snapshot as _nm_snapshot)
            # Forward resolution deferred hai, entry raastay par
            # nahi; group cap/timeout module ke andar hai.
            _nm_snapshot(resolve=True)
        except Exception:
            pass
        self.last_jobs[command] = event
        self._seen_slots.add(slot_key)
        self.write_state()
        return event

    def run_due(self, now: datetime | None = None) -> list[dict]:
        results = []
        for command, slot in due_jobs(now or datetime.now(PKT)):
            if f"{command}:{slot.isoformat()}" in self._seen_slots:
                continue
            results.append(self.run_job(command, slot))
            if self.stop_requested:
                break
        return results

    # -- main loop -------------------------------------------------
    def serve(self) -> int:
        def _stop(signum, _frame):
            self.stop_requested = True
            self.log_event({"event": "stop_requested",
                            "status": f"signal {signum}"})

        signal.signal(signal.SIGTERM, _stop)
        signal.signal(signal.SIGINT, _stop)
        previous = {}
        if self.state_path.exists():
            try:
                previous = json.loads(
                    self.state_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                previous = {}
        self.log_event({
            "event": "service_start", "status": "running",
            "pid": os.getpid(),
            "recovered_from_pid": previous.get("pid"),
            "previous_heartbeat_pkt": previous.get("heartbeat_at_pkt"),
            "cadence": "scalp har 5m; cohort :01/:31 PKT",
        })
        self.write_state()
        last_heartbeat = time.monotonic()
        while not self.stop_requested:
            self.run_due()
            now = datetime.now(PKT)
            wait = max(1.0, min(5.0,
                                (next_due(now) - now).total_seconds()))
            if time.monotonic() - last_heartbeat >= 30:
                self.write_state()
                last_heartbeat = time.monotonic()
            time.sleep(wait)
        self.write_state(status="stopped")
        self.log_event({"event": "service_stop", "status": "stopped"})
        return 0


def cmd_continuous_scan(args) -> int:
    scanner = ContinuousScanner(Path(args.log_dir))
    if getattr(args, "once", None):
        now = datetime.now(PKT)
        if args.once == "due":
            results = scanner.run_due(now)
            if not results:
                scanner.log_event({
                    "event": "once_due", "status": "koi job due nahi",
                    "next_due_pkt": next_due(now).isoformat()})
            return 0
        minutes = 5 if args.once == "scalp-scan" else 30
        scanner.run_job(args.once, _floor(now, minutes))
        return 0
    return scanner.serve()
