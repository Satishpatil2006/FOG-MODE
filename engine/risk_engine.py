def calculate_connection_slack(
    connecting_train_departure,
    estimated_arrival,
    transfer_time
):
    """
    Calculate the remaining time available for a train connection.

    All inputs are in minutes from the current time.
    """

    slack = (
        connecting_train_departure
        - estimated_arrival
        - transfer_time
    )

    return slack


def assess_connection_risk(slack):

    if slack <= 0:
        return "CRITICAL"

    elif slack <= 5:
        return "AT_RISK"

    else:
        return "SAFE"


if __name__ == "__main__":

    # Example journey
    connecting_train_departure = 45
    estimated_arrival = 30
    transfer_time = 8

    slack = calculate_connection_slack(
        connecting_train_departure,
        estimated_arrival,
        transfer_time
    )

    risk = assess_connection_risk(slack)

    print("===== FOG MODE =====")
    print(f"Connection Slack: {slack} minutes")
    print(f"Connection Risk: {risk}")