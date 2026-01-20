"""
Feature engineering module for creating meaningful features from healthcare data.
Standalone version for API usage without external dependencies.
"""

from typing import List, Dict
import pandas as pd
import numpy as np
import logging

logger = logging.getLogger(__name__)


class FeatureEngineer:
    """Create and engineer features for readmission prediction."""

    def __init__(self):
        """Initialize feature engineer."""
        self.categorical_features = ['gender', 'race']
        self.numerical_features = [
            'age', 'time_in_hospital', 'num_lab_procedures', 'num_procedures',
            'num_medications', 'number_outpatient', 'number_emergency',
            'number_inpatient', 'number_diagnoses'
        ]

    def create_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Create all engineered features.

        Args:
            df: Input DataFrame

        Returns:
            DataFrame with engineered features
        """
        logger.info("Starting feature engineering...")
        df_features = df.copy()

        # Ensure age is numeric
        if 'age' in df_features.columns:
            df_features['age'] = pd.to_numeric(df_features['age'], errors='coerce').fillna(50)

        # Create all feature groups
        df_features = self._create_age_features(df_features)
        df_features = self._create_medical_complexity_features(df_features)
        df_features = self._create_utilization_features(df_features)
        df_features = self._create_medication_features(df_features)
        df_features = self._create_clinical_risk_features(df_features)
        df_features = self._create_efficiency_features(df_features)
        df_features = self._create_interaction_features(df_features)
        df_features = self._create_clinical_risk_scores(df_features)
        df_features = self._create_medication_intelligence_features(df_features)
        df_features = self._create_utilization_patterns(df_features)
        df_features = self._create_temporal_features(df_features)
        df_features = self._create_advanced_comorbidity_scores(df_features)
        df_features = self._create_enhanced_features(df_features)

        logger.info(f"Feature engineering complete. Shape: {df_features.shape}")
        return df_features

    def _create_age_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create age-related features."""
        if 'age' in df.columns:
            df['age_squared'] = df['age'] ** 2
            df['is_elderly'] = (df['age'] >= 65).astype(int)
            df['is_very_elderly'] = (df['age'] >= 80).astype(int)
        return df

    def _create_medical_complexity_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create medical complexity features."""
        if 'number_diagnoses' in df.columns and 'num_procedures' in df.columns:
            df['medical_complexity'] = df['number_diagnoses'] + df['num_procedures']
            df['diagnosis_procedure_ratio'] = df['number_diagnoses'] / (df['num_procedures'] + 1)

        if 'num_medications' in df.columns:
            df['polypharmacy'] = (df['num_medications'] >= 5).astype(int)
            df['extreme_polypharmacy'] = (df['num_medications'] >= 10).astype(int)

        return df

    def _create_utilization_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create healthcare utilization features."""
        if all(col in df.columns for col in ['number_outpatient', 'number_emergency', 'number_inpatient']):
            df['total_prior_visits'] = df['number_outpatient'] + df['number_emergency'] + df['number_inpatient']
            df['acute_care_visits'] = df['number_emergency'] + df['number_inpatient']
            df['high_utilizer'] = (df['total_prior_visits'] >= 3).astype(int)
            df['frequent_acute_care'] = (df['acute_care_visits'] >= 2).astype(int)

        return df

    def _create_medication_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create medication-related features."""
        # Binary medication flags
        if 'change' in df.columns:
            df['medication_changed'] = (df['change'] == 'Ch').astype(int)

        if 'diabetesMed' in df.columns:
            df['on_diabetes_medication'] = (df['diabetesMed'] == 'Yes').astype(int)

        if 'insulin' in df.columns:
            df['insulin_user'] = (df['insulin'].isin(['Down', 'Steady', 'Up'])).astype(int)

        # Medication ratios
        if 'num_medications' in df.columns and 'number_diagnoses' in df.columns:
            df['medications_per_diagnosis'] = df['num_medications'] / (df['number_diagnoses'] + 1)

        if 'num_medications' in df.columns and 'time_in_hospital' in df.columns:
            df['medications_per_day'] = df['num_medications'] / (df['time_in_hospital'] + 1)

        return df

    def _create_clinical_risk_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create clinical risk features."""
        if 'admission_type_id' in df.columns:
            df['emergency_admission'] = (df['admission_type_id'] == 1).astype(int)

        if 'discharge_disposition_id' in df.columns:
            high_risk_discharges = [2, 3, 4, 10, 11, 13, 14, 19, 20, 21]
            df['high_risk_discharge'] = df['discharge_disposition_id'].isin(high_risk_discharges).astype(int)

        if 'time_in_hospital' in df.columns:
            df['extended_los'] = (df['time_in_hospital'] >= 7).astype(int)
            df['very_short_los'] = (df['time_in_hospital'] <= 1).astype(int)

        return df

    def _create_efficiency_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create efficiency and intensity features."""
        if 'time_in_hospital' in df.columns:
            if 'num_procedures' in df.columns:
                df['procedures_per_day'] = df['num_procedures'] / (df['time_in_hospital'] + 1)

            if 'num_lab_procedures' in df.columns:
                df['lab_intensity'] = df['num_lab_procedures'] / (df['time_in_hospital'] + 1)

            if 'num_medications' in df.columns and 'num_procedures' in df.columns:
                df['treatment_intensity'] = (df['num_medications'] + df['num_procedures']) / (df['time_in_hospital'] + 1)

        return df

    def _create_interaction_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create interaction features."""
        if 'age' in df.columns and 'time_in_hospital' in df.columns:
            df['age_los_interaction'] = df['age'] * df['time_in_hospital']

        if 'age' in df.columns and 'num_medications' in df.columns:
            df['age_adjusted_polypharmacy'] = df['age'] * df['num_medications']

        if 'number_inpatient' in df.columns:
            df['readmission_acceleration'] = df['number_inpatient'] ** 2

        return df

    def _create_clinical_risk_scores(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create clinical risk scores."""
        # Charlson Comorbidity Index (simplified)
        charlson_score = 0
        if 'age' in df.columns:
            charlson_score += (df['age'] >= 50).astype(int)
            charlson_score += (df['age'] >= 60).astype(int)
            charlson_score += (df['age'] >= 70).astype(int)

        if 'number_diagnoses' in df.columns:
            charlson_score += (df['number_diagnoses'] >= 5).astype(int) * 2

        df['charlson_index'] = charlson_score
        df['charlson_index_enhanced'] = charlson_score * (df.get('time_in_hospital', 1) / 5)

        # Elixhauser Score (simplified)
        elixhauser = 0
        if 'number_diagnoses' in df.columns:
            elixhauser += df['number_diagnoses'] / 3
        if 'num_medications' in df.columns:
            elixhauser += df['num_medications'] / 5
        df['elixhauser_score'] = elixhauser

        # Clinical Instability Index
        if 'lab_intensity' in df.columns and 'procedures_per_day' in df.columns:
            df['clinical_instability_index'] = df['lab_intensity'] * df['procedures_per_day']

        return df

    def _create_medication_intelligence_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create medication intelligence features."""
        if 'num_medications' in df.columns:
            if 'on_diabetes_medication' in df.columns:
                df['diabetes_med_ratio'] = df['on_diabetes_medication'] * df['num_medications'] / (df['num_medications'] + 1)

            if 'insulin_user' in df.columns:
                df['insulin_complexity'] = df['insulin_user'] * df['num_medications']

            if 'time_in_hospital' in df.columns and 'number_diagnoses' in df.columns:
                df['medication_complexity_index'] = (df['num_medications'] * df['number_diagnoses']) / (df['time_in_hospital'] + 1)

        return df

    def _create_utilization_patterns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create utilization pattern features."""
        if all(col in df.columns for col in ['number_outpatient', 'number_emergency', 'number_inpatient']):
            total_visits = df['number_outpatient'] + df['number_emergency'] + df['number_inpatient']

            df['outpatient_ratio'] = df['number_outpatient'] / (total_visits + 1)
            df['emergency_ratio'] = df['number_emergency'] / (total_visits + 1)
            df['inpatient_ratio'] = df['number_inpatient'] / (total_visits + 1)

            df['care_fragmentation'] = (df['number_outpatient'] > 0).astype(int) + \
                                       (df['number_emergency'] > 0).astype(int) + \
                                       (df['number_inpatient'] > 0).astype(int)

            df['admission_frequency_trend'] = df['number_inpatient'] / (total_visits + 1)

        return df

    def _create_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create temporal features."""
        if 'time_in_hospital' in df.columns:
            df['los_squared'] = df['time_in_hospital'] ** 2
            df['los_category'] = pd.cut(df['time_in_hospital'],
                                       bins=[0, 2, 5, 10, 100],
                                       labels=[0, 1, 2, 3]).astype(int)

        if 'number_inpatient' in df.columns:
            df['recent_hospitalization'] = (df['number_inpatient'] > 0).astype(int)

        return df

    def _create_advanced_comorbidity_scores(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create advanced comorbidity scores."""
        # CCI Age-adjusted
        if 'charlson_index' in df.columns and 'age' in df.columns:
            df['cci_age_adjusted'] = df['charlson_index'] + ((df['age'] - 40) / 10).clip(lower=0)

        # Comorbidity burden
        if 'number_diagnoses' in df.columns and 'num_medications' in df.columns:
            df['comorbidity_burden'] = (df['number_diagnoses'] * 0.6 + df['num_medications'] * 0.4) / 10

        return df

    def _create_enhanced_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Create enhanced quality features."""
        # Lab efficiency
        if 'num_lab_procedures' in df.columns and 'number_diagnoses' in df.columns:
            df['lab_efficiency'] = df['num_lab_procedures'] / (df['number_diagnoses'] + 1)
            df['lab_diagnosis_intensity'] = df['num_lab_procedures'] * df['number_diagnoses']

        # Care coordination score
        if 'number_outpatient' in df.columns and 'number_inpatient' in df.columns:
            df['care_coordination_score'] = df['number_outpatient'] / (df['number_inpatient'] + 1)

        # Care fragmentation index
        if all(col in df.columns for col in ['number_outpatient', 'number_emergency', 'number_inpatient']):
            df['care_fragmentation_index'] = (
                (df['number_outpatient'] > 0).astype(int) +
                (df['number_emergency'] > 0).astype(int) +
                (df['number_inpatient'] > 0).astype(int)
            ) / 3

        # Procedure complexity
        if 'num_procedures' in df.columns and 'time_in_hospital' in df.columns:
            df['procedure_complexity_score'] = df['num_procedures'] / (df['time_in_hospital'] + 1)

        return df
