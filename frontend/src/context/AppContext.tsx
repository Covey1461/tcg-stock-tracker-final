import { createContext, useContext, useState, useEffect, ReactNode } from "react";
import api from "../api";

interface User {
  id: string;
  display_name: string;
  role: string;
}

interface Game {
  id: string;
  name: string;
  code: string;
}

interface AppState {
  user: User | null;
  setUser: (u: User | null) => void;
  users: User[];
  game: Game | null;
  setGame: (g: Game | null) => void;
  games: Game[];
}

const AppContext = createContext<AppState>({
  user: null,
  setUser: () => {},
  users: [],
  game: null,
  setGame: () => {},
  games: [],
});

export function AppProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [game, setGame] = useState<Game | null>(null);
  const [games, setGames] = useState<Game[]>([]);

  useEffect(() => {
    api.get("/users").then((r) => {
      setUsers(r.data);
      if (r.data.length > 0 && !user) setUser(r.data[0]);
    }).catch(() => {});
    api.get("/games").then((r) => {
      setGames(r.data);
      if (r.data.length > 0 && !game) setGame(r.data[0]);
    }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <AppContext.Provider value={{ user, setUser, users, game, setGame, games }}>
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  return useContext(AppContext);
}
