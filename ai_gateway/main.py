"""AI Gateway de DelMat (mock seguro por defecto).

Endurecido en auditoria 2026-05-26:
- Endpoint /analyze ahora opcionalmente protegido por AI_GATEWAY_TOKEN.
  Si la variable de entorno esta definida, las peticiones deben enviar
  `Authorization: Bearer <token>` o `X-AI-Gateway-Token: <token>`.
- /health permanece publico para diagnostico.
- Tipado claro: la respuesta es siempre `preinforme_ia_no_validado` y
  requiere revision humana.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field


class ImagingStudyPayload(BaseModel):
    id: int | None = None
    study_instance_uid: str | None = None
    modality: str | None = None
    description: str | None = None
    deidentified_metadata: dict[str, Any] = Field(default_factory=dict)


class AnalysisRequest(BaseModel):
    prompt: str
    model_name: str = "MedGemma"
    model_version: str = "demo-adapter"
    study: ImagingStudyPayload
    safety: dict[str, Any] = Field(default_factory=dict)


class AnalysisResponse(BaseModel):
    mode: str
    model_version: str
    result_type: str = "preinforme_ia_no_validado"
    text: str
    generated_at: datetime
    requires_human_review: bool = True


app = FastAPI(
    title="DelMat AI Gateway",
    version="0.2.0",
    description=(
        "Microservicio de inferencia IA preliminar. NUNCA emite diagnostico final; "
        "todos los resultados requieren revision humana."
    ),
)


def _require_gateway_token(
    authorization: str | None = Header(default=None),
    x_ai_gateway_token: str | None = Header(default=None, alias="X-AI-Gateway-Token"),
) -> None:
    """Verifica el token compartido si AI_GATEWAY_TOKEN esta configurado.

    En modo demo (sin token configurado) el endpoint queda accesible sin
    autenticacion. En produccion DEBE configurarse AI_GATEWAY_TOKEN.
    """
    expected = (os.getenv("AI_GATEWAY_TOKEN") or "").strip()
    if not expected:
        return  # modo demo / desarrollo: no se exige token

    presented = ""
    if authorization and authorization.lower().startswith("bearer "):
        presented = authorization.split(" ", 1)[1].strip()
    elif x_ai_gateway_token:
        presented = x_ai_gateway_token.strip()

    if presented != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de AI Gateway invalido o ausente.",
        )


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "mode": os.getenv("AI_GATEWAY_MODE", "mock_safe"),
        "auth": "required" if os.getenv("AI_GATEWAY_TOKEN") else "open",
        "version": app.version,
    }


@app.post("/analyze", response_model=AnalysisResponse, dependencies=[Depends(_require_gateway_token)])
def analyze(payload: AnalysisRequest):
    mode = os.getenv("AI_GATEWAY_MODE", "mock_safe")
    modality = payload.study.modality or payload.study.deidentified_metadata.get("Modality", "imagen")
    description = payload.study.description or payload.study.deidentified_metadata.get(
        "StudyDescription", "sin descripcion"
    )
    return AnalysisResponse(
        mode=mode,
        model_version=os.getenv("MEDGEMMA_MODEL_VERSION", payload.model_version or "demo-adapter"),
        text=(
            "Resultado preliminar generado por IA; requiere revision profesional. "
            f"Modo {mode}: estudio {modality}, {description}. "
            "No emitir diagnostico definitivo; validar calidad tecnica, correlacion clinica y estudios previos."
        ),
        generated_at=datetime.now(timezone.utc),
    )
