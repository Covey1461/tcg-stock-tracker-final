import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import api from "../api";

interface Card {
  id: string;
  name: string;
  rarity: string;
  pull_rate: number;
}

interface SetData {
  id: string;
  name: string;
  code: string;
  release_date: string;
  pack_price_cents: number;
  cards: Card[];
  product_formats: { name: string }[];
}

interface EvData {
  ev_cents: number;
  pack_price_cents: number;
  ratio: number;
  confidence: string;
  trajectory: string | null;
  warning: string | null;
}

interface TrendPoint {
  calculated_at: string;
  ev_cents: number;
  pack_price_cents: number;
}

export default function SetDetail() {
  const { setId } = useParams<{ setId: string }>();
  const [set, setSet] = useState<SetData | null>(null);
  const [ev, setEv] = useState<EvData | null>(null);
  const [trend, setTrend] = useState<TrendPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!setId) return;
    setLoading(true);
    setError("");
    Promise.all([
      api.get(`/sets/${setId}`),
      api.get(`/sets/${setId}/ev`).catch(() => null),
      api.get(`/sets/${setId}/ev/trend`).catch(() => null),
    ])
      .then(([setRes, evRes, trendRes]) => {
        setSet(setRes.data);
        if (evRes) setEv(evRes.data);
        if (trendRes) setTrend(trendRes.data);
      })
      .catch(() => setError("Failed to load set details"))
      .finally(() => setLoading(false));
  }, [setId]);

  if (loading) return <p>Loading…</p>;
  if (error) return <p style={{ color: "red" }}>{error}</p>;
  if (!set) return <p>Set not found.</p>;

  const rarityBreakdown: Record<string, number> = {};
  set.cards.forEach((c) => {
    rarityBreakdown[c.rarity] = (rarityBreakdown[c.rarity] || 0) + 1;
  });

  const trendChartData = trend.map((t) => ({
    date: new Date(t.calculated_at).toLocaleDateString(),
    EV: t.ev_cents / 100,
    "Pack Price": t.pack_price_cents / 100,
  }));

  const trajectoryEmoji = (t: string | null) => {
    if (t === "rising") return "📈";
    if (t === "falling") return "📉";
    if (t === "stable") return "➡️";
    return "—";
  };

  return (
    <div>
      <h2>{set.name} ({set.code})</h2>
      <p>Release: {set.release_date} | Pack Price: ${(set.pack_price_cents / 100).toFixed(2)}</p>
      <p>Product Formats: {set.product_formats?.map((f) => f.name).join(", ") || "—"}</p>

      {ev && (
        <div style={{ background: "#f9f9f9", padding: 16, borderRadius: 8, margin: "16px 0" }}>
          <h3>EV Analysis</h3>
          <p>EV: <strong>${(ev.ev_cents / 100).toFixed(2)}</strong> | Ratio: <strong>{ev.ratio.toFixed(2)}</strong> | Confidence: {ev.confidence} | Trajectory: {trajectoryEmoji(ev.trajectory)} {ev.trajectory ?? "N/A"}</p>
          {ev.warning && <p style={{ color: "orange" }}>⚠️ {ev.warning}</p>}
        </div>
      )}

      <h3>Rarity Breakdown</h3>
      <ul>
        {Object.entries(rarityBreakdown).map(([rarity, count]) => (
          <li key={rarity}>{rarity}: {count} cards</li>
        ))}
      </ul>

      {trendChartData.length > 0 && (
        <>
          <h3>EV Trend</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={trendChartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="EV" stroke="#8884d8" />
            </LineChart>
          </ResponsiveContainer>

          <h3>EV vs Pack Price</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={trendChartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="EV" stroke="#8884d8" />
              <Line type="monotone" dataKey="Pack Price" stroke="#e88" />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}

      <h3>Cards ({set.cards.length})</h3>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
            <th style={{ padding: 8 }}>Name</th>
            <th style={{ padding: 8 }}>Rarity</th>
            <th style={{ padding: 8 }}>Pull Rate</th>
          </tr>
        </thead>
        <tbody>
          {set.cards.map((c) => (
            <tr key={c.id} style={{ borderBottom: "1px solid #eee" }}>
              <td style={{ padding: 8 }}>
                <Link to={`/cards/${c.id}`}>{c.name}</Link>
              </td>
              <td style={{ padding: 8 }}>{c.rarity}</td>
              <td style={{ padding: 8 }}>{(c.pull_rate * 100).toFixed(2)}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
