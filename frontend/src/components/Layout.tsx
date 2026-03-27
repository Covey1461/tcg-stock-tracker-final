import { NavLink, Outlet } from "react-router-dom";
import ProfileSwitcher from "./ProfileSwitcher";
import GameSelector from "./GameSelector";

const navItems = [
  { to: "/sets", label: "Sets" },
  { to: "/best-value", label: "Best Value" },
  { to: "/stores", label: "Stores" },
  { to: "/collection", label: "Collection" },
  { to: "/wishlist", label: "Wishlist" },
  { to: "/notifications", label: "Notifications" },
];

const linkStyle: React.CSSProperties = {
  display: "block",
  padding: "8px 12px",
  textDecoration: "none",
  color: "#333",
};

const activeLinkStyle: React.CSSProperties = {
  ...linkStyle,
  background: "#e8f0fe",
  fontWeight: 600,
};

export default function Layout() {
  return (
    <div style={{ display: "flex", height: "100vh", fontFamily: "system-ui, sans-serif" }}>
      <aside style={{ width: 220, borderRight: "1px solid #ddd", display: "flex", flexDirection: "column" }}>
        <div style={{ padding: "12px", fontWeight: 700, fontSize: 16, borderBottom: "1px solid #ddd" }}>
          TCG Tracker
        </div>
        <ProfileSwitcher />
        <GameSelector />
        <nav style={{ flex: 1, paddingTop: 8 }}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              style={({ isActive }) => (isActive ? activeLinkStyle : linkStyle)}
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main style={{ flex: 1, overflow: "auto", padding: 24 }}>
        <Outlet />
      </main>
    </div>
  );
}
