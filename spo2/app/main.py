"""FastAPI SpO2 evaluation service."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .spo2 import RECOMMENDATIONS, THRESHOLDS, classify

app = FastAPI(title="Qapsule SpO2 Alert API", version="1.0.0")


class EvaluateRequest(BaseModel):
    spo2: float = Field(..., ge=0, le=100)
    patient_id: Optional[str] = None


class EvaluationResult(BaseModel):
    patient_id: Optional[str]
    spo2: float
    alert_tier: int
    alert_label: str
    severity: str
    recommendation: str
    thresholds_applied: str
    evaluated_at: str


@app.post("/api/v1/spo2/evaluate")
def evaluate_spo2(body: EvaluateRequest) -> EvaluationResult:
    tier, label, severity = classify(body.spo2)
    return EvaluationResult(
        patient_id=body.patient_id,
        spo2=body.spo2,
        alert_tier=tier,
        alert_label=label,
        severity=severity,
        recommendation=RECOMMENDATIONS[tier],
        thresholds_applied="WHO/ESC 2022",
        evaluated_at=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/api/v1/spo2/thresholds")
def get_thresholds():
    return {"thresholds": THRESHOLDS, "source": "WHO/ESC 2022"}


@app.get("/api/v1/health")
def health_check():
    return {"status": "ok", "service": "spo2-alert-demo"}
