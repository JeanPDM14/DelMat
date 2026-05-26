import os
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI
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


app = FastAPI(title="DelMat AI Gateway", version="0.1.0")


@app.get("/health")
def health_check():
    return {"status": "ok", "mode": os.getenv("AI_GATEWAY_MODE", "mock_safe")}


@app.post("/analyze", response_model=AnalysisResponse)
def analyze(payload: AnalysisRequest):
    mode = os.getenv("AI_GATEWAY_MODE", "mock_safe")
    modality = payload.study.modality or payload.study.deidentified_metadata.get("Modality", "imagen")
    description = payload.study.description or payload.study.deidentified_metadata.get("StudyDescription", "sin descripcion")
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
