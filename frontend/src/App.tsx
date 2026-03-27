import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import Layout from "./components/Layout";
import SetCatalog from "./components/SetCatalog";
import SetDetail from "./components/SetDetail";
import BestValueList from "./components/BestValueList";
import StoreManager from "./components/StoreManager";
import CardPriceView from "./components/CardPriceView";
import CollectionManager from "./components/CollectionManager";
import WishlistManager from "./components/WishlistManager";
import NotificationCenter from "./components/NotificationCenter";

function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Navigate to="/sets" replace />} />
            <Route path="/sets" element={<SetCatalog />} />
            <Route path="/sets/:setId" element={<SetDetail />} />
            <Route path="/best-value" element={<BestValueList />} />
            <Route path="/stores" element={<StoreManager />} />
            <Route path="/cards/:cardId" element={<CardPriceView />} />
            <Route path="/collection" element={<CollectionManager />} />
            <Route path="/wishlist" element={<WishlistManager />} />
            <Route path="/notifications" element={<NotificationCenter />} />
          </Route>
        </Routes>
      </AppProvider>
    </BrowserRouter>
  );
}

export default App;
