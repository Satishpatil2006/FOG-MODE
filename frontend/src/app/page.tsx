"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

const API = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

type Journey = {
  journey_id?: string;
  id?: string;
  first_train_number: string;
  first_train_name: string;
  origin_station: string;
  interchange_station: string;
  destination_station: string;
  scheduled_arrival_at: string;
  connecting_train_number: string;
  connecting_train_name: string;
  connecting_departure_at: string;
  transfer_time_minutes: number;
};

type Analysis = {
  connection_analysis?: {
    slack_minutes?: number;
    slack?: number;
    risk?: string;
  };
  arrival_analysis?: {
    estimated_arrival?: number;
    conservative_arrival?: number;
    confidence?: string;
    uncertainty_buffer?: number;
  };
  recommendation?: string;
  data_source?: string;
  alert_management?: {
    notification?: string | null;
    alert_state?: string;
  };
};

type Alert = {
  alert_id?: string;
  notification_type: string;
  message: string;
  created_at?: string;
  delivery_status?: string;
};

type JourneyListResponse = {
  journeys: Journey[];
};

type AlertListResponse = {
  alerts: Alert[];
};

type ApiErrorResponse = {
  detail?: string;
};

type JourneyForm = {
  first_train_number: string;
  first_train_name: string;
  origin_station: string;
  interchange_station: string;
  destination_station: string;
  scheduled_arrival_at: string;
  connecting_train_number: string;
  connecting_train_name: string;
  connecting_departure_at: string;
  transfer_time_minutes: string;
};

type MonitoringRun = {
  run_id: string;
  status: string;
  scenario: string;
  started_at: string;
  completed_at: string;
  total_journeys_fetched: number;
  journeys_analyzed: number;
  journeys_failed: number;
  risk_counts: {
    SAFE: number;
    AT_RISK: number;
    CRITICAL: number;
  };
  alert_notifications: {
    WARNING: number;
    "CRITICAL ALERT": number;
    RECOVERY: number;
  };
  results: {
    journey_id: string;
    risk: string;
    connection_status?: string;
    analysis?: Analysis;
    alternative_analysis?: {
      status?: string;
      recommendations?: unknown[];
      message?: string;
    };
    notification_delivery?: {
      status?: string;
      channel?: string;
    } | null;
  }[];
  errors: {
    journey_id: string;
    error: string;
  }[];
  simulation_notice: string;
};

type LocalNotification = {
  message_id: string;
  created_at: string;
  notification: string;
  journey_id: string;
  message: string;
  delivery_status: string;
  channel: string;
};

type NotificationResponse = {
  count: number;
  notifications: LocalNotification[];
  notice: string;
};

const INITIAL_FORM: JourneyForm = {
  first_train_number: "",
  first_train_name: "",
  origin_station: "",
  interchange_station: "",
  destination_station: "",
  scheduled_arrival_at: "",
  connecting_train_number: "",
  connecting_train_name: "",
  connecting_departure_at: "",
  transfer_time_minutes: "15",
};

function getId(journey: Journey): string {
  return journey.journey_id || journey.id || "";
}

function formatDate(value?: string): string {
  if (!value) return "Time unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Invalid date";
  }

  return date.toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });

  const data: unknown = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorData = data as ApiErrorResponse;
    throw new Error(errorData.detail || "Something went wrong");
  }

  return data as T;
}

export default function Home() {
  const [journeys, setJourneys] = useState<Journey[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedJourney, setSelectedJourney] = useState("");
  const [scenario, setScenario] = useState("normal");

  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);

  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const [monitoring, setMonitoring] = useState<MonitoringRun | null>(null);
  const [monitoringBusy, setMonitoringBusy] = useState(false);

  const [notifications, setNotifications] = useState<LocalNotification[]>([]);
  const [notificationNotice, setNotificationNotice] = useState("");

  const [form, setForm] = useState<JourneyForm>(INITIAL_FORM);

  // --------------------------------
  // LOAD JOURNEYS
  // --------------------------------

  const loadJourneys = useCallback(async () => {
    try {
      setError("");

      const data = await request<JourneyListResponse>("/journeys");

      const journeyList = data.journeys || [];

      setJourneys(journeyList);

      setSelectedJourney((current) => {
        if (
          current &&
          journeyList.some((journey) => getId(journey) === current)
        ) {
          return current;
        }

        return journeyList.length ? getId(journeyList[0]) : "";
      });
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Unable to load journeys"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  // --------------------------------
  // LOAD ALERTS
  // --------------------------------

  const loadAlerts = useCallback(async () => {
    if (!selectedJourney) {
      setAlerts([]);
      return;
    }

    try {
      const data = await request<AlertListResponse>(
        `/journeys/${selectedJourney}/alerts`
      );

      setAlerts(data.alerts || []);
    } catch {
      setAlerts([]);
    }
  }, [selectedJourney]);

  // --------------------------------
  // LOAD LOCAL NOTIFICATIONS
  // --------------------------------

  const loadNotifications = useCallback(async () => {
    try {
      const data = await request<NotificationResponse>(
        "/monitor/notifications?limit=50"
      );

      setNotifications(data.notifications || []);
      setNotificationNotice(data.notice || "");
    } catch (err: unknown) {
      setNotificationNotice(
        err instanceof Error
          ? err.message
          : "Unable to load notifications"
      );
    }
  }, []);

  // --------------------------------
  // INITIAL DATA LOADING
  // --------------------------------

  useEffect(() => {
    void loadJourneys();
    void loadNotifications();
  }, [loadJourneys, loadNotifications]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  // --------------------------------
  // CREATE JOURNEY
  // --------------------------------

  async function createJourney(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();

    try {
      setBusy(true);
      setMessage("");

      const payload = {
        ...form,
        scheduled_arrival_at: new Date(
          form.scheduled_arrival_at
        ).toISOString(),

        connecting_departure_at: new Date(
          form.connecting_departure_at
        ).toISOString(),

        transfer_time_minutes: Number(form.transfer_time_minutes),
      };

      const saved = await request<Journey>("/journeys", {
        method: "POST",
        body: JSON.stringify(payload),
      });

      setMessage("Journey created successfully!");
      setForm({ ...INITIAL_FORM });

      await loadJourneys();

      const id = getId(saved);

      if (id) {
        setSelectedJourney(id);
      }
    } catch (err: unknown) {
      setMessage(
        err instanceof Error ? err.message : "Unable to create journey"
      );
    } finally {
      setBusy(false);
    }
  }

  // --------------------------------
  // ANALYZE JOURNEY
  // --------------------------------

  async function analyzeJourney() {
    if (!selectedJourney) return;

    try {
      setBusy(true);
      setMessage("");
      setAnalysis(null);

      const data = await request<Analysis>(
        `/journeys/${selectedJourney}/analyze?scenario=${encodeURIComponent(
          scenario
        )}`,
        { method: "POST" }
      );

      setAnalysis(data);

      await loadAlerts();
      await loadJourneys();

      setMessage("Journey analysis completed.");
    } catch (err: unknown) {
      setMessage(
        err instanceof Error ? err.message : "Unable to analyze journey"
      );
    } finally {
      setBusy(false);
    }
  }

  // --------------------------------
  // AUTOMATIC MONITORING
  // --------------------------------

  async function runMonitoring() {
    try {
      setMonitoringBusy(true);
      setMessage("");

      const data = await request<MonitoringRun>(
        `/monitor/run?scenario=${encodeURIComponent(scenario)}`,
        { method: "POST" }
      );

      setMonitoring(data);

      await loadJourneys();
      await loadNotifications();

      // Refresh alerts for the currently selected journey.
      if (selectedJourney) {
        try {
          const alertData = await request<AlertListResponse>(
            `/journeys/${selectedJourney}/alerts`
          );

          setAlerts(alertData.alerts || []);
        } catch {
          setAlerts([]);
        }
      }

      setMessage(
        `Monitoring completed: ${data.journeys_analyzed} journeys analyzed.`
      );
    } catch (err: unknown) {
      setMessage(
        err instanceof Error
          ? err.message
          : "Unable to run automatic monitoring"
      );
    } finally {
      setMonitoringBusy(false);
    }
  }

  // --------------------------------
  // DELETE JOURNEY
  // --------------------------------

  async function deleteJourney(id: string) {
    if (!window.confirm("Delete this journey permanently?")) return;

    try {
      await request<unknown>(`/journeys/${id}`, {
        method: "DELETE",
      });

      if (selectedJourney === id) {
        setAnalysis(null);
        setAlerts([]);
      }

      setMessage("Journey deleted successfully.");

      await loadJourneys();
      await loadNotifications();
    } catch (err: unknown) {
      setMessage(
        err instanceof Error ? err.message : "Unable to delete journey"
      );
    }
  }

  // --------------------------------
  // RISK VALUES
  // --------------------------------

  const risk = analysis?.connection_analysis?.risk || "NOT ANALYZED";

  const slack =
    analysis?.connection_analysis?.slack_minutes ??
    analysis?.connection_analysis?.slack;

  return (
    <main className="dashboard">

      {/* SIDEBAR */}

      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">F</div>

          <div>
            <h2>FOG MODE</h2>
            <span>SMART TRANSIT SYSTEM</span>
          </div>
        </div>

        <nav>
          <a href="#overview" className="active">
            ▦ Overview
          </a>

          <a href="#monitoring">
            ◷ Automatic Monitoring
          </a>

          <a href="#journeys">
            ⇄ My Journeys
          </a>

          <a href="#analysis">
            ◉ Risk Monitor
          </a>

          <a href="#alerts">
            ♢ Alert Center
          </a>

          <a href="#notifications">
            ♧ Notifications
          </a>
        </nav>

        <div className="sidebar-bottom">
          <span className="status-dot"></span>
          API CONNECTION
          <strong>LOCAL BACKEND</strong>
        </div>
      </aside>

      {/* MAIN CONTENT */}

      <section className="main-content">

        {/* HEADER */}

        <header className="topbar">
          <div>
            <h1>Journey Intelligence Dashboard</h1>
            <p>
              Monitor train connections and passenger risks.
            </p>
          </div>

          <div className="simulation-badge">
            SIMULATION MODE
          </div>
        </header>

        {error && (
          <div className="error-box">
            Backend error: {error}
          </div>
        )}

        {message && (
          <div className="message-box">
            {message}
          </div>
        )}

        {/* OVERVIEW */}

        <section id="overview">
          <div className="section-heading">
            <div>
              <h2>Overview</h2>
              <p>Your journey monitoring summary.</p>
            </div>

            <button
              onClick={() => {
                void loadJourneys();
                void loadNotifications();
              }}
              className="secondary-btn"
            >
              ↻ Refresh
            </button>
          </div>

          <div className="stats-grid">

            <div className="stat-card">
              <span>TOTAL JOURNEYS</span>
              <h2>{journeys.length}</h2>
              <p>Saved passenger journeys</p>
            </div>

            <div className="stat-card">
              <span>CONNECTION RISK</span>
              <h2>{risk}</h2>
              <p>Latest analyzed connection</p>
            </div>

            <div className="stat-card">
              <span>CONNECTION SLACK</span>
              <h2>
                {slack !== undefined ? `${slack} min` : "--"}
              </h2>
              <p>Available transfer buffer</p>
            </div>

            <div className="stat-card">
              <span>ALERT HISTORY</span>
              <h2>{alerts.length}</h2>
              <p>Saved notifications</p>
            </div>

          </div>
        </section>

        {/* AUTOMATIC MONITORING */}

        <section id="monitoring" className="panel">

          <div className="section-heading">
            <div>
              <h2>Automatic Journey Monitoring</h2>
              <p>
                Run one monitoring cycle across all saved journeys.
              </p>
            </div>

            <span className="simulation-badge">
              LOCAL WORKER API
            </span>
          </div>

          <div className="monitoring-controls">

            <div>
              <label htmlFor="monitor-scenario">
                Monitoring scenario
              </label>

              <select
                id="monitor-scenario"
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
              >
                <option value="normal">Normal conditions</option>
                <option value="moderate_delay">Moderate delay</option>
                <option value="heavy_delay">Heavy delay</option>
                <option value="unstable_feed">Unstable data feed</option>
              </select>
            </div>

            <button
              className="primary-btn"
              disabled={monitoringBusy || journeys.length === 0}
              onClick={() => void runMonitoring()}
            >
              {monitoringBusy
                ? "Monitoring..."
                : "▶ Run Monitoring"}
            </button>

          </div>

          {journeys.length === 0 && !loading && (
            <div className="empty-state">
              Create a journey before starting monitoring.
            </div>
          )}

          {monitoring && (
            <div className="monitoring-results">

              <h3>Latest Monitoring Results</h3>

              <div className="monitoring-summary">

                <div className="stat-card">
                  <span>JOURNEYS FETCHED</span>
                  <h2>{monitoring.total_journeys_fetched}</h2>
                </div>

                <div className="stat-card">
                  <span>ANALYZED</span>
                  <h2>{monitoring.journeys_analyzed}</h2>
                </div>

                <div className="stat-card">
                  <span>FAILED</span>
                  <h2>{monitoring.journeys_failed}</h2>
                </div>

              </div>

              <h3>Risk Distribution</h3>

              <div className="monitoring-risk-grid">

                <div className="monitor-risk safe">
                  <span>SAFE</span>
                  <h2>{monitoring.risk_counts?.SAFE ?? 0}</h2>
                </div>

                <div className="monitor-risk at-risk">
                  <span>AT RISK</span>
                  <h2>{monitoring.risk_counts?.AT_RISK ?? 0}</h2>
                </div>

                <div className="monitor-risk critical">
                  <span>CRITICAL</span>
                  <h2>{monitoring.risk_counts?.CRITICAL ?? 0}</h2>
                </div>

              </div>

              <div className="monitoring-details">
                <p>
                  <strong>Run ID:</strong>{" "}
                  {monitoring.run_id}
                </p>

                <p>
                  <strong>Status:</strong>{" "}
                  {monitoring.status}
                </p>

                <p>
                  <strong>Scenario:</strong>{" "}
                  {monitoring.scenario}
                </p>

                <p>
                  <strong>Started:</strong>{" "}
                  {formatDate(monitoring.started_at)}
                </p>

                <p>
                  <strong>Completed:</strong>{" "}
                  {formatDate(monitoring.completed_at)}
                </p>
              </div>

              <h3>Journey Monitoring Details</h3>

              {monitoring.results?.length ? (
                monitoring.results.map((result, index) => (
                  <div
                    className="monitor-result-card"
                    key={`${result.journey_id}-${index}`}
                  >

                    <div className="section-heading">
                      <strong>
                        Journey {result.journey_id}
                      </strong>

                      <span
                        className={`risk-label ${
                          (result.risk || "").toLowerCase()
                        }`}
                      >
                        {result.risk || "UNKNOWN"}
                      </span>
                    </div>

                    <p>
                      <strong>Connection status:</strong>{" "}
                      {result.connection_status || "Unavailable"}
                    </p>

                    {result.analysis?.recommendation && (
                      <p>
                        <strong>Recommendation:</strong>{" "}
                        {result.analysis.recommendation}
                      </p>
                    )}

                    {result.notification_delivery && (
                      <p>
                        <strong>Notification delivery:</strong>{" "}
                        {result.notification_delivery.status || "Unknown"}
                        {" · "}
                        {result.notification_delivery.channel || "Unknown"}
                      </p>
                    )}

                    {result.alternative_analysis && (
                      <p>
                        <strong>Alternative analysis:</strong>{" "}
                        {result.alternative_analysis.status || "Completed"}
                      </p>
                    )}

                  </div>
                ))
              ) : (
                <p>No individual journey results returned.</p>
              )}

              {monitoring.errors?.length > 0 && (
                <>
                  <h3>Monitoring Errors</h3>

                  {monitoring.errors.map((item, index) => (
                    <div
                      className="error-box"
                      key={`${item.journey_id}-${index}`}
                    >
                      Journey {item.journey_id}: {item.error}
                    </div>
                  ))}
                </>
              )}

              {monitoring.simulation_notice && (
                <div className="simulation-notice">
                  <strong>Simulation Notice</strong>
                  <p>{monitoring.simulation_notice}</p>
                </div>
              )}

            </div>
          )}

        </section>

        {/* MY JOURNEYS */}

        <section id="journeys" className="panel">

          <div className="section-heading">
            <div>
              <h2>My Journeys</h2>
              <p>Create and manage passenger connections.</p>
            </div>
          </div>

          {loading ? (
            <p>Loading journeys...</p>
          ) : journeys.length === 0 ? (
            <div className="empty-state">
              <h3>No journeys found</h3>
              <p>Create your first passenger journey below.</p>
            </div>
          ) : (
            <div className="journey-list">

              {journeys.map((journey) => {
                const id = getId(journey);

                return (
                  <div
                    className={`journey-card ${
                      selectedJourney === id ? "selected" : ""
                    }`}
                    key={id}
                    onClick={() => setSelectedJourney(id)}
                  >

                    <div>
                      <strong>
                        {journey.first_train_number} →{" "}
                        {journey.connecting_train_number}
                      </strong>

                      <p>
                        {journey.origin_station} →{" "}
                        {journey.destination_station}
                      </p>

                      <small>
                        Interchange: {journey.interchange_station}
                      </small>
                    </div>

                    <button
                      className="delete-btn"
                      onClick={(e) => {
                        e.stopPropagation();
                        void deleteJourney(id);
                      }}
                    >
                      Delete
                    </button>

                  </div>
                );
              })}

            </div>
          )}

        </section>

        {/* CREATE JOURNEY */}

        <section className="panel">

          <h2>Create New Journey</h2>

          <p>
            Enter the passenger&apos;s connecting train details.
          </p>

          <form onSubmit={createJourney} className="journey-form">

            <h3>First Train</h3>

            <input
              required
              placeholder="Train number"
              value={form.first_train_number}
              onChange={(e) =>
                setForm({
                  ...form,
                  first_train_number: e.target.value,
                })
              }
            />

            <input
              required
              placeholder="Train name"
              value={form.first_train_name}
              onChange={(e) =>
                setForm({
                  ...form,
                  first_train_name: e.target.value,
                })
              }
            />

            <input
              required
              placeholder="Origin station"
              value={form.origin_station}
              onChange={(e) =>
                setForm({
                  ...form,
                  origin_station: e.target.value,
                })
              }
            />

            <input
              required
              placeholder="Interchange station"
              value={form.interchange_station}
              onChange={(e) =>
                setForm({
                  ...form,
                  interchange_station: e.target.value,
                })
              }
            />

            <input
              required
              placeholder="Destination station"
              value={form.destination_station}
              onChange={(e) =>
                setForm({
                  ...form,
                  destination_station: e.target.value,
                })
              }
            />

            <label>Scheduled arrival</label>

            <input
              required
              type="datetime-local"
              value={form.scheduled_arrival_at}
              onChange={(e) =>
                setForm({
                  ...form,
                  scheduled_arrival_at: e.target.value,
                })
              }
            />

            <h3>Connecting Train</h3>

            <input
              required
              placeholder="Connecting train number"
              value={form.connecting_train_number}
              onChange={(e) =>
                setForm({
                  ...form,
                  connecting_train_number: e.target.value,
                })
              }
            />

            <input
              required
              placeholder="Connecting train name"
              value={form.connecting_train_name}
              onChange={(e) =>
                setForm({
                  ...form,
                  connecting_train_name: e.target.value,
                })
              }
            />

            <label>Connecting train departure</label>

            <input
              required
              type="datetime-local"
              value={form.connecting_departure_at}
              onChange={(e) =>
                setForm({
                  ...form,
                  connecting_departure_at: e.target.value,
                })
              }
            />

            <label>Required transfer time (minutes)</label>

            <input
              required
              type="number"
              min="0"
              max="1440"
              value={form.transfer_time_minutes}
              onChange={(e) =>
                setForm({
                  ...form,
                  transfer_time_minutes: e.target.value,
                })
              }
            />

            <button
              disabled={busy}
              type="submit"
              className="primary-btn"
            >
              {busy ? "Please wait..." : "+ Create Journey"}
            </button>

          </form>

        </section>

        {/* RISK MONITOR */}

        <section id="analysis" className="panel">

          <h2>Connection Risk Monitor</h2>

          <p>
            Analyze a saved journey using simulated train conditions.
          </p>

          <label>Select journey</label>

          <select
            value={selectedJourney}
            onChange={(e) => setSelectedJourney(e.target.value)}
          >
            <option value="">Select a journey</option>

            {journeys.map((journey) => (
              <option
                key={getId(journey)}
                value={getId(journey)}
              >
                {journey.first_train_number} →{" "}
                {journey.connecting_train_number}
              </option>
            ))}
          </select>

          <label>Select simulation scenario</label>

          <select
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
          >
            <option value="normal">Normal conditions</option>
            <option value="moderate_delay">Moderate delay</option>
            <option value="heavy_delay">Heavy delay</option>
            <option value="unstable_feed">Unstable data feed</option>
          </select>

          <button
            className="primary-btn"
            disabled={!selectedJourney || busy}
            onClick={() => void analyzeJourney()}
          >
            {busy ? "Analyzing..." : "Run Risk Analysis"}
          </button>

          {analysis && (
            <div className="analysis-result">

              <h3>Analysis Result</h3>

              <div className={`risk-label ${risk.toLowerCase()}`}>
                {risk}
              </div>

              <p>
                Connection slack:{" "}
                <strong>{slack ?? "N/A"} minutes</strong>
              </p>

              <p>
                Data source:{" "}
                <strong>{analysis.data_source || "SIMULATED"}</strong>
              </p>

              <p>
                Confidence:{" "}
                <strong>
                  {analysis.arrival_analysis?.confidence || "N/A"}
                </strong>
              </p>

              <p>
                Uncertainty buffer:{" "}
                <strong>
                  {analysis.arrival_analysis?.uncertainty_buffer ?? "N/A"} minutes
                </strong>
              </p>

              <p>
                Recommendation:{" "}
                {analysis.recommendation || "See analysis details."}
              </p>

              {analysis.alert_management?.notification && (
                <div className="message-box">
                  {analysis.alert_management.notification}
                </div>
              )}

            </div>
          )}

        </section>

        {/* ALERT CENTER */}

        <section id="alerts" className="panel">

          <h2>Alert Center</h2>

          <p>
            Notification history for the selected journey.
          </p>

          {alerts.length === 0 ? (
            <div className="empty-state">
              No alert history available.
            </div>
          ) : (
            alerts.map((alert, index) => (
              <div
                className="alert-card"
                key={
                  alert.alert_id ||
                  `${alert.created_at || "alert"}-${index}`
                }
              >

                <strong>{alert.notification_type}</strong>

                <p>{alert.message}</p>

                <small>
                  {formatDate(alert.created_at)}
                </small>

                <span>
                  {alert.delivery_status || "UNKNOWN"}
                </span>

              </div>
            ))
          )}

        </section>

        {/* NOTIFICATION FEED */}

        <section id="notifications" className="panel">

          <div className="section-heading">
            <div>
              <h2>Local Notification Feed</h2>
              <p>
                Notifications generated by the monitoring system.
              </p>
            </div>

            <button
              className="secondary-btn"
              onClick={() => void loadNotifications()}
            >
              ↻ Refresh
            </button>
          </div>

          {notificationNotice && (
            <div className="simulation-notice">
              {notificationNotice}
            </div>
          )}

          {notifications.length === 0 ? (
            <div className="empty-state">
              No local notifications available.
            </div>
          ) : (
            notifications.map((notification) => (
              <div
                className="alert-card"
                key={notification.message_id}
              >

                <strong>
                  {notification.notification}
                </strong>

                <p>{notification.message}</p>

                <small>
                  {formatDate(notification.created_at)}
                </small>

                <p>
                  <strong>Journey:</strong>{" "}
                  {notification.journey_id}
                </p>

                <span>
                  {notification.delivery_status}
                </span>

                <small>
                  Channel: {notification.channel}
                </small>

              </div>
            ))
          )}

        </section>

        {/* FOOTER */}

        <footer>
          FOG MODE · Smart Train Connection Monitoring System
          <br />
          Demonstration uses simulated train status data.
          <br />
          Local monitoring and notification delivery are simulated.
        </footer>

      </section>
    </main>
  );
}