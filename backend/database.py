import os
import sqlite3
import uuid

from pathlib import Path
from datetime import datetime, timezone


# =====================================================
# DATABASE CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(os.getenv("FOG_MODE_DB_PATH", str(BASE_DIR / "data" / "fog_mode.db")))


# =====================================================
# CONSTANTS
# =====================================================

ALLOWED_FIELDS = {
    "first_train_number",
    "first_train_name",
    "origin_station",
    "interchange_station",
    "destination_station",
    "scheduled_arrival_at",
    "connecting_train_number",
    "connecting_train_name",
    "connecting_departure_at",
    "transfer_time_minutes",
}

ALLOWED_ALERT_STATES = {
    "MONITORING",
    "AT_RISK",
    "CRITICAL",
}

ALLOWED_RISK_LEVELS = {
    "SAFE",
    "AT_RISK",
    "CRITICAL",
}

ALLOWED_NOTIFICATION_TYPES = {
    "WARNING",
    "CRITICAL",
    "RECOVERY",
}

ALLOWED_DELIVERY_STATUSES = {
    "PENDING",
    "SENT",
    "FAILED",
}


def current_timestamp():
    """Return the current UTC timestamp."""

    return datetime.now(timezone.utc).isoformat()


# =====================================================
# DATABASE CONNECTION
# =====================================================

def get_connection():
    """
    Create a SQLite connection.

    Foreign key support ensures that deleting a journey
    also deletes its associated alert records.
    """

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    connection.execute("PRAGMA busy_timeout = 10000")

    return connection


# =====================================================
# DATABASE INITIALIZATION
# =====================================================

def init_db():
    """
    Create all FOG MODE database tables.

    Existing journey records are preserved.
    """

    connection = get_connection()

    try:

        # ---------------------------------------------
        # TABLE 1: PASSENGER JOURNEYS
        # ---------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS journeys (

                id TEXT PRIMARY KEY,

                first_train_number TEXT NOT NULL,

                first_train_name TEXT NOT NULL,

                origin_station TEXT NOT NULL,

                interchange_station TEXT NOT NULL,

                destination_station TEXT NOT NULL,

                scheduled_arrival_at TEXT NOT NULL,

                connecting_train_number TEXT NOT NULL,

                connecting_train_name TEXT NOT NULL,

                connecting_departure_at TEXT NOT NULL,

                transfer_time_minutes INTEGER NOT NULL
                    CHECK (transfer_time_minutes >= 0),

                status TEXT NOT NULL DEFAULT 'ACTIVE',

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL
            )
        """)

        # ---------------------------------------------
        # TABLE 2: JOURNEY ALERT STATES
        # ---------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS journey_alert_states (

                journey_id TEXT PRIMARY KEY,

                current_state TEXT NOT NULL
                    DEFAULT 'MONITORING'
                    CHECK (
                        current_state IN (
                            'MONITORING',
                            'AT_RISK',
                            'CRITICAL'
                        )
                    ),

                warning_count INTEGER NOT NULL
                    DEFAULT 0
                    CHECK (warning_count >= 0),

                updated_at TEXT NOT NULL,

                FOREIGN KEY (journey_id)
                    REFERENCES journeys(id)
                    ON DELETE CASCADE

            )
        """)

        # ---------------------------------------------
        # TABLE 3: JOURNEY ALERT HISTORY
        # ---------------------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS journey_alerts (

                alert_id TEXT PRIMARY KEY,

                journey_id TEXT NOT NULL,

                risk_level TEXT NOT NULL
                    CHECK (
                        risk_level IN (
                            'SAFE',
                            'AT_RISK',
                            'CRITICAL'
                        )
                    ),

                notification_type TEXT NOT NULL
                    CHECK (
                        notification_type IN (
                            'WARNING',
                            'CRITICAL',
                            'RECOVERY'
                        )
                    ),

                message TEXT NOT NULL,

                created_at TEXT NOT NULL,

                delivery_status TEXT NOT NULL
                    DEFAULT 'PENDING'
                    CHECK (
                        delivery_status IN (
                            'PENDING',
                            'SENT',
                            'FAILED'
                        )
                    ),

                dedupe_key TEXT UNIQUE,

                FOREIGN KEY (journey_id)
                    REFERENCES journeys(id)
                    ON DELETE CASCADE

            )
        """)

        # ---------------------------------------------
        # DATABASE INDEXES
        # ---------------------------------------------

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_journeys_status
            ON journeys(status)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_alerts_journey_id
            ON journey_alerts(journey_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_alerts_created_at
            ON journey_alerts(created_at)
        """)

        connection.commit()

    finally:

        connection.close()


# =====================================================
# JOURNEY MANAGEMENT
# =====================================================


# -----------------------------------------------------
# CREATE JOURNEY
# -----------------------------------------------------

def create_journey(data):
    """Save a new passenger journey."""

    journey_id = str(uuid.uuid4())

    timestamp = current_timestamp()

    journey = {
        "id": journey_id,
        **data,
        "status": "ACTIVE",
        "created_at": timestamp,
        "updated_at": timestamp,
    }

    connection = get_connection()

    try:

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO journeys (

                id,
                first_train_number,
                first_train_name,
                origin_station,
                interchange_station,
                destination_station,
                scheduled_arrival_at,
                connecting_train_number,
                connecting_train_name,
                connecting_departure_at,
                transfer_time_minutes,
                status,
                created_at,
                updated_at

            )

            VALUES (

                :id,
                :first_train_number,
                :first_train_name,
                :origin_station,
                :interchange_station,
                :destination_station,
                :scheduled_arrival_at,
                :connecting_train_number,
                :connecting_train_name,
                :connecting_departure_at,
                :transfer_time_minutes,
                :status,
                :created_at,
                :updated_at

            )
        """, journey)

        # Initialize the alert state for this journey.

        cursor.execute("""
            INSERT INTO journey_alert_states (
                journey_id,
                current_state,
                warning_count,
                updated_at
            )
            VALUES (?, 'MONITORING', 0, ?)
        """, (
            journey_id,
            timestamp
        ))

        connection.commit()

        return journey

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# -----------------------------------------------------
# GET INDIVIDUAL JOURNEY
# -----------------------------------------------------

def get_journey(journey_id):
    """Retrieve one journey by ID."""

    connection = get_connection()

    try:

        cursor = connection.execute(
            """
            SELECT *
            FROM journeys
            WHERE id = ?
            """,
            (journey_id,)
        )

        result = cursor.fetchone()

        return dict(result) if result else None

    finally:

        connection.close()


# -----------------------------------------------------
# GET ALL JOURNEYS
# -----------------------------------------------------

def get_all_journeys(limit=100, offset=0):
    """Retrieve journeys with pagination."""

    connection = get_connection()

    try:

        cursor = connection.execute("""
            SELECT *
            FROM journeys
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """, (
            limit,
            offset
        ))

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------------------
# UPDATE JOURNEY
# -----------------------------------------------------

def update_journey(journey_id, data):
    """Update an existing passenger journey."""

    if not data:

        return get_journey(journey_id)

    invalid_fields = (
        set(data.keys()) - ALLOWED_FIELDS
    )

    if invalid_fields:

        raise ValueError(
            f"Invalid update fields: {invalid_fields}"
        )

    timestamp = current_timestamp()

    update_values = {
        **data,
        "updated_at": timestamp,
        "id": journey_id,
    }

    set_clause = ", ".join(
        f"{field} = :{field}"
        for field in data
    )

    set_clause += ", updated_at = :updated_at"

    connection = get_connection()

    try:

        cursor = connection.execute(
            f"""
            UPDATE journeys

            SET {set_clause}

            WHERE id = :id
            """,
            update_values
        )

        connection.commit()

        if cursor.rowcount == 0:

            return None

        return get_journey(journey_id)

    finally:

        connection.close()


# -----------------------------------------------------
# DELETE JOURNEY
# -----------------------------------------------------

def delete_journey(journey_id):
    """
    Delete a passenger journey.

    Associated alert state and alert history are
    automatically deleted through ON DELETE CASCADE.
    """

    connection = get_connection()

    try:

        cursor = connection.execute(
            """
            DELETE FROM journeys
            WHERE id = ?
            """,
            (journey_id,)
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:

        connection.close()


# =====================================================
# ALERT STATE MANAGEMENT
# =====================================================


# -----------------------------------------------------
# GET ALERT STATE
# -----------------------------------------------------

def get_alert_state(journey_id):
    """
    Retrieve the latest alert state.

    If a journey exists but has no alert state,
    initialize it with MONITORING.
    """

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # Verify that the journey exists.

        journey = cursor.execute(
            """
            SELECT id
            FROM journeys
            WHERE id = ?
            """,
            (journey_id,)
        ).fetchone()

        if journey is None:

            return None

        timestamp = current_timestamp()

        cursor.execute("""
            INSERT OR IGNORE INTO journey_alert_states (
                journey_id,
                current_state,
                warning_count,
                updated_at
            )
            VALUES (?, 'MONITORING', 0, ?)
        """, (
            journey_id,
            timestamp
        ))

        connection.commit()

        result = cursor.execute(
            """
            SELECT *
            FROM journey_alert_states
            WHERE journey_id = ?
            """,
            (journey_id,)
        ).fetchone()

        return dict(result) if result else None

    finally:

        connection.close()


# -----------------------------------------------------
# UPDATE ALERT STATE
# -----------------------------------------------------

def update_alert_state(
    journey_id,
    current_state,
    warning_count
):
    """
    Save the current alert state for a journey.
    """

    if current_state not in ALLOWED_ALERT_STATES:

        raise ValueError(
            f"Invalid alert state: {current_state}"
        )

    if (
        not isinstance(warning_count, int)
        or isinstance(warning_count, bool)
        or warning_count < 0
    ):

        raise ValueError(
            "Warning count must be a non-negative integer"
        )

    timestamp = current_timestamp()

    connection = get_connection()

    try:

        connection.execute("""
            INSERT INTO journey_alert_states (

                journey_id,
                current_state,
                warning_count,
                updated_at

            )

            VALUES (?, ?, ?, ?)

            ON CONFLICT(journey_id)

            DO UPDATE SET

                current_state = excluded.current_state,

                warning_count = excluded.warning_count,

                updated_at = excluded.updated_at

        """, (
            journey_id,
            current_state,
            warning_count,
            timestamp
        ))

        connection.commit()

        return get_alert_state(journey_id)

    finally:

        connection.close()


# =====================================================
# ALERT HISTORY MANAGEMENT
# =====================================================


# -----------------------------------------------------
# CREATE ALERT
# -----------------------------------------------------

def create_alert(
    journey_id,
    risk_level,
    notification_type,
    message,
    dedupe_key=None
):
    """
    Save an alert in the database.

    dedupe_key prevents the same alert event from
    being inserted multiple times.

    Returns:
        alert: saved alert record
        created: True if inserted, False if duplicated
    """

    if risk_level not in ALLOWED_RISK_LEVELS:

        raise ValueError(
            f"Invalid risk level: {risk_level}"
        )

    if (
        notification_type
        not in ALLOWED_NOTIFICATION_TYPES
    ):

        raise ValueError(
            f"Invalid notification type: {notification_type}"
        )

    if not isinstance(message, str) or not message.strip():

        raise ValueError(
            "Alert message cannot be empty"
        )

    alert_id = str(uuid.uuid4())

    timestamp = current_timestamp()

    connection = get_connection()

    try:

        cursor = connection.execute("""
            INSERT INTO journey_alerts (

                alert_id,
                journey_id,
                risk_level,
                notification_type,
                message,
                created_at,
                delivery_status,
                dedupe_key

            )

            VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?)

            ON CONFLICT(dedupe_key) DO NOTHING

        """, (
            alert_id,
            journey_id,
            risk_level,
            notification_type,
            message,
            timestamp,
            dedupe_key
        ))

        created = cursor.rowcount > 0

        if created:

            saved_alert_id = alert_id

        elif dedupe_key is not None:

            existing = connection.execute(
                """
                SELECT alert_id
                FROM journey_alerts
                WHERE dedupe_key = ?
                """,
                (dedupe_key,)
            ).fetchone()

            saved_alert_id = (
                existing["alert_id"]
                if existing
                else None
            )

        else:

            saved_alert_id = None

        connection.commit()

        if saved_alert_id is None:

            return {
                "alert": None,
                "created": False
            }

        saved_alert = connection.execute(
            """
            SELECT *
            FROM journey_alerts
            WHERE alert_id = ?
            """,
            (saved_alert_id,)
        ).fetchone()

        return {
            "alert": (
                dict(saved_alert)
                if saved_alert
                else None
            ),
            "created": created
        }

    finally:

        connection.close()


# -----------------------------------------------------
# GET JOURNEY ALERT HISTORY
# -----------------------------------------------------

def get_journey_alerts(
    journey_id,
    limit=100,
    offset=0
):
    """Retrieve alert history for a particular journey."""

    connection = get_connection()

    try:

        cursor = connection.execute("""
            SELECT *
            FROM journey_alerts

            WHERE journey_id = ?

            ORDER BY created_at DESC

            LIMIT ? OFFSET ?

        """, (
            journey_id,
            limit,
            offset
        ))

        return [
            dict(row)
            for row in cursor.fetchall()
        ]

    finally:

        connection.close()


# -----------------------------------------------------
# UPDATE ALERT DELIVERY STATUS
# -----------------------------------------------------

def update_alert_delivery_status(
    alert_id,
    delivery_status
):
    """
    Update notification delivery status.

    Supported statuses:
    PENDING, SENT, FAILED
    """

    if (
        delivery_status
        not in ALLOWED_DELIVERY_STATUSES
    ):

        raise ValueError(
            f"Invalid delivery status: {delivery_status}"
        )

    connection = get_connection()

    try:

        cursor = connection.execute("""
            UPDATE journey_alerts

            SET delivery_status = ?

            WHERE alert_id = ?

        """, (
            delivery_status,
            alert_id
        ))

        connection.commit()

        return cursor.rowcount > 0

    finally:

        connection.close()