import { useApp } from "../context/AppContext";

export default function ProfileSwitcher() {
  const { user, setUser, users } = useApp();

  return (
    <div style={{ padding: "8px 12px", borderBottom: "1px solid #ddd" }}>
      <label htmlFor="profile-select" style={{ fontSize: 12, color: "#888", display: "block", marginBottom: 4 }}>
        Profile
      </label>
      <select
        id="profile-select"
        value={user?.id ?? ""}
        onChange={(e) => {
          const u = users.find((u) => u.id === e.target.value) ?? null;
          setUser(u);
        }}
        style={{ width: "100%", padding: "4px" }}
      >
        {users.map((u) => (
          <option key={u.id} value={u.id}>
            {u.display_name} ({u.role})
          </option>
        ))}
      </select>
    </div>
  );
}
