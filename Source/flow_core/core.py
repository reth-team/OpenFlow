import json
import os
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import webview


class ProEvent:

    _registry = {}

    def __init__(self, name):
        self.name = name
        self.handler = None
        ProEvent._registry[name] = self

    def __call__(self, func):
        self.handler = func
        return self


class ProTrigger:

    _registry = {}

    def __init__(self, name):
        self.name = name
        self.handler = None
        ProTrigger._registry[name] = self

    def __call__(self, func):
        self.handler = func
        return self


class _API:

    def __init__(self, app: "ProFlow"):
        self._app = app

    def send(self, payload: dict):
        self._app.dispatch(payload)


class ProFlow:
    
    def __init__(self, config_path: str = ""):
        self.window = None
        self._executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="proflow")
        self._config = self._load_config(config_path)
        self._discover_handlers()

    @staticmethod
    def _load_config(config_path: str) -> dict:
        if not config_path:
            script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
            config_path = os.path.join(script_dir, "..", "config.json")

        if not os.path.exists(config_path):
            return {"name": "ProFlow", "version": "0.1.0", "w": 1100, "h": 750}

        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _discover_handlers(self):
        self.events = {
            name: ev
            for name, ev in ProEvent._registry.items()
            if ev.handler is not None
        }
        self.triggers = {
            name: tr
            for name, tr in ProTrigger._registry.items()
            if tr.handler is not None
        }

        if self.events:
            print(f"[ProFlow] ProEvents {', '.join(self.events)}")
        if self.triggers:
            print(f"[ProFlow] ProTriggers {', '.join(self.triggers)}")

    def emit(self, event: str, data):
        if self.window is None:
            return
        payload = json.dumps({"event": event, "data": data}, default=str, ensure_ascii=False)
        self.window.evaluate_js(f"window.proflow_on({payload})")

    def dispatch(self, payload: dict):
        event_name = payload.get("event")
        trigger_name = payload.get("trigger")
        data = payload.get("data")

        if event_name:
            self._executor.submit(self._run_event, event_name, data)
        elif trigger_name:
            self._executor.submit(self._run_trigger, trigger_name, data)

    def _run_event(self, name: str, data):
        ev = self.events.get(name)
        if ev is None or ev.handler is None:
            print(f"[ProFlow] Событие '{name}' не найдено")
            return

        try:
            result = ev.handler(data)
            self.emit(f"{name}_result", result)
        except Exception as exc:
            tb = traceback.format_exc()
            print(f"[ProFlow] Ошибка в событии '{name}':\n{tb}")
            self.emit(f"{name}_error", {"error": str(exc)})

    def _run_trigger(self, name: str, data):
        tr = self.triggers.get(name)
        if tr is None or tr.handler is None:
            print(f"[ProFlow] Триггер '{name}' не найден")
            return

        try:
            tr.handler(data)
        except Exception as exc:
            tb = traceback.format_exc()
            print(f"[ProFlow] Ошибка в триггере '{name}':\n{tb}")

    def start(self, html: str):
        api = _API(self)

        self.window = webview.create_window(
            title=self._config.get("name", "ProFlow"),
            html=html,
            js_api=api,
            width=self._config.get("w", 1100),
            height=self._config.get("h", 750),
            resizable=True,
            min_size=(600, 400),
        )

        webview.start()
