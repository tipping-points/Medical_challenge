"""
Simplified approach: Use dataset binary as template for predictions.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from schemas import PatientInput


def preprocess_with_template(patient: PatientInput, scaler, expected_features: list) -> tuple:
    """
    Use binary dataset as template and update with patient values.

    Args:
        patient: Patient input
        scaler: Fitted scaler
        expected_features: List of 83 expected features for model

    Returns:
        tuple: (X_scaled for scaler features, X_full for model with all features)
    """
    # Load dataset template
    dataset_path = Path("data/binary/binary_dataset_20260120_151126.csv")

    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    # Load one row as template (skip target column)
    df_template = pd.read_csv(dataset_path, nrows=1)
    if 'readmitted' in df_template.columns:
        df_template = df_template.drop(columns=['readmitted'])

    # Update template with patient values
    patient_dict = patient.model_dump()

    # Direct mappings (fields that exist in both)
    for field in ['age', 'gender', 'time_in_hospital', 'admission_type_id',
                  'discharge_disposition_id', 'admission_source_id',
                  'num_lab_procedures', 'num_procedures', 'num_medications',
                  'number_diagnoses', 'number_outpatient', 'number_emergency',
                  'number_inpatient', 'A1Cresult', 'max_glu_serum',
                  'insulin', 'diabetesMed', 'change']:
        if field in df_template.columns:
            df_template.at[0, field] = patient_dict.get(field, df_template.at[0, field])

    # Get scaler features (46 features)
    scaler_feature_names = scaler.feature_names_in_
    X_for_scaler = df_template[scaler_feature_names]

    # Scale
    X_scaled = pd.DataFrame(
        scaler.transform(X_for_scaler),
        columns=scaler_feature_names
    )

    # Get ALL features for model (83 features)
    # Some are scaled, some are not
    X_full = df_template.copy()

    # Replace scaled features
    for col in scaler_feature_names:
        if col in X_full.columns:
            X_full[col] = X_scaled[col]

    # Select only expected features in correct order
    X_final = X_full[expected_features]

    return X_final
