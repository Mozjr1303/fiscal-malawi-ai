"""
In-process publish/subscribe broker for real-time transaction & alert events (Server-Sent Events).

Request handlers in FastAPI run sync endpoints in a thread pool, while SSE subscribers live on the
event loop. `publish()` is therefore thread-safe and hands events to each subscriber's loop via
`call_soon_threadsafe`.

Note: this broker is per-process. For multi-worker deployments, swap for Redis pub/sub.
"""
import asyncio
import threading
from typing import Any, Dict, List, Tuple


class EventBroker:
    def __init__(self, queue_size: int = 200):
        self._subs: Dict[str, List[Tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = {}
        self._lock = threading.Lock()
        self._queue_size = queue_size

    def subscribe(self, user_id: str) -> asyncio.Queue:
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=self._queue_size)
        with self._lock:
            self._subs.setdefault(user_id, []).append((loop, q))
        return q

    def unsubscribe(self, user_id: str, q: asyncio.Queue) -> None:
        with self._lock:
            subs = self._subs.get(user_id, [])
            self._subs[user_id] = [(l, sq) for (l, sq) in subs if sq is not q]
            if not self._subs[user_id]:
                del self._subs[user_id]

    def subscriber_count(self, user_id: str) -> int:
        with self._lock:
            return len(self._subs.get(user_id, []))

    @staticmethod
    def _offer(q: asyncio.Queue, event: Dict[str, Any]) -> None:
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            # Slow consumer: drop the oldest event so the newest always gets through
            try:
                q.get_nowait()
                q.put_nowait(event)
            except Exception:
                pass

    def publish(self, user_id: str, event: Dict[str, Any]) -> int:
        if not user_id:
            return 0
        with self._lock:
            targets = list(self._subs.get(user_id, []))
        delivered = 0
        for loop, q in targets:
            try:
                loop.call_soon_threadsafe(self._offer, q, event)
                delivered += 1
            except RuntimeError:
                # Loop closed; subscriber is gone
                pass
        return delivered


event_broker = EventBroker()
