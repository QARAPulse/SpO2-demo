import os
from datetime import datetime, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

db_uri = "postgresql://{user}:{pwd}@{host}:{port}/{db}".format(
    user=os.environ.get("POSTGRES_USER", "qapsule"),
    pwd=os.environ.get("POSTGRES_PASSWORD", "qapsule_dev"),
    host=os.environ.get("POSTGRES_HOST", "postgres"),
    port=os.environ.get("POSTGRES_PORT", "5432"),
    db=os.environ.get("POSTGRES_DB", "qapsule"),
)
app.config["SQLALCHEMY_DATABASE_URI"] = db_uri + "?options=-c%20search_path%3Ddomain"

THRESHOLDS = {
    "normal": {"min": 95, "label": "NORMAL", "tier": 0, "severity": "green"},
    "mild": {"min": 90, "max": 94, "label": "MILD_HYPOXEMIA", "tier": 1, "severity": "yellow"},
    "moderate": {"min": 85, "max": 89, "label": "MODERATE_HYPOXEMIA", "tier": 2, "severity": "orange"},
    "severe": {"max": 84, "label": "SEVERE_HYPOXEMIA", "tier": 3, "severity": "red"},
}

RECOMMENDATIONS = {
    0: "SpO2 within normal range. No action needed.",
    1: "Monitor patient. Reassess in 15 minutes.",
    2: "Clinical review required. Consider supplemental oxygen.",
    3: "Immediate intervention required. Critical hypoxemia.",
}


def classify_spo2(value):
    if value >= 95:
        return 0, "NORMAL", "green"
    if value >= 90:
        return 1, "MILD_HYPOXEMIA", "yellow"
    if value >= 85:
        return 2, "MODERATE_HYPOXEMIA", "orange"
    return 3, "SEVERE_HYPOXEMIA", "red"


@app.route("/api/v1/spo2/evaluate", methods=["POST"])
def evaluate_spo2():
    data = request.get_json(force=True)
    spo2 = data.get("spo2")
    if spo2 is None:
        return jsonify({"error": "spo2 value required"}), 400

    spo2 = float(spo2)
    tier, label, severity = classify_spo2(spo2)

    return jsonify({
        "patient_id": data.get("patient_id", ""),
        "spo2": spo2,
        "alert_tier": tier,
        "alert_label": label,
        "severity": severity,
        "recommendation": RECOMMENDATIONS[tier],
        "thresholds_applied": "WHO/ESC 2022",
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/api/v1/spo2/thresholds", methods=["GET"])
def get_thresholds():
    return jsonify({
        "thresholds": THRESHOLDS,
        "source": "WHO/ESC 2022",
    })


@app.route("/api/v1/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "spo2-alert-demo"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
