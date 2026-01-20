"""
FastAPI Application for Hospital Readmission Prediction.

Main API with endpoints for prediction, health checks, and model information.
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pathlib import Path
from datetime import datetime
import logging
from typing import List

from schemas import (
    PatientInput,
    PredictionResponse,
    BatchPredictionRequest,
    BatchPredictionResponse,
    HealthResponse,
    ErrorResponse,
    ModelInfoResponse,
    ModelMetrics
)
from model_service import ModelService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp": "%(asctime)s", "name": "%(name)s", "level": "%(levelname)s", "message": "%(message)s"}'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Hospital Readmission Prediction API",
    description="Binary readmission prediction with clinical recommendations and business analytics",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Model service (will be initialized on startup)
model_service: ModelService = None


@app.on_event("startup")
async def startup_event():
    """Load model on application startup."""
    global model_service

    try:
        logger.info("="*80)
        logger.info("STARTING READMISSION PREDICTION API")
        logger.info("="*80)

        # Use production model and scaler
        model_path = Path("models/production/readmission_model.pkl")
        scaler_path = Path("data/production/scaler.pkl")

        if not model_path.exists():
            raise FileNotFoundError(f"Production model not found at {model_path}")
        if not scaler_path.exists():
            raise FileNotFoundError(f"Production scaler not found at {scaler_path}")

        logger.info(f"Using production model: {model_path}")
        logger.info(f"Using production scaler: {scaler_path}")

        # Initialize model service
        model_service = ModelService(
            model_path=str(model_path),
            scaler_path=str(scaler_path)
        )

        logger.info("✅ Model service initialized successfully")
        logger.info("="*80 + "\n")

    except Exception as e:
        logger.error(f"❌ Failed to initialize model service: {str(e)}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down Readmission Prediction API")


@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API information."""
    return {
        "service": "Hospital Readmission Prediction API",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "/health",
            "predict": "/predict",
            "batch_predict": "/predict/batch",
            "model_info": "/model/info",
            "docs": "/docs"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    try:
        if model_service is None:
            return HealthResponse(
                status="unhealthy",
                model_loaded=False,
                model_name="None",
                model_version="None",
                api_version="1.0.0",
                timestamp=datetime.utcnow().isoformat() + "Z"
            )

        model_info = model_service.get_model_info()

        return HealthResponse(
            status="healthy",
            model_loaded=model_info["is_loaded"],
            model_name=model_info["model_name"],
            model_version=model_info["model_version"],
            api_version="1.0.0",
            timestamp=datetime.utcnow().isoformat() + "Z"
        )

    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Health check failed"
        )


@app.post("/predict", response_model=PredictionResponse)
async def predict_readmission(patient: PatientInput):
    """
    Predict readmission risk for a single patient.

    Returns comprehensive prediction with:
    - Risk score (0-1)
    - Risk level (Bajo, Moderado, Alto, Muy Alto)
    - Top risk factors (interpretability)
    - Clinical recommendations
    - Business metrics and ROI
    """
    try:
        if model_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model service not initialized"
            )

        logger.info(f"Processing prediction for patient (age: {patient.age})")

        # Make prediction
        prediction = model_service.predict(patient)

        logger.info(
            f"Prediction complete: risk_score={prediction.readmission_risk_score:.3f}, "
            f"risk_level={prediction.risk_level}"
        )

        return prediction

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}"
        )


@app.post("/predict/batch", response_model=BatchPredictionResponse)
async def predict_batch(request: BatchPredictionRequest):
    """
    Predict readmission risk for multiple patients.

    Processes up to 100 patients in a single request.
    Returns predictions, risk distribution, and aggregated metrics.
    """
    try:
        if model_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model service not initialized"
            )

        logger.info(f"Processing batch prediction for {len(request.patients)} patients")

        # Make predictions for all patients
        predictions = []
        for patient in request.patients:
            try:
                prediction = model_service.predict(patient)
                predictions.append(prediction)
            except Exception as e:
                logger.warning(f"Failed to predict for patient: {str(e)}")
                # Continue with other patients
                continue

        # Calculate risk distribution
        risk_distribution = {}
        for pred in predictions:
            risk_level = pred.risk_level
            risk_distribution[risk_level] = risk_distribution.get(risk_level, 0) + 1

        # Calculate totals
        total_intervention_cost = sum(
            p.business_metrics.intervention_cost for p in predictions
        )
        total_expected_savings = sum(
            p.business_metrics.net_benefit for p in predictions
        )

        response = BatchPredictionResponse(
            predictions=predictions,
            total_patients=len(predictions),
            risk_distribution=risk_distribution,
            total_intervention_cost=total_intervention_cost,
            total_expected_savings=total_expected_savings
        )

        logger.info(f"Batch prediction complete: {len(predictions)} patients processed")

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Batch prediction failed: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch prediction failed: {str(e)}"
        )


@app.get("/model/info", response_model=ModelInfoResponse)
async def get_model_info():
    """
    Get information about the loaded model.

    Returns model metadata, version, performance metrics, etc.
    """
    try:
        if model_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model service not initialized"
            )

        model_info = model_service.get_model_info()

        # Get metrics from training (hardcoded for now, should load from metadata)
        metrics = ModelMetrics(
            roc_auc=0.7094,
            pr_auc=0.6681,
            precision=0.6117,
            recall=0.6514,
            f1_score=0.6309,
            calibration_score=None
        )

        response = ModelInfoResponse(
            model_name=model_info["model_name"],
            model_version=model_info["model_version"],
            model_type="CatBoost (Gradient Boosting)",
            trained_at="2026-01-20T15:15:00Z",
            dataset_size=101766,
            num_features=123,
            metrics=metrics,
            is_optimized="optimized" in model_info["model_version"]
        )

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get model info: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve model information"
        )


@app.post("/predict/sample", tags=["Prediction"])
async def predict_sample():
    """
    Make a prediction using a pre-processed sample with engineered features.

    This demonstrates the model working with properly scaled and engineered features.
    """
    try:
        if model_service is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model service not initialized"
            )

        import pandas as pd
        import numpy as np

        # Load expected features from model
        feature_importance_path = Path("models/production/feature_importance.csv")
        if not feature_importance_path.exists():
            raise FileNotFoundError("Feature importance file not found")

        expected_features = pd.read_csv(feature_importance_path)['feature'].tolist()

        # Load pre-processed sample row (already scaled and engineered)
        sample_path = Path("sample_row.txt")
        if not sample_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Sample data not found"
            )

        # Read the sample row values
        with open(sample_path, 'r') as f:
            sample_values = f.read().strip().split(',')

        # Create DataFrame with expected features
        # The sample_row.txt contains pre-scaled values in the correct format
        df_sample = pd.DataFrame([sample_values[:len(expected_features)]], columns=expected_features)

        # Convert to numeric
        df_sample = df_sample.apply(pd.to_numeric, errors='coerce')

        # Make prediction (data is already scaled)
        risk_score = float(model_service.model.predict_proba(df_sample)[0, 1])
        prediction = int(risk_score >= 0.5)

        # Determine risk level
        if risk_score < 0.3:
            risk_level = "Bajo"
        elif risk_score < 0.5:
            risk_level = "Moderado"
        elif risk_score < 0.7:
            risk_level = "Alto"
        else:
            risk_level = "Muy Alto"

        return {
            "readmission_risk_score": risk_score,
            "risk_level": risk_level,
            "prediction": prediction,
            "risk_percentage": round(risk_score * 100, 1),
            "confidence": "High" if abs(risk_score - 0.5) > 0.2 else "Medium",
            "message": "✓ Prediction using pre-processed sample with engineered features",
            "note": "This demonstrates the model working correctly",
            "model_features": len(expected_features)
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Sample prediction failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sample prediction failed: {str(e)}"
        )


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler."""
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)

    error_response = ErrorResponse(
        error="InternalServerError",
        message="An unexpected error occurred",
        details={"exception": str(exc)},
        timestamp=datetime.utcnow().isoformat() + "Z"
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.model_dump()
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_config=None  # Use our custom logging config
    )
