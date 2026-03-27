import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApp } from "../context/AppContext";
import api from "../api";

interface RankedSet {
  set_id: string;
  name: string;
  ev_cents: number;
  pack_price_cents: number;
  ratio: number;
  trajectory: string | null;
}

export default function BestValueList() {
  const { game } = useApp();
  const [sets, setSets] = useState<RankedSet[]>([]);
  const [budget, setBudget] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!game) return;
    setLoading(true);
    setError("");
    const params: Record<string, string> = {};
    if (budget) params.max_pack_price_cents = String(Math.round(parseFloat(budget) * 100));
    api.get(`/games/${game.id}/sets/ranking`, { params })
      .then((r) => setSets(r.data))
      .catch(() => setError("Failed to load rankings"))
      .finally(() => setLoading(false));
  }, [game, budget]);

  if (!game) return <p>Select a game first.</p>;

  const trajectoryEmoji = (t: string | null) => {
    if (t === "rising") return "📈";
    if (t === "falling") return "📉";
    if (t === "stable") return "➡️";
    return "";
  };

  return (
    <div>
      <h2>Best Value — {game.name}</h2>
      <div style={{ marginBottom: 16 }}>
        <label htmlFor="budget-input">Max pack price ($): </label>
        <input
          id="budget-input"
          type="number"
          step="0.01"
          min="0"
          value={budget}
          onChange={(e) => setBudget(e.target.value)}
          placeholder="No limit"
          style={{ padding: 4, width: 120 }}
        />
      </div>
      {loading && <p>Loading…</p>}
      {error && <p style={{ color: "red" }}>{error}</p>}
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
            <th style={{ padding: 8 }}>#</th>
            <th style={{ padding: 8 }}>Set</th>
            <th style={{ padding: 8 }}>EV</th>
            <th style={{ padding: 8 }}>Pack Price</th>
            <th style={{ padding: 8 }}>Ratio</th>
            <th style={{ padding: 8 }}>Trend</th>
          </tr>
        </thead>
        <tbody>
          {sets.map((s, i) => (
            <tr
              key={s.set_id}
              style={{
                borderBottom: "1px solid #eee",
                background: s.ratio > 1.0 ? "#e6ffe6" : undefined,
              }}
            >
              <td style={{ padding: 8 }}>{i + 1}</td>
              <td style={{ padding: 8 }}>
                <Link to={`/sets/${s.set_id}`}>{s.name}</Link>
              </td>
              <td style={{ padding: 8 }}>${(s.ev_cents / 100).toFixed(2)}</td>
              <td style={{ padding: 8 }}>${(s.pack_price_cents / 100).toFixed(2)}</td>
              <td style={{ padding: 8, fontWeight: s.ratio > 1.0 ? 700 : 400, color: s.ratio > 1.0 ? "green" : undefined }}>
                {s.ratio.toFixed(2)}
              </td>
              <td style={{ padding: 8 }}>{trajectoryEmoji(s.trajectory)} {s.trajectory ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
