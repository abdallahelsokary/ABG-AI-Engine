"""FastAPI app. Swagger UI at /docs, ReDoc at /redoc.

Privacy: request bodies are never logged. Validation errors returned to the client omit the
submitted values. Do not add logging of request payloads.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from abg_ai import __version__
from abg_ai.hybrid_engine import HybridEngine
from abg_ai.schemas import DISCLAIMER, ABGInput, ErrorResponse, HybridResult, MLPrediction

log = logging.getLogger("abg_ai.api")

DESCRIPTION = (
    "Hybrid (rule-based + optional ML) arterial blood gas interpretation. **Research/educational prototype - "
    "not a validated medical device.** Outputs require qualified clinical interpretation. ML scores are not "
    "calibrated probabilities and not diagnoses."
)


def create_app(engine: Optional[HybridEngine] = None) -> FastAPI:
    app = FastAPI(title="ABG AI Engine", version=__version__, description=DESCRIPTION)
    app.state.engine = engine if engine is not None else HybridEngine.from_model_dir()

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "problem": e["msg"], "type": e["type"]}
                   for e in exc.errors()]  # submitted values deliberately omitted
        return JSONResponse(status_code=422, content=ErrorResponse(
            error="validation_error", message="Input failed validation.", details=details).model_dump())

    @app.exception_handler(Exception)
    async def unhandled(_: Request, exc: Exception):
        log.error("Unhandled error: %s", type(exc).__name__)  # type only; never payload
        return JSONResponse(status_code=500, content=ErrorResponse(
            error="internal_error", message="An internal error occurred.").model_dump())

    @app.get("/health", tags=["system"])
    def health() -> dict[str, Any]:
        e: HybridEngine = app.state.engine
        return {"status": "ok", "version": __version__, "rule_engine": True, "ml_available": e.ml_available,
                "ml_status": e.ml_status, "disclaimer": DISCLAIMER}

    @app.get("/model-info", tags=["system"])
    def model_info() -> dict[str, Any]:
        e: HybridEngine = app.state.engine
        if not e.ml_available:
            return {"ml_available": False, "reason": e.ml_status,
                    "note": "ML training requires a legitimate, clinician-adjudicated dataset."}
        return {"ml_available": True, **e.predictor.info(), "disclaimer": DISCLAIMER}

    @app.post("/analyze", response_model=HybridResult, tags=["analysis"],
              responses={422: {"model": ErrorResponse}})
    def analyze_endpoint(body: ABGInput) -> HybridResult:
        """Full hybrid analysis: rule-based result (always) plus ML prediction when a model is available."""
        return app.state.engine.analyze(body)

    @app.post("/predict", response_model=MLPrediction, tags=["analysis"],
              responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
    def predict_endpoint(body: ABGInput):
        """ML-only prediction. Returns 503 if no trained model is available (use /analyze for rule-based output)."""
        e: HybridEngine = app.state.engine
        if not e.ml_available:
            return JSONResponse(status_code=503, content=ErrorResponse(
                error="ml_unavailable", message=e.ml_status + " Use /analyze for rule-based interpretation.").model_dump())
        return e.predictor.predict(body.model_dump())

    return app


app = create_app()
