from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)

from engine.arrival_estimator import estimate_arrival
from engine.alert_engine import AlertManager


# TEST 1: Connection Slack
def test_connection_slack():
    slack = calculate_connection_slack(45, 30, 8)
    assert slack == 7


# TEST 2: Safe Connection
def test_safe_connection():
    assert assess_connection_risk(10) == "SAFE"


# TEST 3: At Risk Connection
def test_at_risk_connection():
    assert assess_connection_risk(3) == "AT_RISK"


# TEST 4: Critical Connection
def test_critical_connection():
    assert assess_connection_risk(-5) == "CRITICAL"


# TEST 5: Arrival Estimation
def test_arrival_estimation():
    result = estimate_arrival(30, 5, 30)

    assert result["estimated_arrival"] == 35
    assert result["confidence"] == "HIGH"


# TEST 6: Stale Data
def test_stale_data():
    result = estimate_arrival(30, 5, 180)

    assert result["is_stale"] is True
    assert result["uncertainty_buffer"] == 5


# TEST 7: Alert Debouncing
def test_alert_debouncing():
    manager = AlertManager()

    first = manager.evaluate("AT_RISK")
    second = manager.evaluate("AT_RISK")

    assert first["notification"] is None
    assert second["notification"] == "WARNING"


# TEST 8: Critical Alert
def test_critical_alert():
    manager = AlertManager()

    result = manager.evaluate("CRITICAL")

    assert result["state"] == "CRITICAL"
    assert result["notification"] == "CRITICAL ALERT"


# TEST 9: Recovery Notification
def test_recovery_notification():
    manager = AlertManager()

    manager.evaluate("CRITICAL")
    result = manager.evaluate("SAFE")

    assert result["state"] == "MONITORING"
    assert result["notification"] == "CONNECTION RECOVERED"