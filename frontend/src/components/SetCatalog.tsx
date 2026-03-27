import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useApp } from "../context/AppContext";
import api from "../api";

interface SetItem {
  id: string;
  name: string;
  code: string;
  release_date: string;
  product_formats?: { name: string }[];
}

export default function SetCatalog() {
  const { game } = useApp();
  const [sets, setSets] = useState<SetItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!game) return;
    setLoading(true);
    setError("");
    api.get(`/games/${game.id}/sets`)
      .then((r) => setSets(r.data))
      .catch(() => setError("Failed to load sets"))
      .finally(() => setLoading(false));
  }, [game]);

  if (!game) return <p>Select a game to browse sets.</p>;
  if (loading) return <p>Loading sets…</p>;
  if (error) return <p style={{ color: "red" }}>{error}</p>;

  return (
    <div>
      <h2>Sets — {game.name}</h2>
      {sets.length === 0 && <p>No sets found.</p>}
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
            <th style={{ padding: 8 }}>Name</th>
            <th style={{ padding: 8 }}>Code</th>
            <th style={{ padding: 8 }}>Release Date</th>
            <th style={{ padding: 8 }}>Product Types</th>
          </tr>
        </thead>
        <tbody>
          {sets.map((s) => (
            <tr key={s.id} style={{ borderBottom: "1px solid #eee" }}>
              <td style={{ padding: 8 }}>
                <Link to={`/sets/${s.id}`}>{s.name}</Link>
              </td>
              <td style={{ padding: 8 }}>{s.code}</td>
              <td style={{ padding: 8 }}>{s.release_date}</td>
              <td style={{ padding: 8 }}>
                {s.product_formats?.map((f) => f.name).join(", ") || "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
