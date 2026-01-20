"""
Train Production Model - Binary Readmission Prediction

Trains the final CatBoost model on the full dataset and saves it for production.
"""

import sys
from pathlib import Path
import pandas as pd
import pickle
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from catboost import CatBoostClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, precision_recall_curve, auc
from src.utils.logger import logger


def train_production_model(dataset_path: str, output_dir: str = "models/production"):
    """Train and save production model."""

    logger.info("=" * 80)
    logger.info("TRAINING PRODUCTION MODEL - CatBoost")
    logger.info("=" * 80)

    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Load dataset
    logger.info(f"\nLoading dataset: {dataset_path}")
    df = pd.read_csv(dataset_path)
    logger.info(f"Dataset shape: {df.shape}")

    # Separate features and target
    y = df['readmitted']
    X = df.drop(columns=['readmitted'])

    # Select only numeric columns to avoid categorical issues
    numeric_cols = X.select_dtypes(include=['int64', 'float64']).columns
    X = X[numeric_cols]

    logger.info(f"\nFeatures: {X.shape[1]} (numeric only)")
    logger.info(f"\nTarget distribution:")
    logger.info(f"  Class 0 (No readmission):  {(y==0).sum()} ({(y==0).sum()/len(y)*100:.1f}%)")
    logger.info(f"  Class 1 (Readmission):     {(y==1).sum()} ({(y==1).sum()/len(y)*100:.1f}%)")

    # Split for validation
    logger.info("\nCreating train/validation split (80/20)...")
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    logger.info(f"  Train set: {X_train.shape[0]} samples")
    logger.info(f"  Validation set: {X_val.shape[0]} samples")

    # Create CatBoost model with best parameters from CV
    logger.info("\nTraining CatBoost model...")
    model = CatBoostClassifier(
        iterations=1000,
        learning_rate=0.05,
        depth=6,
        l2_leaf_reg=3.0,
        auto_class_weights='Balanced',
        random_seed=42,
        verbose=100
    )

    # Train on full training set
    model.fit(
        X_train, y_train,
        eval_set=(X_val, y_val),
        verbose=100,
        early_stopping_rounds=50
    )

    # Evaluate on validation set
    logger.info("\n" + "=" * 80)
    logger.info("VALIDATION RESULTS")
    logger.info("=" * 80)

    y_pred_proba = model.predict_proba(X_val)[:, 1]
    y_pred = model.predict(X_val)

    # Calculate metrics
    roc_auc = roc_auc_score(y_val, y_pred_proba)
    precision, recall, _ = precision_recall_curve(y_val, y_pred_proba)
    pr_auc = auc(recall, precision)

    from sklearn.metrics import precision_score, recall_score, f1_score
    precision_val = precision_score(y_val, y_pred)
    recall_val = recall_score(y_val, y_pred)
    f1_val = f1_score(y_val, y_pred)

    logger.info(f"\nValidation Metrics:")
    logger.info(f"  ROC-AUC:   {roc_auc:.4f}")
    logger.info(f"  PR-AUC:    {pr_auc:.4f}")
    logger.info(f"  Precision: {precision_val:.4f}")
    logger.info(f"  Recall:    {recall_val:.4f}")
    logger.info(f"  F1-Score:  {f1_val:.4f}")

    # Save model
    model_file = output_path / "readmission_model.pkl"
    with open(model_file, 'wb') as f:
        pickle.dump(model, f)
    logger.info(f"\n✓ Model saved: {model_file}")

    # Save metadata
    metadata = {
        'model_type': 'CatBoostClassifier',
        'trained_at': datetime.now().isoformat(),
        'dataset_shape': df.shape,
        'features': X.columns.tolist(),
        'metrics': {
            'roc_auc': roc_auc,
            'pr_auc': pr_auc,
            'precision': precision_val,
            'recall': recall_val,
            'f1_score': f1_val
        },
        'hyperparameters': {
            'iterations': 1000,
            'learning_rate': 0.05,
            'depth': 6,
            'l2_leaf_reg': 3.0,
            'auto_class_weights': 'Balanced'
        }
    }

    metadata_file = output_path / "model_metadata.pkl"
    with open(metadata_file, 'wb') as f:
        pickle.dump(metadata, f)
    logger.info(f"✓ Metadata saved: {metadata_file}")

    # Get feature importance
    feature_importance = pd.DataFrame({
        'feature': X.columns,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False)

    importance_file = output_path / "feature_importance.csv"
    feature_importance.to_csv(importance_file, index=False)
    logger.info(f"✓ Feature importance saved: {importance_file}")

    logger.info("\n" + "=" * 80)
    logger.info("✅ PRODUCTION MODEL TRAINING COMPLETE")
    logger.info("=" * 80)
    logger.info(f"\nModel ready for deployment:")
    logger.info(f"  Location: {model_file}")
    logger.info(f"  ROC-AUC: {roc_auc:.4f}")
    logger.info(f"  Features: {len(X.columns)}")

    return model_file, metadata


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Train production model")
    parser.add_argument(
        "--dataset",
        type=str,
        required=True,
        help="Path to binary dataset CSV"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="models/production",
        help="Output directory"
    )

    args = parser.parse_args()

    try:
        model_file, metadata = train_production_model(args.dataset, args.output_dir)
        print(f"\n✅ Success! Model saved to: {model_file}")
        sys.exit(0)
    except Exception as e:
        logger.error(f"❌ Training failed: {str(e)}", exc_info=True)
        sys.exit(1)
