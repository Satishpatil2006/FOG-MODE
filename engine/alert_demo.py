from engine.alert_engine import AlertManager


manager = AlertManager()

# Simulated incoming risk updates
risk_updates = [
    "SAFE",
    "AT_RISK",
    "AT_RISK",
    "AT_RISK",
    "SAFE",
    "AT_RISK",
    "CRITICAL",
    "CRITICAL",
    "SAFE"
]

print("\n===== FOG MODE ALERT SYSTEM =====")

for index, risk in enumerate(risk_updates, start=1):

    result = manager.evaluate(risk)

    print(f"\nUpdate {index}")
    print("Detected Risk:", risk)
    print("Current State:", result["state"])
    print("Warning Count:", result["warning_count"])

    if result["notification"]:
        print("NOTIFICATION:", result["notification"])

    else:
        print("NOTIFICATION: None")

print("\n===== DEMONSTRATION COMPLETE =====")