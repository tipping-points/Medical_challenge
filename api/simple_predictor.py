"""
Simple predictor that uses only available features from PatientInput.
Creates a minimal feature set that works with the trained model.
"""

import pandas as pd
import numpy as np
from schemas import PatientInput


def create_simple_features(patient: PatientInput) -> pd.DataFrame:
    """
    Create a simple feature set from patient input that matches model expectations.

    This creates only the most basic features that can be derived from PatientInput
    without complex medical domain knowledge.
    """
    data = patient.model_dump()

    # Base features directly from input
    features = {
        # Demographics
        'age': data['age'],

        # Admission details
        'time_in_hospital': data['time_in_hospital'],
        'admission_type_id': data['admission_type_id'],
        'discharge_disposition_id': data['discharge_disposition_id'],
        'admission_source_id': data['admission_source_id'],

        # Clinical metrics
        'num_lab_procedures': data['num_lab_procedures'],
        'num_procedures': data['num_procedures'],
        'num_medications': data['num_medications'],
        'number_diagnoses': data['number_diagnoses'],

        # Utilization history
        'number_outpatient': data['number_outpatient'],
        'number_emergency': data['number_emergency'],
        'number_inpatient': data['number_inpatient'],
    }

    # Simple engineered features
    features['age_squared'] = data['age'] ** 2
    features['is_elderly'] = 1 if data['age'] >= 65 else 0
    features['very_elderly'] = 1 if data['age'] >= 75 else 0

    # Medical complexity
    features['medical_complexity'] = data['number_diagnoses'] + data['num_procedures']
    features['polypharmacy'] = 1 if data['num_medications'] >= 5 else 0
    features['high_polypharmacy'] = 1 if data['num_medications'] >= 10 else 0

    # Utilization features
    features['total_prior_visits'] = (
        data['number_outpatient'] +
        data['number_emergency'] +
        data['number_inpatient']
    )
    features['acute_care_visits'] = data['number_emergency'] + data['number_inpatient']
    features['has_prior_admission'] = 1 if data['number_inpatient'] > 0 else 0
    features['has_er_visit'] = 1 if data['number_emergency'] > 0 else 0

    # Care fragmentation (simple proxy)
    features['care_fragmentation'] = (
        data['number_outpatient'] +
        data['number_emergency'] +
        data['number_inpatient']
    ) / max(data['time_in_hospital'], 1)

    # Lab intensity
    features['lab_efficiency'] = data['num_lab_procedures'] / max(data['time_in_hospital'], 1)
    features['lab_diagnosis_intensity'] = data['num_lab_procedures'] / max(data['number_diagnoses'], 1)

    # Treatment intensity
    features['procedure_per_day'] = data['num_procedures'] / max(data['time_in_hospital'], 1)
    features['medication_per_day'] = data['num_medications'] / max(data['time_in_hospital'], 1)

    # Age interactions
    features['age_los_interaction'] = data['age'] * data['time_in_hospital']
    features['age_medication_interaction'] = data['age'] * data['num_medications']
    features['age_adjusted_polypharmacy'] = data['age'] * (1 if data['num_medications'] >= 5 else 0)

    # Discharge risk
    features['high_risk_discharge'] = 1 if data['discharge_disposition_id'] in [3, 6, 15, 16] else 0
    features['home_discharge'] = 1 if data['discharge_disposition_id'] == 1 else 0

    # Emergency admission
    features['emergency_admission'] = 1 if data['admission_type_id'] == 1 else 0
    features['urgent_admission'] = 1 if data['admission_type_id'] in [1, 2] else 0

    # Medication indicators
    features['on_insulin'] = 1 if data['insulin'] != 'No' else 0
    features['insulin_up'] = 1 if data['insulin'] == 'Up' else 0
    features['on_diabetes_med'] = 1 if data['diabetesMed'] == 'Yes' else 0
    features['med_change'] = 1 if data['change'] == 'Yes' else 0

    # Diabetes control
    features['poor_glucose_control'] = 1 if data['max_glu_serum'] in ['>200', '>300'] else 0
    features['poor_a1c_control'] = 1 if data['A1Cresult'] in ['>7', '>8'] else 0

    # Complex medication management
    features['medication_complexity_index'] = (
        data['num_medications'] +
        (1 if data['insulin'] != 'No' else 0) +
        (1 if data['diabetesMed'] == 'Yes' else 0)
    )

    # Diabetes med ratio
    diabetes_meds = (1 if data['insulin'] != 'No' else 0) + (1 if data['diabetesMed'] == 'Yes' else 0)
    features['diabetes_med_ratio'] = diabetes_meds / max(data['num_medications'], 1)

    # Charlson index (simplified - without detailed diagnoses)
    charlson = 0
    charlson += 1 if data['age'] >= 50 else 0
    charlson += 1 if data['age'] >= 60 else 0
    charlson += 1 if data['age'] >= 70 else 0
    charlson += 1 if data['age'] >= 80 else 0
    charlson += min(data['number_diagnoses'], 10) * 0.5  # Rough proxy
    features['charlson_index_enhanced'] = charlson

    # Extended stay
    features['extended_stay'] = 1 if data['time_in_hospital'] >= 7 else 0
    features['very_extended_stay'] = 1 if data['time_in_hospital'] >= 10 else 0

    # High lab testing
    features['high_lab_testing'] = 1 if data['num_lab_procedures'] >= 50 else 0

    return pd.DataFrame([features])
