import traceback, sys, os

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"   # silence TF noise

try:
    from ml.isolation_forest_model import train_isolation_forest, save_isolation_forest
    from ml.autoencoder_model      import train_autoencoder, save_autoencoder
    import numpy as np, joblib, os as _os
    from sklearn.preprocessing import MinMaxScaler

    MODEL_DIR = os.path.join("ml", "saved_models")
    os.makedirs(MODEL_DIR, exist_ok=True)

    np.random.seed(42)
    n = 2000
    X = np.column_stack([
        np.random.uniform(60, 100, n),
        np.random.uniform(95, 100, n),
        np.random.uniform(36.1, 37.5, n),
        np.random.uniform(110, 130, n),
    ])
    scaler = MinMaxScaler()
    X_s = scaler.fit_transform(X)
    joblib.dump(scaler, os.path.join(MODEL_DIR, "scaler.pkl"))
    print("Scaler OK")

    iso = train_isolation_forest(X_s, contamination=0.05)
    save_isolation_forest(iso, MODEL_DIR)
    print("Isolation Forest OK")

    ae = train_autoencoder(X_s, n_features=4, epochs=20, batch_size=64)
    save_autoencoder(ae, MODEL_DIR)
    print("Autoencoder OK")

    print("\n=== All models trained and saved successfully ===")

except Exception:
    traceback.print_exc()
    sys.exit(1)
