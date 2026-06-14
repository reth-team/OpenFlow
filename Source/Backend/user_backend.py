import json
import os
import time
from datetime import datetime
from pathlib import Path

from flow_core import ProEvent, ProTrigger

_BASE = Path(__file__).resolve().parent.parent
_TASKS = []
_COUNTER = 0

@ProEvent("get_tasks")
def get_tasks(data):
    return {"tasks": _TASKS}


@ProEvent("add_task")
def add_task(data):
    time.sleep(1)  
    global _COUNTER
    _COUNTER += 1
    task = {
        "id": _COUNTER,
        "title": (data or {}).get("title", "Без названия"),
        "done": False,
        "created": datetime.now().strftime("%H:%M"),
    }
    _TASKS.append(task)
    return {"tasks": _TASKS}


@ProEvent("toggle_task")
def toggle_task(data):
    task_id = (data or {}).get("id")
    for t in _TASKS:
        if t["id"] == task_id:
            t["done"] = not t["done"]
            break
    return {"tasks": _TASKS}


@ProEvent("delete_task")
def delete_task(data):
    global _TASKS
    task_id = (data or {}).get("id")
    _TASKS = [t for t in _TASKS if t["id"] != task_id]
    return {"tasks": _TASKS}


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
    log_path = _BASE.parent / "logs.txt"
    entry = {
        "action": (data or "—"),
        "timestamp": datetime.now().isoformat(),
    }
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


@ProTrigger("heavy_task")
def heavy_task(data):
    """Демонстрация многопоточности: тяжёлая задача в отдельном потоке."""
    seconds = (data or {}).get("seconds", 3)
    print(f"[HeavyTask] Запуск на {seconds}с в потоке {os.getpid()}")
    time.sleep(seconds)
    print(f"[HeavyTask] Готово после {seconds}с")
