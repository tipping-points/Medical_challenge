"""
Production Feature Generator
Generates exactly the 46 features expected by the production scaler and model.
"""

import pandas as pd
import numpy as np
from schemas import PatientInput


def create_production_features(patient: PatientInput) -> tuple:
    """
    Create features for production model.

    Returns:
        tuple: (features_for_scaler_46, all_features_for_model_83)
    """
    # Generate the 46 features for scaler
    features_46 = _generate_scaler_features(patient)

    # Generate additional features for model
    features_83 = _generate_all_model_features(patient, features_46)

    return features_46, features_83


def _generate_scaler_features(patient: PatientInput) -> pd.DataFrame:
    """
    Create the exact 46 features expected by the production model/scaler.

    Args:
        patient: Patient input data

    Returns:
        DataFrame with 46 features in the exact order expected
    """
    data = patient.model_dump()

    # Initialize features dict
    features = {}

    # 1-12: Base features directly from input
    features['age'] = data['age']
    features['admission_type_id'] = data['admission_type_id']
    features['discharge_disposition_id'] = data['discharge_disposition_id']
    features['admission_source_id'] = data['admission_source_id']
    features['time_in_hospital'] = data['time_in_hospital']
    features['num_lab_procedures'] = data['num_lab_procedures']
    features['num_procedures'] = data['num_procedures']
    features['num_medications'] = data['num_medications']
    features['number_outpatient'] = data['number_outpatient']
    features['number_emergency'] = data['number_emergency']
    features['number_inpatient'] = data['number_inpatient']
    features['number_diagnoses'] = data['number_diagnoses']

    # 13: lab_intensity
    features['lab_intensity'] = data['num_lab_procedures'] / max(data['time_in_hospital'], 1)

    # 14: medical_complexity
    features['medical_complexity'] = data['number_diagnoses'] + data['num_procedures']

    # 15: total_prior_visits
    features['total_prior_visits'] = (
        data['number_outpatient'] +
        data['number_emergency'] +
        data['number_inpatient']
    )

    # 16: emergency_ratio
    total_visits = features['total_prior_visits']
    features['emergency_ratio'] = data['number_emergency'] / max(total_visits, 1)

    # 17: diabetes_med_count
    diabetes_meds = 0
    diabetes_meds += 1 if data['insulin'] != 'No' else 0
    diabetes_meds += 1 if data['diabetesMed'] == 'Yes' else 0
    features['diabetes_med_count'] = diabetes_meds

    # 18: comorbidity_score (simple proxy based on diagnoses)
    features['comorbidity_score'] = min(data['number_diagnoses'] * 1.5, 20)

    # 19: acute_care_visits
    features['acute_care_visits'] = data['number_emergency'] + data['number_inpatient']

    # 20: procedures_per_day
    features['procedures_per_day'] = data['num_procedures'] / max(data['time_in_hospital'], 1)

    # 21: medications_per_day
    features['medications_per_day'] = data['num_medications'] / max(data['time_in_hospital'], 1)

    # 22: diagnosis_procedure_ratio
    features['diagnosis_procedure_ratio'] = data['number_diagnoses'] / max(data['num_procedures'], 1)

    # 23: age_los_interaction
    features['age_los_interaction'] = data['age'] * data['time_in_hospital']

    # 24: lab_diagnosis_intensity
    features['lab_diagnosis_intensity'] = data['num_lab_procedures'] / max(data['number_diagnoses'], 1)

    # 25: los_procedure_burden
    features['los_procedure_burden'] = data['time_in_hospital'] * data['num_procedures']

    # 26: discharge_readmission_risk (based on discharge disposition)
    high_risk_discharges = [3, 6, 15, 16, 22, 23, 24]
    features['discharge_readmission_risk'] = 1 if data['discharge_disposition_id'] in high_risk_discharges else 0

    # 27: lace_score (simplified LACE score)
    lace = 0
    # Length of stay component (max 7 points)
    lace += min(data['time_in_hospital'], 7)
    # Acuity component (3 points for emergency admission)
    lace += 3 if data['admission_type_id'] == 1 else 0
    # Comorbidity (min(diagnoses, 3))
    lace += min(data['number_diagnoses'], 3)
    # Emergency dept visits (min(emergency_visits, 4))
    lace += min(data['number_emergency'], 4)
    features['lace_score'] = lace

    # 28: hospital_score
    hosp = 0
    hosp += 2 if data['number_emergency'] > 0 else 0
    hosp += 2 if data['number_diagnoses'] >= 5 else 0
    hosp += 2 if data['time_in_hospital'] >= 5 else 0
    hosp += 1 if data['num_procedures'] >= 2 else 0
    features['hospital_score'] = hosp

    # 29: medication_adherence_risk
    features['medication_adherence_risk'] = 1 if data['num_medications'] >= 10 else 0

    # 30: medication_complexity_index
    features['medication_complexity_index'] = (
        data['num_medications'] +
        diabetes_meds +
        (1 if data['change'] == 'Yes' else 0)
    )

    # 31: admission_frequency_trend
    features['admission_frequency_trend'] = data['number_inpatient'] / max(data['time_in_hospital'], 1)

    # 32: charlson_index_enhanced (simplified Charlson)
    charlson = 0
    # Age component
    if data['age'] >= 40: charlson += 1
    if data['age'] >= 50: charlson += 1
    if data['age'] >= 60: charlson += 1
    if data['age'] >= 70: charlson += 2
    if data['age'] >= 80: charlson += 3
    # Comorbidity proxy (based on number of diagnoses)
    charlson += min(data['number_diagnoses'], 8)
    # Diabetes indicator
    charlson += 1 if diabetes_meds > 0 else 0
    features['charlson_index_enhanced'] = charlson

    # 33: elixhauser_score (simplified Elixhauser)
    elixhauser = 0
    elixhauser += min(data['number_diagnoses'] * 2, 15)
    elixhauser += 2 if diabetes_meds > 0 else 0
    elixhauser += 2 if data['age'] >= 65 else 0
    features['elixhauser_score'] = elixhauser

    # 34: organ_dysfunction_count (proxy based on diagnoses and procedures)
    features['organ_dysfunction_count'] = min(data['number_diagnoses'] // 2, 5)

    # 35: clinical_instability_index
    instability = 0
    instability += 3 if data['admission_type_id'] == 1 else 0  # Emergency
    instability += 2 if data['num_lab_procedures'] > 50 else 0
    instability += 2 if data['num_procedures'] > 3 else 0
    instability += 1 if data['number_diagnoses'] > 7 else 0
    features['clinical_instability_index'] = instability

    # 36: procedure_complexity_score
    features['procedure_complexity_score'] = data['num_procedures'] * 1.5

    # 37: diabetes_med_ratio
    features['diabetes_med_ratio'] = diabetes_meds / max(data['num_medications'], 1)

    # 38: age_adjusted_polypharmacy
    is_polypharmacy = 1 if data['num_medications'] >= 5 else 0
    features['age_adjusted_polypharmacy'] = data['age'] * is_polypharmacy

    # 39: diagnosis_treatment_mismatch (proxy: high diagnoses vs low procedures)
    features['diagnosis_treatment_mismatch'] = max(0, data['number_diagnoses'] - data['num_procedures'] * 2)

    # 40: care_coordination_score (inverse of fragmentation)
    fragmentation = features['total_prior_visits'] / max(data['time_in_hospital'], 1)
    features['care_coordination_score'] = 10 - min(fragmentation, 10)

    # 41: care_fragmentation_index
    features['care_fragmentation_index'] = fragmentation

    # 42: diagnostic_velocity (diagnoses per day)
    features['diagnostic_velocity'] = data['number_diagnoses'] / max(data['time_in_hospital'], 1)

    # 43: lab_efficiency
    features['lab_efficiency'] = features['lab_intensity']  # Same as lab_intensity

    # 44: treatment_intensity (combined procedures + meds per day)
    features['treatment_intensity'] = (data['num_procedures'] + data['num_medications']) / max(data['time_in_hospital'], 1)

    # 45: readmission_acceleration (combination of risk factors)
    features['readmission_acceleration'] = (
        features['acute_care_visits'] +
        features['emergency_ratio'] * 5 +
        (1 if data['number_inpatient'] > 0 else 0) * 3
    )

    # 46: diabetes_regimen_complexity
    features['diabetes_regimen_complexity'] = diabetes_meds * data['num_medications']

    # Create DataFrame with features in exact order
    return pd.DataFrame([features])


def get_expected_feature_names():
    """Return the exact list of 46 feature names in order."""
    return [
        'age', 'admission_type_id', 'discharge_disposition_id',
        'admission_source_id', 'time_in_hospital', 'num_lab_procedures',
        'num_procedures', 'num_medications', 'number_outpatient',
        'number_emergency', 'number_inpatient', 'number_diagnoses',
        'lab_intensity', 'medical_complexity', 'total_prior_visits',
        'emergency_ratio', 'diabetes_med_count', 'comorbidity_score',
        'acute_care_visits', 'procedures_per_day', 'medications_per_day',
        'diagnosis_procedure_ratio', 'age_los_interaction',
        'lab_diagnosis_intensity', 'los_procedure_burden',
        'discharge_readmission_risk', 'lace_score', 'hospital_score',
        'medication_adherence_risk', 'medication_complexity_index',
        'admission_frequency_trend', 'charlson_index_enhanced',
        'elixhauser_score', 'organ_dysfunction_count',
        'clinical_instability_index', 'procedure_complexity_score',
        'diabetes_med_ratio', 'age_adjusted_polypharmacy',
        'diagnosis_treatment_mismatch', 'care_coordination_score',
        'care_fragmentation_index', 'diagnostic_velocity',
        'lab_efficiency', 'treatment_intensity',
        'readmission_acceleration', 'diabetes_regimen_complexity'
    ]
