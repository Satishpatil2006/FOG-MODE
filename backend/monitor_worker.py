"""Local scheduled worker that runs FOG MODE monitoring without AWS."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time

from backend.monitoring_service import run_monitoring_cycle
from backend.local_notification_service import LocalNotificationService


def main() -> None:
    parser = argparse.ArgumentParser(description="FOG MODE local journey monitor")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    parser.add_argument("--scenario", choices=["normal", "moderate_delay", "heavy_delay", "unstable_feed"], default="unstable_feed")
    parser.add_argument("--interval", type=int, default=int(os.getenv("FOG_MODE_MONITOR_INTERVAL_SECONDS", "300")))
    parser.add_argument("--max-journeys", type=int, default=500)
    args = parser.parse_args()

    if args.interval < 10:
        parser.error("--interval must be at least 10 seconds")

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("fog_mode.monitor_worker")

    logger.info("FOG MODE local monitor started; interval=%ss scenario=%s", args.interval, args.scenario)
    notifications = LocalNotificationService()
    while True:
        try:
            report = run_monitoring_cycle(
                scenario=args.scenario,
                max_journeys=args.max_journeys,
                notification_publisher=notifications.publish_alert,
            )
            print(json.dumps(report, indent=2, default=str), flush=True)
        except KeyboardInterrupt:
            logger.info("Stopping FOG MODE monitor")
            break
        except Exception:
            logger.exception("Monitoring cycle failed")
            if args.once:
                raise

        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
