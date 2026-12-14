from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class SessionCreateRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None


class ActionRequest(BaseModel):
    action: str = Field(..., min_length=1, max_length=500)


class PendingRoll(BaseModel):
    action: str
    dificultad: int
    razonamiento: str = ""


class LastRoll(BaseModel):
    tirada: int
    dificultad: int
    resultado: str


class RejectedAction(BaseModel):
    motivo: str


class SessionStateResponse(BaseModel):
    session_id: str
    provider: str
    status: Literal["playing", "awaiting_roll", "ended"]
    turn_count: int
    pending_roll: Optional[PendingRoll] = None
    last_roll: Optional[LastRoll] = None
    accion_rechazada: Optional[RejectedAction] = None
    aviso: Optional[str] = None
    epilogo: Optional[str] = None
    estado: dict[str, Any]
    mensaje: dict[str, Any]
    traza: dict[str, Any]


class ProviderInfo(BaseModel):
    id: str
    label: str
    default_model: str
    requires_api_key: bool
    server_configured: bool


class MetaResponse(BaseModel):
    default_provider: str
    providers: list[ProviderInfo]
    salas: dict[str, Any]
    personajes: dict[str, Any]
    items: dict[str, Any]


class HealthResponse(BaseModel):
    status: str
    service: str
    active_sessions: int
