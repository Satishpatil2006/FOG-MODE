# FOG MODE — Hackathon Submission Material

## Short description
FOG MODE is a smart train-connection risk monitoring prototype. It lets passengers record a two-leg journey, estimates whether the first train's arrival leaves enough time for the transfer, classifies the connection risk, and maintains alert history. A local monitoring worker can re-evaluate saved journeys and create simulated passenger notifications.

## Problem
Passengers making a train-to-train connection may have limited time to respond when the first leg is delayed. They need a clear view of the remaining transfer time and an early indication that the onward connection may be at risk.

## Proposed solution
FOG MODE models the passenger's two-leg journey, estimates a conservative arrival time, calculates connection slack after the required transfer time, and presents a `SAFE`, `AT_RISK`, or `CRITICAL` state. Saved journeys can be re-analysed through a monitoring cycle, with alert transitions and a local notification record.

## Key capabilities
- Saved two-leg passenger journeys.
- Time-aware arrival and connection analysis.
- Risk classification and recommendations.
- Persistent alert state and alert history.
- Local monitoring worker and simulated notification outbox.
- Demonstration dashboard and API.

## Technology
Next.js, React, TypeScript, Tailwind CSS, Python, FastAPI, Pydantic, SQLite, and Pytest.

## Current implementation status
This submission package is a local prototype. Train status and delay scenarios are simulated. Alternative train records are fictional examples, not verified or route-matched services. Notifications are written to a local outbox and are not delivered to passengers. AWS service integrations are not present in this local build.

## Suggested 2-minute demo narration
**0:00–0:20 — Problem:** Explain the risk of missing a connecting train when the first train is delayed.

**0:20–0:40 — Create journey:** Show the dashboard and enter the first train, interchange, destination, scheduled arrival, onward departure, and required transfer time.

**0:40–1:05 — Analyse:** Run the analysis and explain estimated arrival, connection slack, and the resulting risk state.

**1:05–1:30 — Monitor:** Run a `heavy_delay` or `unstable_feed` monitoring cycle and show the risk summary and alert transition.

**1:30–1:50 — Notifications:** Show the local notification feed and clarify that it is a simulated outbox.

**1:50–2:00 — Close:** Summarise the value: earlier visibility into connection risk and a structured passenger alert workflow. State that live railway feeds and production notification/cloud integrations are future work.

## Screenshot checklist
- Dashboard home / journey list.
- Journey creation form with sample data.
- Journey analysis showing risk and slack.
- Monitoring run summary.
- Alert history / local notification feed.
