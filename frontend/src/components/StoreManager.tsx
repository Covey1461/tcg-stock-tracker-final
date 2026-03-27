import { useEffect, useState } from "react";
import api from "../api";

interface Store {
  id: string;
  name: string;
  address: string;
  inventory_url: string | null;
}

interface InventoryItem {
  id: string;
  set_name: string;
  product_format: string;
  in_stock: boolean;
  updated_at: string;
}

export default function StoreManager() {
  const [stores, setStores] = useState<Store[]>([]);
  const [selectedStore, setSelectedStore] = useState<string | null>(null);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // New store form
  const [name, setName] = useState("");
  const [address, setAddress] = useState("");
  const [invUrl, setInvUrl] = useState("");

  // Inventory update form
  const [invSetId, setInvSetId] = useState("");
  const [invFormat, setInvFormat] = useState("booster");
  const [invInStock, setInvInStock] = useState(true);

  const loadStores = () => {
    api.get("/stores").then((r) => setStores(r.data)).catch(() => setError("Failed to load stores"));
  };

  useEffect(() => { loadStores(); }, []);

  useEffect(() => {
    if (!selectedStore) { setInventory([]); return; }
    api.get(`/stores/${selectedStore}/inventory`)
      .then((r) => setInventory(r.data))
      .catch(() => setInventory([]));
  }, [selectedStore]);

  const addStore = () => {
    if (!name.trim()) return;
    setLoading(true);
    api.post("/stores", { name, address, inventory_url: invUrl || null })
      .then(() => { setName(""); setAddress(""); setInvUrl(""); loadStores(); })
      .catch(() => setError("Failed to add store"))
      .finally(() => setLoading(false));
  };

  const updateInventory = () => {
    if (!selectedStore || !invSetId) return;
    api.put(`/stores/${selectedStore}/inventory`, {
      set_id: invSetId,
      product_format: invFormat,
      in_stock: invInStock,
    })
      .then(() => {
        setInvSetId("");
        api.get(`/stores/${selectedStore}/inventory`).then((r) => setInventory(r.data));
      })
      .catch(() => setError("Failed to update inventory"));
  };

  return (
    <div>
      <h2>Stores</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}

      <div style={{ background: "#f9f9f9", padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h3>Register Store</h3>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <input placeholder="Store name" value={name} onChange={(e) => setName(e.target.value)} style={{ padding: 4 }} />
          <input placeholder="Address" value={address} onChange={(e) => setAddress(e.target.value)} style={{ padding: 4 }} />
          <input placeholder="Inventory URL (optional)" value={invUrl} onChange={(e) => setInvUrl(e.target.value)} style={{ padding: 4 }} />
          <button onClick={addStore} disabled={loading}>Add Store</button>
        </div>
      </div>

      <div style={{ display: "flex", gap: 24 }}>
        <div style={{ minWidth: 200 }}>
          <h3>Registered Stores</h3>
          {stores.length === 0 && <p>No stores yet.</p>}
          {stores.map((s) => (
            <div
              key={s.id}
              onClick={() => setSelectedStore(s.id)}
              style={{
                padding: 8,
                cursor: "pointer",
                background: selectedStore === s.id ? "#e8f0fe" : undefined,
                borderRadius: 4,
                marginBottom: 4,
              }}
            >
              <strong>{s.name}</strong>
              <div style={{ fontSize: 12, color: "#666" }}>{s.address}</div>
            </div>
          ))}
        </div>

        {selectedStore && (
          <div style={{ flex: 1 }}>
            <h3>Inventory</h3>
            <div style={{ marginBottom: 12, display: "flex", gap: 8, flexWrap: "wrap" }}>
              <input placeholder="Set ID" value={invSetId} onChange={(e) => setInvSetId(e.target.value)} style={{ padding: 4 }} />
              <select value={invFormat} onChange={(e) => setInvFormat(e.target.value)} style={{ padding: 4 }}>
                <option value="booster">Booster</option>
                <option value="bundle">Bundle</option>
                <option value="box">Box</option>
              </select>
              <label>
                <input type="checkbox" checked={invInStock} onChange={(e) => setInvInStock(e.target.checked)} /> In Stock
              </label>
              <button onClick={updateInventory}>Update</button>
            </div>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ borderBottom: "2px solid #ddd", textAlign: "left" }}>
                  <th style={{ padding: 8 }}>Set</th>
                  <th style={{ padding: 8 }}>Format</th>
                  <th style={{ padding: 8 }}>In Stock</th>
                  <th style={{ padding: 8 }}>Updated</th>
                </tr>
              </thead>
              <tbody>
                {inventory.map((item) => (
                  <tr key={item.id} style={{ borderBottom: "1px solid #eee" }}>
                    <td style={{ padding: 8 }}>{item.set_name}</td>
                    <td style={{ padding: 8 }}>{item.product_format}</td>
                    <td style={{ padding: 8 }}>{item.in_stock ? "✅" : "❌"}</td>
                    <td style={{ padding: 8 }}>{new Date(item.updated_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
