import os
import json
import joblib
import pandas as pd
import numpy as np
from datetime import datetime

import lightgbm as lgb
import shap


from catboost import CatBoostRegressor

from sklearn.model_selection import train_test_split, cross_val_score, RandomizedSearchCV
from sklearn.preprocessing import OrdinalEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# ============================================================
# Paths
# ============================================================
DATA_PATH = os.path.join("data", "UsedCarsSA_Clean_EN (1).csv")
MODEL_DIR = "model"

MODEL_PATH = os.path.join(MODEL_DIR, "car_model.pkl")
ENCODER_PATH = os.path.join(MODEL_DIR, "encoder.pkl")
BUNDLE_PATH = os.path.join(MODEL_DIR, "bundle.json")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")

# current system year
CURRENT_YEAR = datetime.now().year


def to_sar(x_log):
    return np.expm1(np.asarray(x_log))


def mape_percent(y_true, y_pred):
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    denom = np.clip(y_true, 1, None)
    return float(np.mean(np.abs((y_true - y_pred) / denom)) * 100)


def main():
    os.makedirs(MODEL_DIR, exist_ok=True)

    # Check if the CSV is in the root directory and move it to 'data/' if found
    if not os.path.exists(DATA_PATH) and os.path.exists("UsedCarsSA_Clean_EN (1).csv"):
        os.makedirs("data", exist_ok=True)
        os.rename("UsedCarsSA_Clean_EN (1).csv", DATA_PATH)
        print(f"Moved 'UsedCarsSA_Clean_EN (1).csv' to '{DATA_PATH}'")

    # ============================================================
    #  Step 1 — Load Data
    # ============================================================
    if not os.path.exists(DATA_PATH):
        raise FileNotFoundError(
            f"Dataset not found at: {DATA_PATH}\n"
            f"Create a folder named 'data' and put the CSV inside it with the exact name."
        )

    df = pd.read_csv(DATA_PATH)
    print(f"Loaded: {df.shape[0]:,} rows × {df.shape[1]} columns")

    print(f"\nPrice = 0 : {(df['Price'] == 0).sum()}")
    print(f"Price > 500K: {(df['Price'] > 500000).sum()}")
    print(f"Year < 2005 : {(df['Year'] < 2005).sum()}")
    print(f"Mileage > 500K: {(df['Mileage'] > 500000).sum()}")

    # ============================================================
    #  Step 2 — Clean Data
    # ============================================================
    before = len(df)
    df = df[(df["Price"] > 5000) & (df["Price"] < 500000)]
    df = df[(df["Mileage"] < 500000) & (df["Year"] >= 2005)]
    df = df.drop(columns=["Negotiable"], errors="ignore").dropna().drop_duplicates().reset_index(drop=True)

    mileage_cap = float(df["Mileage"].quantile(0.99))
    df["Mileage"] = df["Mileage"].clip(upper=mileage_cap)

    print(f"\nCleaning: {before:,} → {len(df):,} rows")
    print(f"Mileage cap (99%): {mileage_cap:,.0f} KM")

    # ============================================================
    #  Step 3 — Feature Engineering
    # ============================================================
    CAT_COLS = ["Make", "Type", "Origin", "Color", "Options",
                    "Fuel_Type", "Gear_Type", "Region"]

    for c in CAT_COLS:
        df[c] = df[c].astype(str).str.strip().str.title()

    df["Car_Age"] = CURRENT_YEAR - df["Year"]
    df["Mileage_Per_Year"] = df["Mileage"] / df["Car_Age"].clip(lower=1)

    make_freq = df["Make"].value_counts(normalize=True)
    df["Make_Freq"] = df["Make"].map(make_freq)
    make_freq_map = make_freq.to_dict()

    NUM_COLS = ["Year", "Engine_Size", "Mileage", "Car_Age", "Mileage_Per_Year", "Make_Freq"]
    FEATURES = CAT_COLS + NUM_COLS

    print(f"\nFeatures: {len(CAT_COLS)} cat + {len(NUM_COLS)} num = {len(FEATURES)} total")
    print("New features: Car_Age, Mileage_Per_Year, Make_Freq")

    # ============================================================
    #  Step 4 — Split Data
    # ============================================================
    X = df[FEATURES]

    # train on log(price)
    y = np.log1p(df["Price"])

    X_train, X_temp, y_train, y_temp = train_test_split(X, y, test_size=0.30, random_state=42)
    X_val, X_test, y_val, y_test = train_test_split(X_temp, y_temp, test_size=0.50, random_state=42)

    print(f"\nTrain: {len(X_train)} | Val: {len(X_val)} | Test: {len(X_test)}")

    # ============================================================
    #  Step 5 — Encode Categories
    # ============================================================
    encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)

    X_train_enc = X_train.copy()
    X_val_enc = X_val.copy()
    X_test_enc = X_test.copy()

    X_train_enc[CAT_COLS] = encoder.fit_transform(X_train[CAT_COLS])
    X_val_enc[CAT_COLS] = encoder.transform(X_val[CAT_COLS])
    X_test_enc[CAT_COLS] = encoder.transform(X_test[CAT_COLS])

    X_all_enc = X.copy()
    X_all_enc[CAT_COLS] = encoder.transform(X[CAT_COLS])

    # ============================================================
    #  Step 6 — Hyperparameter Tuning (LightGBM) [log target]
    # ============================================================
    print("\n" + "=" * 60)
    print("HYPERPARAMETER TUNING — LightGBM (20 trials × 5-Fold)")
    print("=" * 60)

    param_grid = {
        "n_estimators": [300, 500, 800, 1000],
        "learning_rate": [0.01, 0.03, 0.05, 0.08],
        "max_depth": [5, 6, 7, 8],
        "num_leaves": [31, 50, 63],
        "min_child_samples": [10, 20, 30],
        "subsample": [0.7, 0.8, 0.9],
        "colsample_bytree": [0.7, 0.8, 0.9],
        "reg_alpha": [0, 0.1, 0.5],
        "reg_lambda": [0, 0.1, 0.5],
    }

    search = RandomizedSearchCV(
        lgb.LGBMRegressor(random_state=42, verbose=-1),
        param_distributions=param_grid,
        n_iter=20,
        cv=5,
        scoring="neg_mean_absolute_error",  # tuning in log-space
        random_state=42,
        n_jobs=-1
    )
    search.fit(X_train_enc, y_train)

    print(f"\nBest CV MAE (log-space): {-search.best_score_:.6f}")
    print(f"Best params: {search.best_params_}")

    best_lgbm = search.best_estimator_

    # ============================================================
    #  Step 7 — Model Comparison [train log, evaluate SAR]
    # ============================================================
    print("\n" + "=" * 60)
    print("MODEL COMPARISON — LightGBM vs RandomForest vs CatBoost")
    print("=" * 60)

    rf = RandomForestRegressor(
        n_estimators=500,
        max_depth=15,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train_enc, y_train)

    cb = CatBoostRegressor(
        iterations=800,
        learning_rate=0.05,
        depth=6,
        l2_leaf_reg=3,
        random_seed=42,
        verbose=0
    )
    cb.fit(X_train_enc, y_train, eval_set=(X_val_enc, y_val), early_stopping_rounds=50)

    results = {}
    for name, m in [("LightGBM", best_lgbm), ("RandomForest", rf), ("CatBoost", cb)]:
        pred_log = m.predict(X_test_enc)
        train_pred_log = m.predict(X_train_enc)

        # evaluate on SAR
        y_test_sar = to_sar(y_test)
        y_pred_sar = to_sar(pred_log)

        y_train_sar = to_sar(y_train)
        y_train_pred_sar = to_sar(train_pred_log)

        cv = cross_val_score(m, X_all_enc, y, cv=5, scoring="r2")  # CV in log-space

        results[name] = {
            "MAE": mean_absolute_error(y_test_sar, y_pred_sar),
            "RMSE": float(np.sqrt(mean_squared_error(y_test_sar, y_pred_sar))),
            "R2": r2_score(y_test_sar, y_pred_sar),
            "MAPE": mape_percent(y_test_sar, y_pred_sar),
            "Train_R2": r2_score(y_train_sar, y_train_pred_sar),
            "CV_mean": float(cv.mean()),
            "CV_std": float(cv.std()),
        }

    print(f"\n{'Model':<15} {'MAE':>8} {'R²':>8} {'MAPE':>7} {'CV R²':>12} {'Gap':>6}")
    print("-" * 60)
    best_r2 = max(v["R2"] for v in results.values())
    for name, r in results.items():
        gap = r["Train_R2"] - r["R2"]
        star = " ★" if r["R2"] == best_r2 else ""
        print(f"{name:<15} {r['MAE']:>7,.0f} {r['R2']:>7.4f} {r['MAPE']:>6.1f}% "
              f"{r['CV_mean']:.4f}±{r['CV_std']:.3f} {gap:>5.3f}{star}")

    # ============================================================
    #  Step 8 — Final Evaluation (Best Model) [SAR metrics]
    # ============================================================
    model = best_lgbm
    y_pred_log = model.predict(X_test_enc)

    y_test_sar = to_sar(y_test)
    y_pred_sar = to_sar(y_pred_log)

    mae = mean_absolute_error(y_test_sar, y_pred_sar)
    rmse = float(np.sqrt(mean_squared_error(y_test_sar, y_pred_sar)))
    r2 = r2_score(y_test_sar, y_pred_sar)
    mape_val = mape_percent(y_test_sar, y_pred_sar)

    gap = r2_score(to_sar(y_train), to_sar(model.predict(X_train_enc))) - r2

    print("\n★ Final Model: LightGBM (tuned) — trained on log(price)")
    print(f"  MAE  = {mae:,.0f} SAR")
    print(f"  RMSE = {rmse:,.0f} SAR")
    print(f"  R²   = {r2:.4f}")
    print(f"  MAPE = {mape_val:.1f}%")
    print(f"  Gap  = {gap:.4f}")

    # ============================================================
    #  Step 9 — Cross-Validation (5-Fold)
    # ============================================================
    cv_r2 = cross_val_score(model, X_all_enc, y, cv=5, scoring="r2")
    cv_mae = -cross_val_score(model, X_all_enc, y, cv=5, scoring="neg_mean_absolute_error")  # log MAE

    for i in range(5):
        print(f"  Fold {i+1}: R²={cv_r2[i]:.4f}  MAE(log)={cv_mae[i]:.6f}")
    print(f"  Avg R²: {cv_r2.mean():.4f} ± {cv_r2.std():.4f}")
    print(f"  Avg MAE(log): {cv_mae.mean():.6f} ± {cv_mae.std():.6f}")

    # ============================================================
    #  Step 10 — Error Analysis by Brand (SAR space)
    # ============================================================
    print("\n" + "=" * 60)
    print("ERROR ANALYSIS BY BRAND")
    print("=" * 60)

    err = pd.DataFrame({
        "Make": X_test["Make"].values,
        "Year": X_test["Year"].values,
        "Actual": y_test_sar,
        "Pred": y_pred_sar,
    })
    err["AE"] = np.abs(err["Actual"] - err["Pred"])
    err["PE"] = (err["AE"] / np.clip(err["Actual"], 1, None)) * 100

    brand = (err.groupby("Make")
                 .agg(N=("AE", "count"), AvgPrice=("Actual", "mean"),
                      MAE=("AE", "mean"), MAPE=("PE", "mean"))
                 .sort_values("N", ascending=False).head(12))

    print(f"\n{'Brand':<15} {'N':>4} {'AvgPrice':>9} {'MAE':>9} {'MAPE':>7}")
    print("-" * 50)
    for n, r_ in brand.iterrows():
        print(f"{n:<15} {r_.N:>4.0f} {r_.AvgPrice:>8,.0f} {r_.MAE:>8,.0f} {r_.MAPE:>6.1f}% ")

    # ============================================================
    #  Step 11 — Error by Price Segment + Confidence Intervals
    # ============================================================
    print("\n" + "=" * 60)
    print("ERROR BY PRICE SEGMENT + CONFIDENCE INTERVALS")
    print("=" * 60)

    err["Seg"] = pd.cut(
        err["Actual"],
        bins=[0, 30000, 60000, 100000, 200000, 500000],
        labels=["<30K", "30-60K", "60-100K", "100-200K", "200K+"]
    )

    err["Residual"] = err["Actual"] - err["Pred"]

    seg = err.groupby("Seg", observed=True).agg(
        N=("AE", "count"),
        MAE=("AE", "mean"),
        MAPE=("PE", "mean"),
        Std=("Residual", "std")
    )
    seg["CI90"] = (1.645 * seg["Std"]).round(0)

    print(f"\n{'Segment':<10} {'N':>5} {'MAE':>8} {'MAPE':>7} {'CI90':>10}")
    print("-" * 45)
    for s, r in seg.iterrows():
        print(f"{s:<10} {r.N:>5.0f} {r.MAE:>7,.0f} {r.MAPE:>6.1f}% ±{r.CI90:>8,.0f}")

    segment_ci = {str(k): float(v) for k, v in seg["CI90"].items()}
    residual_std = float(np.std(err["Residual"]))
    ci90_global = round(1.645 * residual_std)

    print(f"\nGlobal CI90: ±{ci90_global:,} SAR")

    # ============================================================
    #  Step 12 — Feature importance OR SHAP summary (for slides)
    # ============================================================
    fi = pd.Series(model.feature_importances_, index=FEATURES).sort_values(ascending=False)
    print("\n" + "=" * 60)
    print("FEATURE IMPORTANCE (Top 10) — for slides")
    print("=" * 60)
    print(fi.head(10))

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X_test_enc)

    shap_mean = pd.Series(np.mean(np.abs(shap_values), axis=0), index=FEATURES).sort_values(ascending=False)
    print("\n" + "=" * 60)
    print("SHAP SUMMARY (mean |SHAP| Top 10) — for slides")
    print("=" * 60)
    print(shap_mean.head(10))

    print(f"\nExample: Actual={err['Actual'].iloc[0]:,.0f}  Predicted={err['Pred'].iloc[0]:,.0f}")
    for f, v in sorted(zip(FEATURES, shap_values[0]), key=lambda x: abs(x[1]), reverse=True)[:5]:
        print(f"  {'+' if v > 0 else '-'} {f:<20} {v:>+10,.6f} (log impact)")

    # ============================================================
    #  Step 13 — Predict Function (for Flask)
    # ============================================================
    def predict_price(car: dict) -> dict:
        """
        Takes a dict with car info, returns predicted price + CI + SHAP top features.
        Required keys: Make,Type,Year,Origin,Color,Options,Engine_Size,Fuel_Type,Gear_Type,Mileage,Region
        """
        car = dict(car)

        # normalize categorical values like training
        for c in CAT_COLS:
            car[c] = str(car[c]).strip().title()

        car["Car_Age"] = CURRENT_YEAR - car["Year"]
        car["Mileage_Per_Year"] = car["Mileage"] / max(car["Car_Age"], 1)
        car["Make_Freq"] = make_freq_map.get(car["Make"], 0.0)
        car["Mileage"] = min(car["Mileage"], mileage_cap)

        row = pd.DataFrame([car])[FEATURES]

        row_enc = row.copy()
        row_enc[CAT_COLS] = encoder.transform(row[CAT_COLS])

        log_price = float(model.predict(row_enc)[0])
        price = float(np.expm1(log_price))
        price = max(0.0, price)

        if price < 30000:
            seg_key = "<30K"
        elif price < 60000:
            seg_key = "30-60K"
        elif price < 100000:
            seg_key = "60-100K"
        elif price < 200000:
            seg_key = "100-200K"
        else:
            seg_key = "200K+"

        margin = segment_ci.get(seg_key, ci90_global)

        sv = explainer.shap_values(row_enc)[0]
        explanation = sorted(
            [{"feature": f, "impact_log": float(v), "direction": "+" if v >= 0 else "-"}
             for f, v in zip(FEATURES, sv)],
            key=lambda x: abs(x["impact_log"]),
            reverse=True
        )[:5]

        return {
            "price": round(price),
            "ci_lower": round(max(0, price - margin)),
            "ci_upper": round(price + margin),
            "segment": seg_key,
            "shap_top": explanation
        }

    # ============================================================
    #  Step 14 — Save Everything
    # ============================================================
    joblib.dump(model, MODEL_PATH)
    joblib.dump(encoder, ENCODER_PATH)

    bundle = {
        "features": FEATURES,
        "cat_cols": CAT_COLS,
        "num_cols": NUM_COLS,
        "mileage_cap": mileage_cap,
        "make_freq_map": make_freq_map,
        "global_ci90": ci90_global,
        "segment_ci90": segment_ci,
        "categories": {c: sorted(df[c].unique().tolist()) for c in CAT_COLS},
        "year_range": [int(df["Year"].min()), int(df["Year"].max())],
        "engine_sizes": sorted(df["Engine_Size"].unique().tolist()),
        "type_by_make": {m: sorted(df[df["Make"] == m]["Type"].unique().tolist())
                         for m in df["Make"].unique()},
        "current_year_used": CURRENT_YEAR,
        "target_transform": "log1p"
    }

    with open(BUNDLE_PATH, "w", encoding="utf-8") as f:
        json.dump(bundle, f, ensure_ascii=False, indent=2)

    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "model": "LightGBM (tuned) — trained on log(price)",
            "MAE": round(float(mae), 2),
            "RMSE": round(float(rmse), 2),
            "R2": round(float(r2), 4),
            "MAPE": round(float(mape_val), 2),
            "CV_R2": round(float(cv_r2.mean()), 4),
            "rows": int(len(df)),
            "features": FEATURES,
            "best_params": search.best_params_,
            "comparison": {
                n: {
                    "R2": round(float(r_["R2"]), 4),
                    "MAE": round(float(r_["MAE"]), 2),
                    "MAPE": round(float(r_["MAPE"]), 2)
                }
                for n, r_ in results.items()
            }
        }, f, indent=2)

    print("\nFiles saved into 'model/' folder:")
    print(f"  - {MODEL_PATH}   (trained LightGBM)")
    print(f"  - {ENCODER_PATH} (OrdinalEncoder)")
    print(f"  - {BUNDLE_PATH}  (config + dropdowns + CI)")
    print(f"  - {METRICS_PATH} (results + comparison + params)")
    print("\nDone!")


if __name__ == "__main__":
    main()