import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { lazy, Suspense, type ReactNode } from "react"; // Load the assistant client only when its workspace opens.
import { useStore, StoreProvider } from "./context/StoreContext";
import { Header } from "./components/Header";
import { Footer } from "./components/Footer";
import { AuthModal } from "./components/AuthModal";
import { AddressBookModal } from "./components/AddressBookModal";
import { HomePage } from "./pages/HomePage";
import { ProductsPage } from "./pages/ProductsPage";
import { CartPage } from "./pages/CartPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ComplaintsPage } from "./pages/Complaints";
import { SellerPage } from "./pages/SellerPage";
import { SettingsPage } from "./pages/SettingsPage"; // Manage account-session location sharing.
import { OptimavalProvider } from "./context/OptimavalContext"; // Retain one chat controller across route changes.
import { OptimavalLayout } from "./components/OptimavalLayout"; // Keep the storefront beside optional compact chat.
import { ThemeProvider } from "./context/ThemeContext"; // Apply one appearance preference across all pages.
const OptimavalPage = lazy(async () => ({ default: (await import("./pages/OptimavalPage")).OptimavalPage })); // Keep the storefront's initial bundle small.

function PageFooter(): ReactNode { // Give the assistant its own full-height workspace.
  return useLocation().pathname.startsWith("/optimaval") ? null : <Footer/>; // Preserve the storefront footer on commerce pages.
} // End route-aware footer.

function AccountBoundary({ children }: { children: ReactNode }): ReactNode { // Wait for verified account restoration.
  const { authLoading, dataLoading, dataError, refresh } = useStore(); // Keep errors distinct from empty records.
  if (authLoading) return <p role="status" className="p-10">Checking account...</p>; // Never flash a stale account's data.
  return <>{dataLoading && <p role="status" className="px-6 pt-4 text-sm">Loading account records...</p>}{dataError && <div role="alert" className="m-6 rounded-lg bg-[var(--danger-surface)] p-4 text-[var(--danger)]">{dataError} <button type="button" className="font-bold underline" onClick={() => { void refresh(); }}>Retry loading</button></div>}{children}</>; // Retry reads only when requested.
} // End account boundary.

export function App() {
  return (
    <ThemeProvider><StoreProvider>
      <BrowserRouter><OptimavalProvider><OptimavalLayout>
        <div className="min-h-screen flex flex-col bg-[var(--surface)] text-[var(--ink)]">
          <Header />
          <div className="flex-1">
            <AccountBoundary><Suspense fallback={<p role="status" className="p-10">Opening Optimaval…</p>}><Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/products" element={<ProductsPage />} />
              <Route path="/cart" element={<CartPage />} />
              <Route path="/orders" element={<OrdersPage />} />
              <Route path="/complaints" element={<ComplaintsPage />} />
              <Route path="/seller" element={<SellerPage />} />
              <Route path="/settings" element={<SettingsPage />} />
              <Route path="/optimaval" element={<Navigate to="/optimaval/chat" replace />} />
              <Route path="/optimaval/chat" element={<OptimavalPage />} />
              <Route path="/optimaval/chat/:thread_id" element={<OptimavalPage />} />
              <Route path="/optimaval/memory" element={<OptimavalPage />} />
              <Route path="/optimaval/documents" element={<OptimavalPage />} />
            </Routes></Suspense></AccountBoundary>
          </div>
          <PageFooter />
          <AuthModal />
          <AddressBookModal />
        </div>
      </OptimavalLayout></OptimavalProvider></BrowserRouter>
    </StoreProvider></ThemeProvider>
  );
}

export default App;
