class AlertManager:

    def __init__(self):
        self.state = "MONITORING"
        self.warning_count = 0

    def evaluate(self, risk):

        notification = None

        # SAFE: Connection is stable
        if risk == "SAFE":

            if self.state != "MONITORING":
                notification = "CONNECTION RECOVERED"

            self.warning_count = 0
            self.state = "MONITORING"

        # AT_RISK: Confirm risk with consecutive updates
        elif risk == "AT_RISK":

            if self.state == "CRITICAL":
                return {
                    "state": self.state,
                    "notification": None,
                    "warning_count": self.warning_count
                }

            self.warning_count += 1

            if self.warning_count >= 2 and self.state == "MONITORING":

                self.state = "AT_RISK"
                notification = "WARNING"

        # CRITICAL: Immediate alert
        elif risk == "CRITICAL":

            self.warning_count = 0

            if self.state != "CRITICAL":

                self.state = "CRITICAL"
                notification = "CRITICAL ALERT"

        else:
            raise ValueError(f"Unknown risk level: {risk}")

        return {
            "state": self.state,
            "notification": notification,
            "warning_count": self.warning_count
        }