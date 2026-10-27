import pandas as pd
import joblib
from sklearn.metrics import (recall_score, precision_score, f1_score,
                              average_precision_score, confusion_matrix,
                              classification_report)

BASE_PATH = "/Users/siddharthmakwana/Desktop/ML capstone project/"

print("="*60)
print(" DRIFTSENTRY — BASELINE MODEL DEMONSTRATION")
print("="*60)

# 1. Load cleaned data + trained baseline model
paysim = pd.read_parquet(BASE_PATH + "paysim_cleaned.parquet")
model = joblib.load(BASE_PATH + "baseline_model_v1.pkl")

if 'day' in paysim.columns:
    paysim = paysim.drop(columns=['day'])
paysim = paysim.sort_values('step').reset_index(drop=True)

print(f"\nModel type: {type(model).__name__}")
print(f"Dataset size: {paysim.shape[0]:,} transactions")
print(f"Fraud rate: {paysim['isFraud'].mean()*100:.3f}%")

# 2. Recreate the same chronological 80-20 split used during training
split_idx = int(len(paysim) * 0.8)
test_df = paysim.iloc[split_idx:]
X_test = test_df.drop(columns=['isFraud', 'step'])
y_test = test_df['isFraud']

print(f"Test set (most recent 20%, chronological): {X_test.shape[0]:,} transactions")

# 3. Run predictions live
preds = model.predict(X_test)
probs = model.predict_proba(X_test)[:, 1]

# 4. Show results clearly
print("\n" + "-"*60)
print(" RESULTS ON HELD-OUT TEST SET")
print("-"*60)
print(f"Precision : {precision_score(y_test, preds):.4f}")
print(f"Recall    : {recall_score(y_test, preds):.4f}")
print(f"F1-Score  : {f1_score(y_test, preds):.4f}")
print(f"AUC-PR    : {average_precision_score(y_test, probs):.4f}")

cm = confusion_matrix(y_test, preds)
print("\nConfusion Matrix:")
print(f"                Predicted Legit   Predicted Fraud")
print(f"Actual Legit    {cm[0][0]:>15,}   {cm[0][1]:>15,}")
print(f"Actual Fraud    {cm[1][0]:>15,}   {cm[1][1]:>15,}")

n_fraud = y_test.sum()
n_caught = cm[1][1]
print(f"\n>> Out of {n_fraud:,} actual fraud transactions in the test set,")
print(f">> the model correctly caught {n_caught:,} of them.")

print("\n" + "="*60)
print(" This is the DriftSentry baseline (Version 1) — Phase 5 complete.")
print(" Next: streaming simulation + drift detection (Phase 6-7).")
print("="*60)