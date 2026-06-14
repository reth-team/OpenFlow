from .core import ProFlow, ProEvent, ProTrigger
import asyncio
import threading

loop = asyncio.new_event_loop()

threading.Thread(
    target=loop.run_forever,
    daemon=True
).start()

__all__ = ["ProFlow", "ProEvent", "ProTrigger"]
