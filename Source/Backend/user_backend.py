import json
import os
import signal
from datetime import datetime

import psutil

from flow_core import ProEvent, ProTrigger


def _fmt_bytes(b):
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} ПБ"


@ProEvent("get_processes")
def get_processes(data):
    filter_name = (data or {}).get("filter", "").lower()
    sort_by = (data or {}).get("sort", "cpu")
    processes = []

    for proc in psutil.process_iter(["pid", "name", "cpu_percent",
                                      "memory_percent", "memory_info",
                                      "status", "username", "create_time",
                                      "num_threads"]):
        try:
            info = proc.info
            if filter_name and filter_name not in info["name"].lower():
                continue
            cpu = info["cpu_percent"] or 0
            mem = info["memory_percent"] or 0
            processes.append({
                "pid": info["pid"],
                "name": info["name"],
                "cpu": round(cpu, 1),
                "mem": round(mem, 1),
                "mem_rss": _fmt_bytes(info["memory_info"].rss if info["memory_info"] else 0),
                "status": info["status"],
                "user": info["username"] or "—",
                "threads": info["num_threads"] or 0,
                "started": datetime.fromtimestamp(
                    info["create_time"]
                ).strftime("%H:%M:%S") if info["create_time"] else "—",
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if sort_by == "cpu":
        processes.sort(key=lambda p: p["cpu"], reverse=True)
    elif sort_by == "mem":
        processes.sort(key=lambda p: p["mem"], reverse=True)
    elif sort_by == "pid":
        processes.sort(key=lambda p: p["pid"])
    elif sort_by == "name":
        processes.sort(key=lambda p: p["name"].lower())

    return {
        "processes": processes,
        "total": len(processes),
        "system_total": len(psutil.pids()),
    }


@ProEvent("kill_process")
def kill_process(data):
    pid = (data or {}).get("pid")
    if not pid:
        return {"success": False, "error": "PID не указан"}

    try:
        proc = psutil.Process(pid)
        name = proc.name()
        proc.kill()
        return {"success": True, "pid": pid, "name": name}
    except psutil.NoSuchProcess:
        return {"success": False, "error": "Процесс не найден"}
    except psutil.AccessDenied:
        return {"success": False, "error": "Нет прав"}


@ProEvent("get_process_detail")
def get_process_detail(data):
    pid = (data or {}).get("pid")
    if not pid:
        return {"error": "PID не указан"}

    try:
        proc = psutil.Process(pid)
        with proc.oneshot():
            conns = []
            for c in proc.connections()[:20]:
                laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else "—"
                raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else "—"
                conns.append({"fd": c.fd, "family": str(c.family),
                              "type": str(c.type), "laddr": laddr,
                              "raddr": raddr, "status": c.status})

            open_files = []
            for f in proc.open_files()[:15]:
                open_files.append({"path": f.path, "mode": f.mode})

            return {
                "pid": pid,
                "name": proc.name(),
                "exe": proc.exe(),
                "cwd": proc.cwd(),
                "status": proc.status(),
                "user": proc.username(),
                "cpu": proc.cpu_percent(interval=0.1),
                "mem": proc.memory_percent(),
                "mem_rss": _fmt_bytes(proc.memory_info().rss),
                "mem_vms": _fmt_bytes(proc.memory_info().vms),
                "threads": proc.num_threads(),
                "children": len(proc.children()),
                "connections": conns,
                "open_files": open_files,
                "created": datetime.fromtimestamp(
                    proc.create_time()
                ).strftime("%Y-%m-%d %H:%M:%S"),
                "cmdline": " ".join(proc.cmdline()) if proc.cmdline() else "—",
            }
    except psutil.NoSuchProcess:
        return {"error": "Процесс не найден"}
    except psutil.AccessDenied:
        return {"error": "Нет доступа"}


@ProEvent("ping")
def ping(data):
    return {
        "status": "ok",
        "time": datetime.now().strftime("%H:%M:%S"),
        "events": list(ProEvent._registry.keys()),
        "triggers": list(ProTrigger._registry.keys()),
    }


@ProTrigger("log_action")
def log_action(data):
    log_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs.txt"
    )
    entry = {
        "action": (data or "—"),
        "timestamp": datetime.now().isoformat(),
    }
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
