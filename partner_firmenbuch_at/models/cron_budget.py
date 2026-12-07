# Copyright 2026 Biricon IT Services GmbH
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
"""Time budget and progress reporting for cron jobs that are killed after ``limit_time_real_cron`` (120 s).

A job that cannot finish within the budget stores its state, reports ``remaining > 0`` and is called again
right away by the cron framework ("partially done") - nothing is lost when the process is stopped.
"""
import json
import sys
import time

from odoo.addons.base.models.ir_cron import MIN_TIME_PER_JOB
from odoo.modules import module as odoo_module

JOB_SECONDS = 70  # no new work after this many seconds of one job
ROUND_SECONDS = 85  # ... and after this many seconds of the round the job is part of (hard limit: 120 s)

# The 120 s of the cron worker do not count per job: the watchdog is fed once per round, and a round runs
# every job that is due, one after the other. A job that starts late in a round has less than its own budget.
_round = {"key": None, "start": None}


def note_round():
    """Called at the start of every cron job of this process: remember when the current round began. A round
    is recognised by the cursor ``_process_jobs_loop`` holds for it; the first job seen marks its start."""
    frame, key = sys._getframe(1), None
    for _i in range(12):
        if frame is None:
            break
        if frame.f_code.co_name == "_process_jobs_loop":
            key = frame.f_locals.get("cron_cr")
            break
        frame = frame.f_back
    if key is None:  # called by hand or by a test: no round
        _round["key"] = _round["start"] = None
    elif key is not _round["key"]:
        _round["key"], _round["start"] = key, time.monotonic()


def job_deadline(env, seconds=JOB_SECONDS):
    """Monotonic point in time after which this cron process starts no more work."""
    end = env.context.get("cron_end_time")
    deadline = (end - MIN_TIME_PER_JOB if end else time.monotonic()) + seconds
    if end and _round["start"] is not None:
        deadline = min(deadline, _round["start"] + ROUND_SECONDS)
    return deadline


def job_progress(env, processed=0, remaining=0):
    """Commit and report progress; ``remaining > 0`` makes the framework call the job again."""
    if odoo_module.current_test:
        return
    env["ir.cron"]._commit_progress(processed, remaining=remaining)


def load_state(env, key):
    raw = env["ir.config_parameter"].sudo().get_param(key) or ""
    try:
        state = json.loads(raw)
    except ValueError:
        return None
    return state if isinstance(state, dict) else None


def save_state(env, key, state):
    """``None`` removes the state (job finished)."""
    env["ir.config_parameter"].sudo().set_param(key, json.dumps(state) if state is not None else False)
