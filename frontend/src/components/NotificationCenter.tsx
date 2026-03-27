import { useEffect, useState } from "react";
import { useApp } from "../context/AppContext";
import api from "../api";

interface Notification {
  id: string;
  type: string;
  payload: Record<string, unknown>;
  delivered: boolean;
  created_at: string;
}

interface Preference {
  alert_type: string;
  enabled: boolean;
  email_enabled: boolean;
}

export default function NotificationCenter() {
  const { user } = useApp();
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [preferences, setPreferences] = useState<Preference[]>([]);
  const [tab, setTab] = useState<"history" | "prefs">("history");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    setLoading(true);
    Promise.all([
      api.get(`/users/${user.id}/notifications`),
      api.get(`/users/${user.id}/notifications/preferences`).catch(() => ({ data: [] })),
    ])
      .then(([notifRes, prefRes]) => {
        setNotifications(notifRes.data);
        setPreferences(prefRes.data);
      })
      .catch(() => setError("Failed to load notifications"))
      .finally(() => setLoading(false));
  }, [user]);

  const updatePref = (alertType: string, field: "enabled" | "email_enabled", value: boolean) => {
    if (!user) return;
    const updated = preferences.map((p) =>
      p.alert_type === alertType ? { ...p, [field]: value } : p
    );
    setPreferences(updated);
    api.put(`/users/${user.id}/notifications/preferences`, updated).catch(() =>
      setError("Failed to save preferences")
    );
  };

  if (!user) return <p>Select a profile first.</p>;

  return (
    <div>
      <h2>Notifications</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}

      <div style={{ marginBottom: 16, display: "flex", gap: 8 }}>
        <button
          onClick={() => setTab("history")}
          style={{ fontWeight: tab === "history" ? 700 : 400, padding: "6px 12px" }}
        >
          History
        </button>
        <button
          onClick={() => setTab("prefs")}
          style={{ fontWeight: tab === "prefs" ? 700 : 400, padding: "6px 12px" }}
        >
          Preferences
        </button>
      </div>

      {loading && <p>Loading…</p>}

      {tab === "history" && !loading && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
              <th style={{ padding: 8 }}>Type</th>
              <th style={{ padding: 8 }}>Details</th>
              <th style={{ padding: 8 }}>Status</th>
              <th style={{ padding: 8 }}>Time</th>
            </tr>
          </thead>
          <tbody>
            {notifications.length === 0 && (
              <tr><td colSpan={4} style={{ padding: 8, color: "#888" }}>No notifications yet.</td></tr>
            )}
            {notifications.map((n) => (
              <tr key={n.id} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: 8 }}>{n.type}</td>
                <td style={{ padding: 8, fontSize: 12 }}>{JSON.stringify(n.payload)}</td>
                <td style={{ padding: 8 }}>{n.delivered ? "✅ Delivered" : "⚠️ Undelivered"}</td>
                <td style={{ padding: 8 }}>{new Date(n.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {tab === "prefs" && !loading && (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
              <th style={{ padding: 8 }}>Alert Type</th>
              <th style={{ padding: 8 }}>Enabled</th>
              <th style={{ padding: 8 }}>Email</th>
            </tr>
          </thead>
          <tbody>
            {preferences.map((p) => (
              <tr key={p.alert_type} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: 8 }}>{p.alert_type}</td>
                <td style={{ padding: 8 }}>
                  <input
                    type="checkbox"
                    checked={p.enabled}
                    onChange={(e) => updatePref(p.alert_type, "enabled", e.target.checked)}
                  />
                </td>
                <td style={{ padding: 8 }}>
                  <input
                    type="checkbox"
                    checked={p.email_enabled}
                    onChange={(e) => updatePref(p.alert_type, "email_enabled", e.target.checked)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
