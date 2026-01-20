"""
Model Service for Readmission Prediction.

Handles model loading, feature engineering, prediction, and interpretability.
"""

import pickle
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Dict, List, Tuple, Any
from datetime import datetime
import logging

from schemas import (
    PatientInput,
    PredictionResponse,
    RiskFactor,
    ClinicalRecommendation,
    BusinessMetrics
)
from feature_engineering_standalone import FeatureEngineer
from simple_predictor import create_simple_features
from production_features import create_production_features
from model_service_simple import preprocess_with_template

logger = logging.getLogger(__name__)


class ModelService:
    """Service for loading model and making predictions."""

    def __init__(self, model_path: str, scaler_path: str):
        """
        Initialize model service.

        Args:
            model_path: Path to trained model pickle file
            scaler_path: Path to fitted scaler pickle file
        """
        self.model_path = Path(model_path)
        self.scaler_path = Path(scaler_path)

        self.model = None
        self.scaler = None
        self.feature_names = None
        self.expected_features = None  # Features expected by model
        self.model_name = "CatBoost"
        self.model_version = "unknown"

        # Business constants
        self.READMISSION_COST = 15000.0  # Average cost of readmission
        self.INTERVENTION_COSTS = {
            "care_coordination": 500.0,
            "home_health_visit": 350.0,
            "medication_reconciliation": 250.0,
            "telehealth_monitoring": 400.0,
            "social_work_consult": 300.0
        }

        # Initialize feature engineer
        self.feature_engineer = FeatureEngineer()

        # Load model and scaler
        self.load_model()

    def load_model(self):
        """Load trained model and scaler."""
        try:
            logger.info(f"Loading model from: {self.model_path}")

            # Load model
            with open(self.model_path, 'rb') as f:
                self.model = pickle.load(f)

            # Load scaler
            with open(self.scaler_path, 'rb') as f:
                self.scaler = pickle.load(f)

            # Load expected features from feature importance file
            feature_importance_path = self.model_path.parent / "feature_importance.csv"
            if feature_importance_path.exists():
                import pandas as pd
                feature_df = pd.read_csv(feature_importance_path)
                self.expected_features = feature_df['feature'].tolist()
                logger.info(f"✓ Loaded {len(self.expected_features)} expected features")
            else:
                logger.warning("feature_importance.csv not found, will use all features")
                self.expected_features = None

            # Extract model info
            self.model_name = type(self.model).__name__
            self.model_version = self.model_path.stem

            logger.info(f"✓ Model loaded: {self.model_name}")
            logger.info(f"✓ Scaler loaded")

        except Exception as e:
            logger.error(f"Failed to load model: {str(e)}")
            raise

    def preprocess_patient(self, patient: PatientInput) -> pd.DataFrame:
        """
        Preprocess patient data to match training format.

        Generates the exact 46 features expected by the production scaler/model.

        Args:
            patient: Patient input data

        Returns:
            DataFrame with 46 engineered features matching scaler expectations
        """
        # Use production feature generator
        df_features = create_production_features(patient)

        return df_features

    def predict(self, patient: PatientInput) -> PredictionResponse:
        """
        Make prediction for a single patient.

        Args:
            patient: Patient input data

        Returns:
            Prediction response with risk score, recommendations, and business metrics
        """
        try:
            # Preprocess using template approach (handles all 83 features correctly)
            X_final = preprocess_with_template(patient, self.scaler, self.expected_features)

            # Make prediction (CatBoost handles scaling internally for non-scaled features)
            risk_score = float(self.model.predict_proba(X_final)[0, 1])
            prediction = int(risk_score >= 0.5)

            # Determine risk level
            risk_level = self._get_risk_level(risk_score)

            # Get feature importance and top risk factors
            top_risk_factors, protective_factors = self._get_risk_factors(X_final, X_final.columns.tolist())

            # Generate clinical recommendations
            recommendations = self._get_recommendations(risk_level, risk_score)

            # Calculate business metrics
            business_metrics = self._calculate_business_metrics(
                risk_score, recommendations
            )

            # Generate clinical summary
            clinical_summary = self._generate_clinical_summary(
                patient, risk_score, risk_level, top_risk_factors
            )

            # Build response
            response = PredictionResponse(
                readmission_risk_score=risk_score,
                risk_level=risk_level,
                prediction=prediction,
                risk_percentage=round(risk_score * 100, 1),
                confidence="High" if abs(risk_score - 0.5) > 0.2 else "Medium",
                top_risk_factors=top_risk_factors,
                protective_factors=protective_factors,
                clinical_summary=clinical_summary,
                recommended_interventions=recommendations,
                business_metrics=business_metrics,
                model_name=self.model_name,
                model_version=self.model_version,
                prediction_timestamp=datetime.utcnow().isoformat() + "Z"
            )

            return response

        except Exception as e:
            logger.error(f"Prediction failed: {str(e)}")
            raise

    def _get_risk_level(self, risk_score: float) -> str:
        """Categorize risk score into risk level."""
        if risk_score < 0.3:
            return "Bajo"
        elif risk_score < 0.5:
            return "Moderado"
        elif risk_score < 0.7:
            return "Alto"
        else:
            return "Muy Alto"

    def _get_risk_factors(self, X: pd.DataFrame, feature_names: List[str]) -> Tuple[List[RiskFactor], List[RiskFactor]]:
        """
        Get top risk factors using feature importance.

        Args:
            X: Feature DataFrame
            feature_names: List of feature names

        Returns:
            Tuple of (top_risk_factors, protective_factors)
        """
        # Get feature importances from model
        if hasattr(self.model, 'feature_importances_'):
            importances = self.model.feature_importances_
        else:
            # Fallback: use random importances
            importances = np.random.random(len(feature_names))

        # Create risk factors
        risk_factors = []
        for i, (name, importance, value) in enumerate(zip(feature_names, importances, X.iloc[0])):
            # Convert technical name to human-readable
            readable_name = self._humanize_feature_name(name)

            # Determine direction (simplified)
            direction = "Increases" if value > 0 else "Decreases"

            risk_factors.append(RiskFactor(
                feature_name=readable_name,
                feature_value=value,
                importance=float(importance),
                direction=direction
            ))

        # Sort by importance
        risk_factors.sort(key=lambda x: abs(x.importance), reverse=True)

        # Split into risk factors (positive) and protective (negative)
        increasing = [rf for rf in risk_factors if rf.direction == "Increases"][:10]
        decreasing = [rf for rf in risk_factors if rf.direction == "Decreases"][:5]

        return increasing, decreasing

    def _humanize_feature_name(self, feature_name: str) -> str:
        """Convert technical feature name to human-readable format."""
        name_map = {
            'number_inpatient': 'Number of Inpatient Visits',
            'time_in_hospital': 'Length of Stay',
            'num_medications': 'Number of Medications',
            'num_procedures': 'Number of Procedures',
            'number_emergency': 'Emergency Visits',
            'number_outpatient': 'Outpatient Visits',
            'age': 'Age',
            'num_lab_procedures': 'Number of Lab Procedures',
            'number_diagnoses': 'Number of Diagnoses',
            'is_elderly': 'Elderly Patient',
            'polypharmacy': 'Polypharmacy',
            'readmission_acceleration': 'Readmission Pattern',
            'clinical_instability_index': 'Clinical Instability',
            'treatment_intensity': 'Treatment Intensity'
        }
        return name_map.get(feature_name, feature_name.replace('_', ' ').title())

    def _get_recommendations(self, risk_level: str, risk_score: float) -> List[ClinicalRecommendation]:
        """Generate clinical recommendations based on risk level."""
        recommendations = []

        if risk_level in ["Alto", "Muy Alto"]:
            recommendations.append(ClinicalRecommendation(
                intervention_type="Care Coordination",
                description="Assign dedicated care coordinator for 30-day follow-up",
                priority="High",
                estimated_cost=self.INTERVENTION_COSTS["care_coordination"]
            ))
            recommendations.append(ClinicalRecommendation(
                intervention_type="Home Health Visit",
                description="Schedule home health visit within 48 hours of discharge",
                priority="High",
                estimated_cost=self.INTERVENTION_COSTS["home_health_visit"]
            ))
            recommendations.append(ClinicalRecommendation(
                intervention_type="Medication Reconciliation",
                description="Comprehensive medication review with pharmacist",
                priority="High",
                estimated_cost=self.INTERVENTION_COSTS["medication_reconciliation"]
            ))

        if risk_level == "Muy Alto":
            recommendations.append(ClinicalRecommendation(
                intervention_type="Telehealth Monitoring",
                description="Daily telehealth check-ins for 2 weeks post-discharge",
                priority="High",
                estimated_cost=self.INTERVENTION_COSTS["telehealth_monitoring"]
            ))

        if risk_level == "Moderado":
            recommendations.append(ClinicalRecommendation(
                intervention_type="Telehealth Monitoring",
                description="Weekly telehealth check-ins for 4 weeks",
                priority="Medium",
                estimated_cost=self.INTERVENTION_COSTS["telehealth_monitoring"]
            ))
            recommendations.append(ClinicalRecommendation(
                intervention_type="Medication Reconciliation",
                description="Medication review within 7 days of discharge",
                priority="Medium",
                estimated_cost=self.INTERVENTION_COSTS["medication_reconciliation"]
            ))

        if risk_level == "Bajo":
            recommendations.append(ClinicalRecommendation(
                intervention_type="Standard Follow-up",
                description="Routine follow-up appointment within 14 days",
                priority="Low",
                estimated_cost=0.0
            ))

        return recommendations

    def _calculate_business_metrics(self, risk_score: float,
                                   recommendations: List[ClinicalRecommendation]) -> BusinessMetrics:
        """Calculate business impact and ROI metrics."""
        # Calculate intervention cost
        intervention_cost = sum(r.estimated_cost for r in recommendations)

        # Expected cost without intervention
        expected_cost_without = risk_score * self.READMISSION_COST

        # Assume interventions reduce risk by 20-40% depending on intensity
        risk_reduction = 0.2 if intervention_cost < 1000 else 0.3 if intervention_cost < 2000 else 0.4
        reduced_risk = max(0, risk_score - risk_reduction)

        # Expected cost with intervention
        expected_cost_with = reduced_risk * self.READMISSION_COST + intervention_cost

        # Net benefit
        net_benefit = expected_cost_without - expected_cost_with

        # ROI
        roi_percentage = (net_benefit / intervention_cost * 100) if intervention_cost > 0 else 0

        # Cost-effective if net benefit > 0
        is_cost_effective = net_benefit > 0

        # Priority score (0-100) based on risk and potential savings
        priority_score = min(100, risk_score * 100 + (net_benefit / 100))

        return BusinessMetrics(
            readmission_cost=self.READMISSION_COST,
            intervention_cost=intervention_cost,
            expected_cost_without_intervention=expected_cost_without,
            expected_cost_with_intervention=expected_cost_with,
            net_benefit=net_benefit,
            roi_percentage=round(roi_percentage, 1),
            is_cost_effective=is_cost_effective,
            priority_score=round(priority_score, 1)
        )

    def _generate_clinical_summary(self, patient: PatientInput, risk_score: float,
                                  risk_level: str, risk_factors: List[RiskFactor]) -> str:
        """Generate human-readable clinical summary."""
        summary_parts = []

        # Risk assessment
        summary_parts.append(
            f"Patient has a {risk_score*100:.0f}% probability of readmission within 30 days ({risk_level} risk)."
        )

        # Key risk factors
        if len(risk_factors) >= 3:
            top_3 = risk_factors[:3]
            factors_str = ", ".join([f.feature_name.lower() for f in top_3])
            summary_parts.append(
                f"Primary risk factors include {factors_str}."
            )

        # Recommendation
        if risk_level == "Muy Alto":
            summary_parts.append(
                "Intensive post-discharge interventions strongly recommended with daily monitoring."
            )
        elif risk_level == "Alto":
            summary_parts.append(
                "Close post-discharge follow-up recommended with home health visit within 48 hours."
            )
        elif risk_level == "Moderado":
            summary_parts.append(
                "Standard follow-up with telehealth monitoring recommended."
            )
        else:
            summary_parts.append(
                "Routine follow-up care is sufficient."
            )

        return " ".join(summary_parts)

    def get_model_info(self) -> Dict[str, Any]:
        """Get model information and metadata."""
        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "model_path": str(self.model_path),
            "scaler_path": str(self.scaler_path),
            "is_loaded": self.model is not None
        }
