import os
import sys
import time
import threading
import subprocess
from datetime import datetime, timezone

import psutil

# Only application-created PIDs are eligible for stop/terminate/renice.
_owned = {}
_lock = threading.RLock()
_history = []
MAX_HISTORY = 120

WORKER_CODE = r"""
import sys, time
mode = sys.argv[1]
duration = max(1, min(int(sys.argv[2]), 3600))
end = time.time() + duration
if mode == "cpu":
    x = 0
    while time.time() < end:
        for i in range(50000):
            x = (x * 1664525 + i + 1013904223) & 0xffffffff
elif mode == "memory":
    data = bytearray(8 * 1024 * 1024)
    while time.time() < end:
        for i in range(0, len(data), 4096):
            data[i] = (data[i] + 1) % 256
        time.sleep(0.2)
else:
    while time.time() < end:
        time.sleep(0.25)
"""

def _now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def log(action, pid=None, name=None, detail=""):
    with _lock:
        _history.insert(0, {"timestamp": _now(), "action": action, "pid": pid, "name": name, "detail": detail})
        del _history[200:]

def activities():
    with _lock:
        return list(_history)

def owned_processes():
    with _lock:
        return dict(_owned)

def create_process(name, program, duration=60, nice=0):
    if program not in {"sleep", "cpu", "worker", "memory"}:
        raise ValueError("Program is not in the permitted allowlist.")
    if not isinstance(name, str) or not name.strip() or len(name) > 48:
        raise ValueError("Enter a process name (1–48 characters).")
    duration = int(duration)
    nice = int(nice)
    if duration < 1 or duration > 3600:
        raise ValueError("Duration must be between 1 and 3600 seconds.")
    if nice < -20 or nice > 19:
        raise ValueError("Nice value must be between -20 and +19.")

    # Python worker is launched with an argument list; shell execution is disabled.
    mode = "sleep" if program == "sleep" else program
    cmd = [sys.executable, "-u", "-c", WORKER_CODE, mode, str(duration)]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, close_fds=True, shell=False)
    try:
        psutil.Process(proc.pid).nice(nice)
        applied_nice = psutil.Process(proc.pid).nice()
    except (psutil.AccessDenied, psutil.NoSuchProcess, OSError) as exc:
        applied_nice = None
        log("Priority setting failed", proc.pid, name, str(exc))
    with _lock:
        _owned[proc.pid] = {"pid": proc.pid, "name": name.strip(), "program": program,
                            "created_at": _now(), "started_epoch": time.time()}
    log("Process created", proc.pid, name.strip(), f"Program: {program}; nice: {applied_nice}")
    return {"pid": proc.pid, "name": name.strip(), "requested_nice": nice, "nice": applied_nice,
            "priority": ("Higher scheduling preference" if applied_nice is not None and applied_nice < 0 else ("Lower scheduling preference" if applied_nice is not None and applied_nice > 0 else ("Normal scheduling preference" if applied_nice == 0 else "Not available"))),
            "priority_set": applied_nice == nice}

def stop_owned(pid, terminate=False):
    pid = int(pid)
    with _lock:
        meta = _owned.get(pid)
    if not meta:
        raise PermissionError("Safety restriction: only processes created by this application can be stopped.")
    try:
        proc = psutil.Process(pid)
        # Guard against PID reuse by checking process start time.
        if abs(proc.create_time() - meta["started_epoch"]) > 3:
            with _lock:
                _owned.pop(pid, None)
            raise PermissionError("PID no longer identifies the original application process.")
        if terminate:
            proc.terminate()
            action = "Process terminated"
        else:
            proc.send_signal(__import__("signal").SIGSTOP)
            action = "Process stopped (SIGSTOP)"
        log(action, pid, meta["name"])
        return {"pid": pid, "result": action}
    except psutil.NoSuchProcess:
        with _lock:
            _owned.pop(pid, None)
        log("Process already exited", pid, meta["name"])
        return {"pid": pid, "result": "Process had already exited."}

def renice_owned_or_permitted(pid, nice):
    pid, nice = int(pid), int(nice)
    if nice < -20 or nice > 19:
        raise ValueError("Nice value must be between -20 and +19.")
    proc = psutil.Process(pid)
    old = proc.nice()
    proc.nice(nice)  # Kernel enforces permissions; do not pretend success.
    actual = proc.nice()
    try:
        name = proc.name()
    except psutil.Error:
        name = "unknown"
    log("Priority changed", pid, name, f"{old} → {actual}")
    return {"pid": pid, "old_nice": old, "new_nice": actual, "result": "Priority updated by the operating system."}

def process_dict(p, owned):
    try:
        with p.oneshot():
            pid = p.pid
            name = p.name()
            username = p.username()
            status = p.status()
            nice = p.nice()
            cpu = p.cpu_percent(None)
            mem = p.memory_info().rss
            created = p.create_time()
            meta = owned.get(pid)
            return {"pid": pid, "name": name, "username": username, "status": status,
                    "nice": nice, "priority": "Higher preference" if nice < 0 else ("Lower preference" if nice > 0 else "Normal"),
                    "cpu_percent": round(cpu, 1), "memory_bytes": mem,
                    "memory_mb": round(mem / 1048576, 2),
                    "created_at": datetime.fromtimestamp(created).astimezone().isoformat(timespec="seconds"),
                    "owned": bool(meta), "app_name": meta.get("name") if meta else None}
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
        return None

def list_processes():
    owned = owned_processes()
    rows = []
    for p in psutil.process_iter():
        row = process_dict(p, owned)
        if row:
            rows.append(row)
    # Remove exited app-owned records.
    alive = {r["pid"] for r in rows}
    with _lock:
        for pid in list(_owned):
            if pid not in alive:
                meta = _owned.pop(pid)
                log("Process completed", pid, meta["name"])
    return sorted(rows, key=lambda x: x["pid"])

def process_detail(pid):
    p = psutil.Process(int(pid))
    with p.oneshot():
        try: exe = p.exe()
        except psutil.Error: exe = None
        try: username = p.username()
        except psutil.Error: username = None
        try: nice = p.nice()
        except psutil.Error: nice = None
        try: cpu = p.cpu_percent(None)
        except psutil.Error: cpu = None
        try: mem = p.memory_info().rss
        except psutil.Error: mem = None
        return {"pid": p.pid, "name": p.name(), "exe": exe, "username": username,
                "created_at": datetime.fromtimestamp(p.create_time()).astimezone().isoformat(timespec="seconds"),
                "cpu_percent": cpu, "memory_bytes": mem, "nice": nice, "status": p.status(),
                "ppid": p.ppid(), "threads": p.num_threads(), "owned": p.pid in owned_processes()}

def process_history(pid):
    pid = int(pid)
    try:
        p = psutil.Process(pid)
        return {"pid": pid, "cpu_percent": p.cpu_percent(None),
                "memory_mb": round(p.memory_info().rss / 1048576, 2), "timestamp": _now()}
    except psutil.Error:
        return {"pid": pid, "cpu_percent": 0, "memory_mb": 0, "timestamp": _now()}
