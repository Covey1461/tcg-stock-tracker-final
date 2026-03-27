import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import api from "../api";

interface PriceData {
  price_cents: number;
  currency: string;
  source: string;
  fetched_at: string;
  is_stale: boolean;
}

interface HistoryPoint {
  price_cents: number;
  fetched_at: string;
}

export default function CardPriceView() {
  const { cardId } = useParams<{ cardId: string }>();
  const [price, setPrice] = useState<PriceData | null>(null);
  const [history, setHistory] = useState<HistoryPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!cardId) return;
    setLoading(true);
    setError("");
    Promise.all([
      api.get(`/cards/${cardId}/price`),
      api.get(`/cards/${cardId}/price/history`).catch(() => null),
    ])
      .then(([priceRes, histRes]) => {
        setPrice(priceRes.data);
        if (histRes) setHistory(histRes.data);
      })
      .catch(() => setError("Failed to load price data"))
      .finally(() => setLoading(false));
  }, [cardId]);

  if (loading) return <p>Loading…</p>;
  if (error) return <p style={{ color: "red" }}>{error}</p>;
  if (!price) return <p>No price data available.</p>;

  const chartData = history.map((h) => ({
    date: new Date(h.fetched_at).toLocaleDateString(),
    Price: h.price_cents / 100,
  }));

  return (
    <div>
      <h2>Card Price</h2>
      <div style={{ background: "#f9f9f9", padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <p style={{ fontSize: 24, fontWeight: 700 }}>
          ${(price.price_cents / 100).toFixed(2)} {price.currency}
        </p>
        <p style={{ fontSize: 12, color: "#666" }}>
          Source: {price.source} | Fetched: {new Date(price.fetched_at).toLocaleString()}
        </p>
        {price.is_stale && (
          <p style={{ color: "orange", fontWeight: 600 }}>
            ⚠️ Cached data — price feed may be unavailable
          </p>
        )}
      </div>

      {chartData.length > 0 && (
        <>
          <h3>30-Day Price History</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="date" />
              <YAxis />
              <Tooltip />
              <Line type="monotone" dataKey="Price" stroke="#8884d8" />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
    </div>
  );
}
