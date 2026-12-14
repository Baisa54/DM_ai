from dataclasses import dataclass, field
import threading
import time
from typing import Optional
import uuid

from api.schemas import LastRoll, PendingRoll
from modelo.clases.Campania import Campania


@dataclass
class SessionRecord:
    session_id: str
    campania: Campania
    provider: str
    created_at: float
    updated_at: float
    status: str = "playing"
    turn_count: int = 0
    pending_roll: Optional[PendingRoll] = None
    last_roll: Optional[LastRoll] = None
    epilogo: Optional[str] = None
    lock: threading.Lock = field(default_factory=threading.Lock)


class SessionStore:
    """
    Almacén en memoria con TTL y tope de sesiones para mantener el uso de RAM
    acotado dentro de Render Free (512 MB).
    """

    def __init__(self, ttl_seconds: int = 1800, max_sessions: int = 100):
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._sessions: dict[str, SessionRecord] = {}
        self._lock = threading.Lock()

    def _purge_expired_locked(self, now: float) -> None:
        expiradas = [
            sid
            for sid, rec in self._sessions.items()
            if (now - rec.updated_at) > self.ttl_seconds
        ]
        for sid in expiradas:
            self._sessions.pop(sid, None)

    def create(self, provider: str = "demo") -> SessionRecord:
        now = time.time()
        with self._lock:
            self._purge_expired_locked(now)
            while len(self._sessions) >= self.max_sessions:
                oldest_sid = min(
                    self._sessions.keys(),
                    key=lambda sid: self._sessions[sid].updated_at,
                )
                self._sessions.pop(oldest_sid, None)

            sid = uuid.uuid4().hex
            record = SessionRecord(
                session_id=sid,
                campania=Campania(),
                provider=provider,
                created_at=now,
                updated_at=now,
            )
            self._sessions[sid] = record
            return record

    def get(self, session_id: str) -> Optional[SessionRecord]:
        now = time.time()
        with self._lock:
            self._purge_expired_locked(now)
            record = self._sessions.get(session_id)
            if record is not None:
                record.updated_at = now
            return record

    def reset(self, session_id: str, provider: Optional[str] = None) -> Optional[SessionRecord]:
        now = time.time()
        with self._lock:
            self._purge_expired_locked(now)
            record = self._sessions.get(session_id)
            if record is None:
                return None

        with record.lock:
            record.campania.reiniciar()
            if provider:
                record.provider = provider
            record.status = "playing"
            record.turn_count = 0
            record.pending_roll = None
            record.last_roll = None
            record.epilogo = None
            record.updated_at = now
            return record

    def count(self) -> int:
        now = time.time()
        with self._lock:
            self._purge_expired_locked(now)
            return len(self._sessions)
