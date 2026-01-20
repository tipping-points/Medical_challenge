"""
Pydantic schemas for Binary Readmission Prediction API.

Simplified schemas for single 30-day readmission prediction.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict, field_validator
from datetime import datetime


class PatientInput(BaseModel):
    """
    Patient data input for readmission risk prediction.

    This model accepts all features required by the binary prediction model.
    Features will be processed through the same pipeline as training.
    """

    # Basic demographics
    age: int = Field(..., ge=0, le=120, description="Patient age in years")
    gender: str = Field(..., description="Patient gender (Male/Female)")
    race: Optional[str] = Field(default="Unknown", description="Patient race/ethnicity (optional for ethical AI)")

    # Admission details
    time_in_hospital: int = Field(..., ge=0, le=365, description="Length of hospital stay in days")
    admission_type_id: int = Field(..., ge=1, le=8, description="Type of admission (1-8)")
    discharge_disposition_id: int = Field(..., ge=1, le=30, description="Discharge disposition (1-30)")
    admission_source_id: int = Field(..., ge=1, le=26, description="Source of admission (1-26)")

    # Clinical metrics
    num_lab_procedures: int = Field(..., ge=0, description="Number of lab procedures performed")
    num_procedures: int = Field(..., ge=0, le=50, description="Number of medical procedures")
    num_medications: int = Field(..., ge=0, le=100, description="Number of medications prescribed")
    number_diagnoses: int = Field(..., ge=0, le=20, description="Number of diagnoses")

    # Utilization history
    number_outpatient: int = Field(default=0, ge=0, description="Outpatient visits in past year")
    number_emergency: int = Field(default=0, ge=0, description="Emergency visits in past year")
    number_inpatient: int = Field(default=0, ge=0, description="Inpatient admissions in past year")

    # Medication information
    insulin: str = Field(default="No", description="Insulin prescribed (No/Steady/Up/Down)")
    diabetesMed: str = Field(default="No", description="Diabetes medication prescribed (Yes/No)")
    change: str = Field(default="No", description="Change in medications (Yes/No)")

    # Lab results
    A1Cresult: str = Field(default="None", description="A1C test result (None/>7/>8/Norm)")
    max_glu_serum: str = Field(default="None", description="Max glucose serum (None/>200/>300/Norm)")

    @field_validator('gender')
    @classmethod
    def validate_gender(cls, v):
        valid_genders = ['Male', 'Female']
        if v not in valid_genders:
            raise ValueError(f"Gender must be one of {valid_genders}")
        return v

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "age": 65,
                "gender": "Male",
                "race": "Caucasian",
                "time_in_hospital": 7,
                "admission_type_id": 1,
                "discharge_disposition_id": 1,
                "admission_source_id": 7,
                "num_lab_procedures": 45,
                "num_procedures": 3,
                "num_medications": 15,
                "number_diagnoses": 9,
                "number_outpatient": 2,
                "number_emergency": 1,
                "number_inpatient": 1,
                "insulin": "Steady",
                "diabetesMed": "Yes",
                "change": "Yes",
                "A1Cresult": ">8",
                "max_glu_serum": "None"
            }
        }
    )


class RiskFactor(BaseModel):
    """Individual risk factor with contribution to prediction."""

    feature_name: str = Field(..., description="Human-readable feature name")
    feature_value: Any = Field(..., description="Value of the feature for this patient")
    importance: float = Field(..., description="Importance/contribution to prediction")
    direction: str = Field(..., description="Increases or Decreases risk")


class ClinicalRecommendation(BaseModel):
    """Clinical recommendation based on risk level."""

    intervention_type: str = Field(..., description="Type of intervention")
    description: str = Field(..., description="Description of the intervention")
    priority: str = Field(..., description="Priority level (High/Medium/Low)")
    estimated_cost: float = Field(..., description="Estimated cost of intervention (USD)")


class BusinessMetrics(BaseModel):
    """Business impact and ROI metrics."""

    readmission_cost: float = Field(..., description="Average cost of readmission (USD)")
    intervention_cost: float = Field(..., description="Total cost of recommended interventions (USD)")
    expected_cost_without_intervention: float = Field(..., description="Expected cost if no action taken (USD)")
    expected_cost_with_intervention: float = Field(..., description="Expected cost with interventions (USD)")
    net_benefit: float = Field(..., description="Net financial benefit (USD)")
    roi_percentage: float = Field(..., description="Return on investment (%)")
    is_cost_effective: bool = Field(..., description="Whether interventions are cost-effective")
    priority_score: float = Field(..., ge=0, le=100, description="Priority for resource allocation (0-100)")


class PredictionResponse(BaseModel):
    """
    Complete prediction response for binary readmission risk.

    Includes risk score, risk level, top risk factors, clinical recommendations,
    and business impact metrics.
    """

    # Core prediction
    readmission_risk_score: float = Field(..., ge=0, le=1, description="Risk score: 0 (low) to 1 (high)")
    risk_level: str = Field(..., description="Risk category: Bajo, Moderado, Alto, Muy Alto")
    prediction: int = Field(..., ge=0, le=1, description="Binary prediction: 0 (no readmission), 1 (readmission)")

    # Risk interpretation
    risk_percentage: float = Field(..., ge=0, le=100, description="Risk as percentage")
    confidence: str = Field(..., description="Model confidence level")

    # Explanations
    top_risk_factors: List[RiskFactor] = Field(..., description="Top 10 factors contributing to risk")
    protective_factors: List[RiskFactor] = Field(..., description="Top 5 factors reducing risk")

    # Clinical guidance
    clinical_summary: str = Field(..., description="Human-readable summary for clinicians")
    recommended_interventions: List[ClinicalRecommendation] = Field(..., description="Recommended interventions")

    # Business metrics
    business_metrics: BusinessMetrics = Field(..., description="Business impact and ROI analysis")

    # Model metadata
    model_name: str = Field(..., description="Model used for prediction")
    model_version: str = Field(..., description="Model version")
    prediction_timestamp: str = Field(..., description="When prediction was made")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "readmission_risk_score": 0.68,
                "risk_level": "Alto",
                "prediction": 1,
                "risk_percentage": 68.0,
                "confidence": "High",
                "top_risk_factors": [
                    {
                        "feature_name": "Number of Inpatient Visits",
                        "feature_value": 3,
                        "importance": 0.25,
                        "direction": "Increases"
                    },
                    {
                        "feature_name": "Time in Hospital",
                        "feature_value": 7,
                        "importance": 0.18,
                        "direction": "Increases"
                    }
                ],
                "protective_factors": [
                    {
                        "feature_name": "Outpatient Followup",
                        "feature_value": 2,
                        "importance": 0.10,
                        "direction": "Decreases"
                    }
                ],
                "clinical_summary": "Patient has a 68% probability of readmission within 30 days. Key risk factors include high number of prior inpatient admissions and extended hospital stay. Immediate post-discharge follow-up recommended.",
                "recommended_interventions": [
                    {
                        "intervention_type": "Care Coordination",
                        "description": "Assign dedicated care coordinator for 30-day follow-up",
                        "priority": "High",
                        "estimated_cost": 500.0
                    },
                    {
                        "intervention_type": "Home Health Visit",
                        "description": "Schedule home health visit within 48 hours of discharge",
                        "priority": "High",
                        "estimated_cost": 350.0
                    }
                ],
                "business_metrics": {
                    "readmission_cost": 15000.0,
                    "intervention_cost": 1600.0,
                    "expected_cost_without_intervention": 10200.0,
                    "expected_cost_with_intervention": 6800.0,
                    "net_benefit": 3400.0,
                    "roi_percentage": 212.5,
                    "is_cost_effective": True,
                    "priority_score": 85.2
                },
                "model_name": "CatBoost",
                "model_version": "optimized_20260120",
                "prediction_timestamp": "2026-01-20T15:30:00Z"
            }
        }
    )


class BatchPredictionRequest(BaseModel):
    """Batch prediction request for multiple patients."""

    patients: List[PatientInput] = Field(..., min_length=1, max_length=100, description="List of patients")


class BatchPredictionResponse(BaseModel):
    """Batch prediction response."""

    predictions: List[PredictionResponse] = Field(..., description="Predictions for each patient")
    total_patients: int = Field(..., description="Total number of patients processed")
    risk_distribution: Dict[str, int] = Field(..., description="Count of patients by risk level")
    total_intervention_cost: float = Field(..., description="Total cost of all interventions")
    total_expected_savings: float = Field(..., description="Total expected savings from interventions")


class HealthResponse(BaseModel):
    """API health check response."""

    status: str = Field(..., description="Service status (healthy/unhealthy)")
    model_loaded: bool = Field(..., description="Whether model is loaded and ready")
    model_name: str = Field(..., description="Name of loaded model")
    model_version: str = Field(..., description="Version of loaded model")
    api_version: str = Field(..., description="API version")
    timestamp: str = Field(..., description="Current server timestamp")


class ErrorResponse(BaseModel):
    """Error response."""

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")
    timestamp: str = Field(..., description="Error timestamp")


class ModelMetrics(BaseModel):
    """Model performance metrics."""

    roc_auc: float = Field(..., description="ROC-AUC score")
    pr_auc: float = Field(..., description="Precision-Recall AUC")
    precision: float = Field(..., description="Precision")
    recall: float = Field(..., description="Recall")
    f1_score: float = Field(..., description="F1 score")
    calibration_score: Optional[float] = Field(None, description="Calibration score (Brier)")


class ModelInfoResponse(BaseModel):
    """Model information response."""

    model_name: str = Field(..., description="Model name")
    model_version: str = Field(..., description="Model version/timestamp")
    model_type: str = Field(..., description="Model algorithm (e.g., CatBoost)")
    trained_at: str = Field(..., description="Training timestamp")
    dataset_size: int = Field(..., description="Training dataset size")
    num_features: int = Field(..., description="Number of features")
    metrics: ModelMetrics = Field(..., description="Model performance metrics")
    is_optimized: bool = Field(..., description="Whether hyperparameters were optimized")
