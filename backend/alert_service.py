from engine.alert_engine import AlertManager

from backend.database import (
    get_alert_state,
    update_alert_state,
    create_alert
)


# =====================================================
# ALERT CONFIGURATION
# =====================================================

ALERT_MESSAGES = {

    "WARNING": {
        "risk_level": "AT_RISK",
        "notification_type": "WARNING",
        "message": (
            "Your connecting train is at risk. "
            "Please check alternative connections."
        )
    },

    "CRITICAL ALERT": {
        "risk_level": "CRITICAL",
        "notification_type": "CRITICAL",
        "message": (
            "Critical connection alert! "
            "Your connecting train may be missed. "
            "Check alternative services immediately."
        )
    },

    "CONNECTION RECOVERED": {
        "risk_level": "SAFE",
        "notification_type": "RECOVERY",
        "message": (
            "Your connection risk has recovered. "
            "Your journey is currently safe."
        )
    }

}


# =====================================================
# PERSISTENT ALERT SERVICE
# =====================================================

def evaluate_persistent_alert(journey_id, risk):
    """
    Evaluate passenger connection risk and persist
    alert state and notification history in SQLite.

    Risk values:
        SAFE
        AT_RISK
        CRITICAL
    """

    # -------------------------------------------------
    # STEP 1: RETRIEVE PREVIOUS ALERT STATE
    # -------------------------------------------------

    previous_state = get_alert_state(journey_id)

    if previous_state is None:

        raise ValueError(
            "Journey not found. Cannot evaluate alerts."
        )

    # -------------------------------------------------
    # STEP 2: RESTORE ALERT MANAGER STATE
    # -------------------------------------------------

    manager = AlertManager()

    manager.state = previous_state["current_state"]

    manager.warning_count = previous_state["warning_count"]

    # -------------------------------------------------
    # STEP 3: EVALUATE CURRENT RISK
    # -------------------------------------------------

    result = manager.evaluate(risk)

    notification = result["notification"]

    # -------------------------------------------------
    # STEP 4: SAVE NOTIFICATION IF REQUIRED
    # -------------------------------------------------

    alert_result = None

    if notification:

        alert_details = ALERT_MESSAGES.get(notification)

        if alert_details is None:

            raise ValueError(
                f"Unsupported notification: {notification}"
            )

        # The previous state timestamp helps make
        # concurrent/repeated processing idempotent
        # for the same state transition.

        dedupe_key = (
            f"{journey_id}:"
            f"{previous_state['updated_at']}:"
            f"{notification}"
        )

        alert_result = create_alert(

            journey_id=journey_id,

            risk_level=alert_details["risk_level"],

            notification_type=(
                alert_details["notification_type"]
            ),

            message=alert_details["message"],

            dedupe_key=dedupe_key

        )

    # -------------------------------------------------
    # STEP 5: SAVE NEW ALERT STATE
    # -------------------------------------------------

    saved_state = update_alert_state(

        journey_id=journey_id,

        current_state=result["state"],

        warning_count=result["warning_count"]

    )

    # -------------------------------------------------
    # STEP 6: RETURN RESULT
    # -------------------------------------------------

    return {

        "journey_id": journey_id,

        "risk": risk,

        "alert_state": saved_state["current_state"],

        "warning_count": saved_state["warning_count"],

        "notification": notification,

        "alert_created": (
            alert_result["created"]
            if alert_result
            else False
        ),

        "alert": (
            alert_result["alert"]
            if alert_result
            else None
        )

    }