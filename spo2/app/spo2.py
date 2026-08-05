"""SpO2 classification logic — WHO/ESC 2022 thresholds."""

THRESHOLDS = {
    "normal": {"min": 95, "max": 100, "label": "NORMAL", "tier": 0, "severity": "green"},
    "borderline": {"min": 92, "max": 94, "label": "BORDERLINE", "tier": 1, "severity": "yellow"},
    "hypoxemia": {"min": 88, "max": 91, "label": "HYPOXEMIA", "tier": 2, "severity": "orange"},
    "severe_hypoxemia": {"min": 0, "max": 87, "label": "SEVERE_HYPOXEMIA", "tier": 3, "severity": "red"},
}

RECOMMENDATIONS = {
    0: "No action required.",
    1: "Monitor patient. Reassess in 15 minutes.",
    2: "Escalate to clinical staff. Consider oxygen therapy.",
    3: "Immediate intervention required. Notify physician.",
}


def classify(spo2: float) -> tuple[int, str, str]:
    """Return (tier, label, severity) for a given SpO2 value."""
    if spo2 >= 95:
        return 0, "NORMAL", "green"
    if spo2 >= 92:
        return 1, "BORDERLINE", "yellow"
    if spo2 >= 88:
        return 2, "HYPOXEMIA", "orange"
    return 3, "SEVERE_HYPOXEMIA", "red"
