import asyncio
import json
import os
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from xml.sax import handler
from rich import inspect
import webview
import inspect

ASYNC_EVENTS = {}
ASYNC_TRIGGERS = {}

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

    async def _call(self, handler, data):
        if inspect.iscoroutinefunction(handler):
            return await handler(data)
        return handler(data)

    @staticmethod
    def _load_config(config_path: str) -> dict:
        if not config_path:
            script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
            config_path = os.path.join(script_dir, "..", "config.json")

        if not os.path.exists(config_path):
            return {"name": "ProFlow", "version": "0.1.0", "w": 1100, "h": 750}

        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
        
    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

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
            asyncio.run_coroutine_threadsafe(
                self._run_event(event_name, data),
                self.loop
        )

        elif trigger_name:
            asyncio.run_coroutine_threadsafe(
                self._run_trigger(trigger_name, data),
                self.loop
        )

        if event_name:
            self._executor.submit(self._run_event, event_name, data)
        elif trigger_name:
            self._executor.submit(self._run_trigger, trigger_name, data)

    async def _run_event(self, name, data):
        ev = self.events.get(name)

        if not ev or not ev.handler:
            print(f"[ProFlow] event not found: {name}")
            return
        try:
            result = await self._call(ev.handler, data)
            self.emit(f"{name}_result", result)
        except Exception as e:
            self.emit(f"{os.name}_error", {"error": str(e)})
            
    async def _run_trigger(self, name, data):
        tr = self.triggers.get(name)

        if not tr or not tr.handler:
            print(f"[ProFlow] trigger not found: {name}")
            return

        try:
            await self._call(tr.handler, data)
        except Exception as e:
            print("[ProFlow] trigger error:", e)

    def start(self, html: str):
        api = _API(self)

        self.window = webview.create_window(
            title=self._config.get("name"),
            html=html,
            js_api=api,
            width=self._config.get("w"),
            height=self._config.get("h"),
            resizable=True,
            min_size=(600, 400),
        )

        webview.start()
