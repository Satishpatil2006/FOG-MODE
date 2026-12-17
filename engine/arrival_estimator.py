def estimate_arrival(scheduled_arrival, delay_minutes, data_age_seconds):

    estimated_arrival = scheduled_arrival + delay_minutes

    # Determine uncertainty based on update age
    if data_age_seconds <= 60:
        uncertainty_buffer = 0
        confidence = "HIGH"

    elif data_age_seconds <= 120:
        uncertainty_buffer = 2
        confidence = "MEDIUM"

    elif data_age_seconds <= 300:
        uncertainty_buffer = 5
        confidence = "LOW"

    else:
        uncertainty_buffer = 10
        confidence = "VERY LOW"

    conservative_arrival = (
        estimated_arrival + uncertainty_buffer
    )

    is_stale = data_age_seconds > 120

    return {
        "estimated_arrival": estimated_arrival,
        "uncertainty_buffer": uncertainty_buffer,
        "conservative_arrival": conservative_arrival,
        "confidence": confidence,
        "is_stale": is_stale
    }