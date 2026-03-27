import { useApp } from "../context/AppContext";

export default function GameSelector() {
  const { game, setGame, games } = useApp();

  return (
    <div style={{ padding: "8px 12px", borderBottom: "1px solid #ddd" }}>
      <label htmlFor="game-select" style={{ fontSize: 12, color: "#888", display: "block", marginBottom: 4 }}>
        Game
      </label>
      <select
        id="game-select"
        value={game?.id ?? ""}
        onChange={(e) => {
          const g = games.find((g) => g.id === e.target.value) ?? null;
          setGame(g);
        }}
        style={{ width: "100%", padding: "4px" }}
      >
        {games.map((g) => (
          <option key={g.id} value={g.id}>
            {g.name}
          </option>
        ))}
      </select>
    </div>
  );
}
