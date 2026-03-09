import os
import sys
import logging
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv
_env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
load_dotenv(_env_path, override=True)

from flask import Flask, render_template
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.api_routes  import api_bp
from database.db_config  import get_db_connection, init_schema


def configure_logging(app: Flask) -> None:
    """Set up rotating-file + console logging."""
    log_dir  = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(log_dir, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s [%(name)s] %(levelname)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "app.log"),
        maxBytes=5 * 1024 * 1024,   # 5 MB
        backupCount=5,
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.INFO)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.setLevel(logging.DEBUG)

    app.logger.addHandler(file_handler)
    app.logger.addHandler(stream_handler)
    app.logger.setLevel(logging.DEBUG)



def create_app() -> Flask:
    """
    Build, configure, and return the Flask application instance.
    """
    template_dir = os.path.join(os.path.dirname(__file__), "..", "dashboard", "templates")
    static_dir   = os.path.join(os.path.dirname(__file__), "..", "dashboard", "static")

    app = Flask(
        __name__,
        template_folder=os.path.abspath(template_dir),
        static_folder=os.path.abspath(static_dir),
    )


    CORS(app, resources={r"/api/*": {"origins": "*"}})


    configure_logging(app)


    try:
        conn = get_db_connection()
        try:
            init_schema(conn)
            app.logger.info("Database schema verified / initialised.")
        except Exception as exc:
            app.logger.warning("Schema init skipped (may already exist): %s", exc)
            conn.rollback()
        app.config["DB_CONN"] = conn
    except Exception as exc:
        app.logger.error("Could not connect to PostgreSQL: %s", exc)
        app.logger.error("API endpoints that require the DB will fail until the DB is available.")
        app.config["DB_CONN"] = None

    # ── ML Detector (optional – loads lazily on first /api/ingest call) ───────
    try:
        from ml.anomaly_detection import AnomalyDetector
        model_dir = os.path.join(os.path.dirname(__file__), "..", "ml", "saved_models")
        detector  = AnomalyDetector(model_dir=model_dir)
        if os.path.exists(os.path.join(model_dir, "isolation_forest.pkl")):
            detector.load_or_train()
            app.config["DETECTOR"] = detector
            app.logger.info("ML models loaded successfully.")
        else:
            app.logger.warning("Saved models not found – run `python ml/train_model.py` first.")
            app.config["DETECTOR"] = None
    except Exception as exc:
        app.logger.warning("ML models could not be loaded: %s", exc)
        app.config["DETECTOR"] = None


    app.register_blueprint(api_bp)


    @app.route("/")
    @app.route("/dashboard")
    def dashboard():
        return render_template("index.html")


    @app.route("/health")
    def health():
        from flask import jsonify
        db_ok = app.config.get("DB_CONN") is not None
        ml_ok = app.config.get("DETECTOR") is not None
        return jsonify({"status": "ok", "db": db_ok, "ml": ml_ok}), 200

    app.logger.info("Flask app created – routes registered.")
    return app


if __name__ == "__main__":
    flask_app = create_app()
    flask_app.run(
        host=os.getenv("FLASK_HOST", "0.0.0.0"),
        port=int(os.getenv("FLASK_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "true").lower() == "true",
        use_reloader=False,    # prevents double DB connection in debug mode
    )
