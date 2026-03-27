import { useEffect, useState } from "react";
import { useApp } from "../context/AppContext";
import api from "../api";

interface WishlistItem {
  id: string;
  card_id: string | null;
  set_id: string | null;
  card_name: string | null;
  set_name: string | null;
  target_price_cents: number | null;
  current_price_cents: number | null;
  nearest_store: string | null;
}

export default function WishlistManager() {
  const { user } = useApp();
  const [items, setItems] = useState<WishlistItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Add form
  const [itemType, setItemType] = useState<"card" | "set">("card");
  const [itemId, setItemId] = useState("");
  const [targetPrice, setTargetPrice] = useState("");

  const loadWishlist = () => {
    if (!user) return;
    setLoading(true);
    api.get(`/users/${user.id}/wishlist`)
      .then((r) => setItems(r.data))
      .catch(() => setError("Failed to load wishlist"))
      .finally(() => setLoading(false));
  };

  useEffect(() => { loadWishlist(); }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  const addItem = () => {
    if (!user || !itemId) return;
    const body: Record<string, unknown> = {};
    if (itemType === "card") body.card_id = itemId;
    else body.set_id = itemId;
    if (targetPrice) body.target_price_cents = Math.round(parseFloat(targetPrice) * 100);
    api.post(`/users/${user.id}/wishlist`, body)
      .then(() => { setItemId(""); setTargetPrice(""); loadWishlist(); })
      .catch(() => setError("Failed to add item"));
  };

  const removeItem = (id: string) => {
    if (!user) return;
    api.delete(`/users/${user.id}/wishlist/${id}`)
      .then(() => loadWishlist())
      .catch(() => setError("Failed to remove item"));
  };

  if (!user) return <p>Select a profile first.</p>;

  return (
    <div>
      <h2>Wishlist</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}

      <div style={{ background: "#f9f9f9", padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h3>Add Item</h3>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <select value={itemType} onChange={(e) => setItemType(e.target.value as "card" | "set")} style={{ padding: 4 }}>
            <option value="card">Card</option>
            <option value="set">Set</option>
          </select>
          <input placeholder={`${itemType === "card" ? "Card" : "Set"} ID`} value={itemId} onChange={(e) => setItemId(e.target.value)} style={{ padding: 4 }} />
          <input placeholder="Target price ($)" type="number" step="0.01" min="0" value={targetPrice} onChange={(e) => setTargetPrice(e.target.value)} style={{ padding: 4, width: 120 }} />
          <button onClick={addItem}>Add</button>
        </div>
      </div>

      {loading ? (
        <p>Loading…</p>
      ) : (
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
              <th style={{ padding: 8 }}>Type</th>
              <th style={{ padding: 8 }}>Name</th>
              <th style={{ padding: 8 }}>Target Price</th>
              <th style={{ padding: 8 }}>Market Price</th>
              <th style={{ padding: 8 }}>Nearest Store</th>
              <th style={{ padding: 8 }}></th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: 8 }}>{item.card_id ? "Card" : "Set"}</td>
                <td style={{ padding: 8 }}>{item.card_name ?? item.set_name ?? "—"}</td>
                <td style={{ padding: 8 }}>
                  {item.target_price_cents != null ? `$${(item.target_price_cents / 100).toFixed(2)}` : "—"}
                </td>
                <td style={{ padding: 8 }}>
                  {item.current_price_cents != null ? `$${(item.current_price_cents / 100).toFixed(2)}` : "—"}
                </td>
                <td style={{ padding: 8 }}>{item.nearest_store ?? "—"}</td>
                <td style={{ padding: 8 }}>
                  <button onClick={() => removeItem(item.id)} style={{ color: "red", border: "none", background: "none", cursor: "pointer" }}>
                    ✕
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
