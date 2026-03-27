import { useEffect, useState } from "react";
import { useApp } from "../context/AppContext";
import api from "../api";

interface CollectionEntry {
  id: string;
  card_name: string;
  set_name: string;
  condition: string;
  quantity: number;
  current_price_cents: number | null;
}

interface CollectionValue {
  total_value_cents: number;
  currency: string;
}

export default function CollectionManager() {
  const { user } = useApp();
  const [entries, setEntries] = useState<CollectionEntry[]>([]);
  const [value, setValue] = useState<CollectionValue | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Add form
  const [cardId, setCardId] = useState("");
  const [condition, setCondition] = useState("near_mint");
  const [quantity, setQuantity] = useState("1");

  const loadCollection = () => {
    if (!user) return;
    setLoading(true);
    Promise.all([
      api.get(`/users/${user.id}/collection`),
      api.get(`/users/${user.id}/collection/value`).catch(() => null),
    ])
      .then(([colRes, valRes]) => {
        setEntries(colRes.data);
        if (valRes) setValue(valRes.data);
      })
      .catch(() => setError("Failed to load collection"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { loadCollection(); }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  const addCard = () => {
    if (!user || !cardId) return;
    api.post(`/users/${user.id}/collection`, {
      card_id: cardId,
      condition,
      quantity: parseInt(quantity) || 1,
    })
      .then(() => { setCardId(""); loadCollection(); })
      .catch(() => setError("Failed to add card"));
  };

  const exportCsv = () => {
    if (!user) return;
    window.open(`/api/users/${user.id}/collection/export`, "_blank");
  };

  if (!user) return <p>Select a profile first.</p>;

  return (
    <div>
      <h2>Collection</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}

      {value && (
        <div style={{ background: "#f0f8ff", padding: 12, borderRadius: 8, marginBottom: 16 }}>
          Total Value: <strong>${(value.total_value_cents / 100).toFixed(2)} {value.currency}</strong>
        </div>
      )}

      <div style={{ background: "#f9f9f9", padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h3>Add Card</h3>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input placeholder="Card ID" value={cardId} onChange={(e) => setCardId(e.target.value)} style={{ padding: 4 }} />
          <select value={condition} onChange={(e) => setCondition(e.target.value)} style={{ padding: 4 }}>
            <option value="mint">Mint</option>
            <option value="near_mint">Near Mint</option>
            <option value="played">Played</option>
            <option value="heavily_played">Heavily Played</option>
          </select>
          <input type="number" min="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} style={{ padding: 4, width: 60 }} />
          <button onClick={addCard}>Add</button>
        </div>
      </div>

      <div style={{ marginBottom: 12 }}>
        <button onClick={exportCsv}>📥 Export CSV</button>
      </div>

      {loading ? (
        <p>Loading…</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
              <th style={{ padding: 8 }}>Card</th>
              <th style={{ padding: 8 }}>Set</th>
              <th style={{ padding: 8 }}>Condition</th>
              <th style={{ padding: 8 }}>Qty</th>
              <th style={{ padding: 8 }}>Price</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((e) => (
              <tr key={e.id} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: 8 }}>{e.card_name}</td>
                <td style={{ padding: 8 }}>{e.set_name}</td>
                <td style={{ padding: 8 }}>{e.condition}</td>
                <td style={{ padding: 8 }}>{e.quantity}</td>
                <td style={{ padding: 8 }}>
                  {e.current_price_cents != null ? `$${(e.current_price_cents / 100).toFixed(2)}` : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
