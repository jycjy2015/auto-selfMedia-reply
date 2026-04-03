"""面向安全本地开发的内存调度器脚手架。"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class ScheduledJob:
    job_id: str
    func_name: str
    type: str
    minutes: Optional[int] = None
    cron: Optional[str] = None
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    added_at: datetime = field(default_factory=datetime.now)
    next_run_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    paused_at: Optional[datetime] = None
    status: str = "scheduled"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "func": self.func_name,
            "type": self.type,
            "minutes": self.minutes,
            "cron": self.cron,
            "args": list(self.args),
            "kwargs": dict(self.kwargs),
            "status": self.status,
            "added_at": self.added_at.isoformat(),
            "next_run_at": self.next_run_at.isoformat() if self.next_run_at else None,
            "last_run_at": self.last_run_at.isoformat() if self.last_run_at else None,
            "paused_at": self.paused_at.isoformat() if self.paused_at else None,
        }


class TaskScheduler:
    """简单的内存调度任务元数据管理器。"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._scheduler = None
        self._jobs: Dict[str, ScheduledJob] = {}
        self._running = False
        logger.info("Task scheduler initialized")

    def start(self):
        if self._running:
            logger.warning("Task scheduler is already running")
            return
        self._running = True
        logger.info("Task scheduler started")

    def shutdown(self, wait: bool = True):
        if not self._running:
            return
        if self._scheduler:
            self._scheduler.shutdown(wait=wait)
        self._running = False
        logger.info("Task scheduler stopped")

    def add_interval_job(
        self,
        func: Callable,
        minutes: int = 60,
        args: tuple = None,
        kwargs: dict = None,
        name: str = None,
    ) -> str:
        if minutes <= 0:
            raise ValueError("minutes must be greater than 0")
        job_id = name or f"job_{len(self._jobs) + 1}"
        now = datetime.now()
        self._jobs[job_id] = ScheduledJob(
            job_id=job_id,
            func_name=self._resolve_func_name(func),
            type="interval",
            minutes=minutes,
            args=args or (),
            kwargs=kwargs or {},
            added_at=now,
            next_run_at=now + timedelta(minutes=minutes),
        )
        logger.info("Added interval job: %s every %s minutes", job_id, minutes)
        return job_id

    def add_cron_job(
        self,
        func: Callable,
        hour: int = None,
        minute: int = 0,
        args: tuple = None,
        kwargs: dict = None,
        name: str = None,
    ) -> str:
        if minute < 0 or minute > 59:
            raise ValueError("minute must be in 0..59")
        if hour is not None and (hour < 0 or hour > 23):
            raise ValueError("hour must be in 0..23")
        job_id = name or f"job_{len(self._jobs) + 1}"
        cron_expr = f"{minute} {hour} * * *" if hour is not None else f"{minute} * * * *"
        now = datetime.now()
        self._jobs[job_id] = ScheduledJob(
            job_id=job_id,
            func_name=self._resolve_func_name(func),
            type="cron",
            cron=cron_expr,
            args=args or (),
            kwargs=kwargs or {},
            added_at=now,
            next_run_at=self._calculate_next_cron_run(now, hour=hour, minute=minute),
        )
        logger.info("Added cron job: %s schedule=%s", job_id, cron_expr)
        return job_id

    def remove_job(self, job_id: str):
        if job_id in self._jobs:
            logger.info("Removed job: %s", job_id)
            if self._scheduler:
                self._scheduler.remove_job(job_id)
            del self._jobs[job_id]

    def pause_job(self, job_id: str):
        job = self._jobs.get(job_id)
        if not job:
            return
        job.status = "paused"
        job.paused_at = datetime.now()
        logger.info("Paused job: %s", job_id)
        if self._scheduler:
            self._scheduler.pause_job(job_id)

    def resume_job(self, job_id: str):
        job = self._jobs.get(job_id)
        if not job:
            return
        job.status = "scheduled"
        now = datetime.now()
        if job.type == "interval":
            job.next_run_at = now + timedelta(minutes=job.minutes or 60)
        else:
            job.next_run_at = self._calculate_next_cron_run(now, *self._parse_cron(job.cron))
        job.paused_at = None
        logger.info("Resumed job: %s", job_id)
        if self._scheduler:
            self._scheduler.resume_job(job_id)

    def mark_job_executed(self, job_id: str, ran_at: Optional[datetime] = None):
        job = self._jobs.get(job_id)
        if not job:
            return
        ran_at = ran_at or datetime.now()
        job.last_run_at = ran_at
        if job.type == "interval":
            job.next_run_at = ran_at + timedelta(minutes=job.minutes or 60)
        else:
            job.next_run_at = self._calculate_next_cron_run(ran_at, *self._parse_cron(job.cron))

    def get_due_jobs(self, now: Optional[datetime] = None) -> Dict[str, Dict[str, Any]]:
        now = now or datetime.now()
        due = {}
        for job_id, job in self._jobs.items():
            if job.status != "scheduled" or not job.next_run_at:
                continue
            if job.next_run_at <= now:
                due[job_id] = job.to_dict()
        return due

    def get_jobs(self) -> Dict[str, Dict[str, Any]]:
        return {job_id: job.to_dict() for job_id, job in self._jobs.items()}

    def is_running(self) -> bool:
        return self._running

    def _resolve_func_name(self, func: Callable) -> str:
        return func.__name__ if hasattr(func, "__name__") else str(func)

    def _parse_cron(self, cron_expr: Optional[str]) -> tuple[Optional[int], int]:
        if not cron_expr:
            return None, 0
        minute_text, hour_text, *_ = cron_expr.split()
        return (None if hour_text == "*" else int(hour_text), int(minute_text))

    def _calculate_next_cron_run(self, now: datetime, hour: Optional[int], minute: int) -> datetime:
        if hour is None:
            candidate = now.replace(second=0, microsecond=0, minute=minute)
            if candidate <= now:
                candidate += timedelta(hours=1)
            return candidate

        candidate = now.replace(second=0, microsecond=0, hour=hour, minute=minute)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate
