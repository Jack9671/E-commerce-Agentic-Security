import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react"; // Keep UI state separate from backend records.
import { accessToken, addressApi, authApi, catalogApi, complaintApi, orderApi, sellerApi, setAccessToken } from "../lib/api"; // Use one typed transport.
import type { Account, AccountRole, AddressFormPayload, CartItem, ComplaintRecord, ComplaintRequest, ItemFormPayload, OrderRecord, OrderRequest, Product, SavedAddress } from "../types"; // Match the API contracts.

interface StoreContextValue { // Preserve existing component responsibilities with asynchronous operations.
  account: Account | null; authLoading: boolean; dataLoading: boolean; dataError: string; refresh: () => Promise<void>; // Restore account authority from /auth/me.
  login: (email: string, password: string, role: AccountRole) => Promise<Account>; // Submit actual credentials.
  register: (name: string, email: string, password: string, role: AccountRole, storeName?: string) => Promise<Account>; // Allocate identities on the backend.
  logout: () => Promise<void>; // Clear credentials even if the server is unreachable.
  isAuthModalOpen: boolean; authTab: "login" | "register"; authSource: "account" | "chat"; openAuthModal: (options?: { tab?: "login" | "register"; source?: "account" | "chat" }) => void; closeAuthModal: () => void; // Preserve the existing login dialog.
  products: Product[]; createItem: (payload: ItemFormPayload) => Promise<Product>; updateItem: (id: number, payload: Partial<ItemFormPayload>) => Promise<void>; deleteItem: (id: number) => Promise<void>; // Maintain real seller inventory.
  cartItem: CartItem | null; selectCartItem: (item: CartItem) => void; updateCartQuantity: (quantity: number) => void; clearCart: () => void; // Persist only a cart draft.
  orders: OrderRecord[]; createOrder: (body: OrderRequest) => Promise<OrderRecord>; payOrder: (id: number) => Promise<void>; cancelOrder: (id: number) => Promise<void>; updateOrderStatus: (id: number, status: "shipped" | "delivered") => Promise<void>; // Let services authorize transitions.
  addresses: SavedAddress[]; defaultAddress: SavedAddress | null; addAddress: (body: AddressFormPayload) => Promise<void>; updateAddress: (id: number, body: AddressFormPayload) => Promise<void>; deleteAddress: (id: number) => Promise<void>; setDefaultAddress: (id: number) => Promise<void>; unsetDefaultAddress: (id: number) => Promise<void>; // Keep address ownership on the backend.
  isAddressModalOpen: boolean; openAddressModal: () => void; closeAddressModal: () => void; // Preserve existing address-book presentation.
  complaints: ComplaintRecord[]; refunds: ComplaintRecord[]; submitComplaint: (body: ComplaintRequest) => Promise<void>; reviewComplaint: (id: number, decision: "approved" | "rejected") => Promise<void>; // Use real complaint and refund records.
} // End shared context interface.
const StoreContext = createContext<StoreContextValue | undefined>(undefined); // Require a provider for storefront components.
const CART_KEY = "cd_cart_draft_v3"; // Never read legacy mock authority keys.

export function StoreProvider({ children }: { children: ReactNode }): ReactNode { // Own UI state independently of router navigation.
  const [account, setAccount] = useState<Account | null>(null); // Start without trusting a stored profile.
  const accountRef = useRef<Account | null>(null); // Guard asynchronous account switches.
  const [authLoading, setAuthLoading] = useState(true); // Delay protected rendering during restoration.
  const [dataLoading, setDataLoading] = useState(false); // Expose server loading separately from an empty list.
  const [dataError, setDataError] = useState(""); // Surface recoverable backend failures.
  const [products, setProducts] = useState<Product[]>([]); // Hold seller-owned inventory only.
  const [cartItem, setCartItem] = useState<CartItem | null>(null); // Start with an empty cart.
  const [orders, setOrders] = useState<OrderRecord[]>([]); // Hold server-authorized records.
  const [addresses, setAddresses] = useState<SavedAddress[]>([]); // Never persist addresses as browser authority.
  const [complaints, setComplaints] = useState<ComplaintRecord[]>([]); // Load complaint state from PostgreSQL.
  const [refunds, setRefunds] = useState<ComplaintRecord[]>([]); // Load the dedicated seller refund endpoint.
  const [authTab, setAuthTab] = useState<"login" | "register">("login"); // Select the requested entry tab on every opening.
  const [authSource, setAuthSource] = useState<"account" | "chat">("account"); // Keep chat-origin authentication on its current surface.
  const [isAuthModalOpen, setAuthModalOpen] = useState(false); // Keep UI-only modal state local.
  const [isAddressModalOpen, setAddressModalOpen] = useState(false); // Keep the existing address-book dialog.
  const pending = useRef<AbortController | null>(null); // Cancel obsolete protected loads.
  const generation = useRef(0); // Prevent responses from a previous account from updating state.
  const cartReady = useRef(false); // Do not erase a saved draft before restoring it.

  const applyAccount = useCallback((value: Account | null): void => { accountRef.current = value; setAccount(value); }, []); // Update the guard and React state together.
  const clearPrivate = useCallback((): void => { generation.current += 1; pending.current?.abort(); setProducts([]); setOrders([]); setAddresses([]); setComplaints([]); setRefunds([]); setDataError(""); setDataLoading(false); setAddressModalOpen(false); }, []); // Clear every protected dataset on account changes.
  const expire = useCallback((): void => { clearPrivate(); applyAccount(null); }, [clearPrivate, applyAccount]); // Preserve only the public cart draft on logout.

  const refresh = useCallback(async (): Promise<void> => { // Refresh scoped records after writes and page focus.
    const owner: Account | null = accountRef.current; // Capture the current authenticated identity.
    if (!owner) return; // Guests have no protected data to load.
    const version: number = generation.current; // Guard account switches while waiting.
    pending.current?.abort(); const controller = new AbortController(); pending.current = controller; // Keep only the newest refresh.
    setDataLoading(true); setDataError(""); // Keep existing records visible while refreshing.
    try { // Apply a complete role-scoped snapshot only after all reads succeed.
      const current: Account = await authApi.me(controller.signal); // Resolve current wallet and role first.
      if (current.role === "customer") { // Never fetch seller data for a customer.
        const [book, history, requests] = await Promise.all([addressApi.list(controller.signal), orderApi.list(controller.signal), complaintApi.list(controller.signal)]); // Fetch independent datasets together.
        if (version !== generation.current || controller.signal.aborted) return; // Ignore a stale account response.
        setAddresses(book.addresses); setOrders(history.orders); setComplaints(requests.complaints); // Apply only backend records.
      } else { // Fetch independent store-scoped endpoints for sellers.
        const [store, inventory, history, requests, transactions] = await Promise.all([sellerApi.store(controller.signal), sellerApi.items(controller.signal), sellerApi.orders(controller.signal), sellerApi.complaints(controller.signal), sellerApi.refunds(controller.signal)]); // Keep refund records independent of local complaint derivation.
        if (version !== generation.current || controller.signal.aborted) return; // Ignore a stale seller response.
        current.store_name = store.name; setProducts(inventory); setOrders(history.orders); setComplaints(requests.complaints); setRefunds(transactions.refunds); // Apply the real store and its datasets.
      } // End role-specific loading.
      if (version === generation.current && !controller.signal.aborted) applyAccount(current); // Refresh the wallet only for the originating account.
    } catch (error: unknown) { if (version === generation.current && !(error instanceof DOMException && error.name === "AbortError")) setDataError(error instanceof Error ? error.message : "Cannot load backend records."); } // Keep failures distinct from empty data.
    finally { if (version === generation.current && !controller.signal.aborted) setDataLoading(false); } // Do not clear a newer request's spinner.
  }, [applyAccount]); // Use refs so refresh does not depend on mutable arrays.

  useEffect(() => { // Restore only a verified token-backed profile.
    const controller = new AbortController(); // Stop restoration when the provider unmounts.
    window.addEventListener("cd:unauthorized", expire); // Clear all protected state on expiry.
    if (accessToken()) void authApi.me(controller.signal).then((value) => { if (!controller.signal.aborted) applyAccount(value); }).catch((error: unknown) => { if (!(error instanceof DOMException && error.name === "AbortError")) { setAccessToken(null); expire(); } }).finally(() => { if (!controller.signal.aborted) setAuthLoading(false); }); // Never trust a local mock account.
    else setAuthLoading(false); // Guests can browse immediately.
    return (): void => { controller.abort(); pending.current?.abort(); window.removeEventListener("cd:unauthorized", expire); }; // Release request ownership.
  }, [applyAccount, expire]); // Mount once per provider lifetime.
  useEffect(() => { if (account?.account_id) void refresh(); }, [account?.account_id, refresh]); // Load records after successful restoration or login.
  useEffect(() => { // Refresh when returning from another browser window or seller session.
    const focus = (): void => { if (document.visibilityState === "visible") void refresh(); }; // Avoid work for hidden pages.
    window.addEventListener("focus", focus); document.addEventListener("visibilitychange", focus); // Support both desktop focus and tab visibility.
    return (): void => { window.removeEventListener("focus", focus); document.removeEventListener("visibilitychange", focus); }; // Remove event listeners.
  }, [refresh]); // Keep one listener pair.
  useEffect(() => { // Restore a draft by refreshing its public item identifier.
    let active = true; // Ignore a late restoration after unmount.
    let draft: { item_id?: number; quantity?: number } | null = null; // Never restore prices or stock as authority.
    try { draft = JSON.parse(localStorage.getItem(CART_KEY) || "null") as { item_id?: number; quantity?: number } | null; } catch { localStorage.removeItem(CART_KEY); } // Discard malformed drafts.
    if (draft?.item_id) void catalogApi.item(draft.item_id).then((item) => { if (active) setCartItem({ item_id: item.item_id, store_id: item.store_id, store_name: item.store_name || "", name: item.name, quantity: Math.max(1, Math.floor(draft?.quantity || 1)), unit_price_vnd: item.current_price_vnd, img: item.img }); }).catch(() => { if (active) localStorage.removeItem(CART_KEY); }).finally(() => { cartReady.current = true; }); // Keep only validated public catalog data.
    else cartReady.current = true; // An empty browser starts with no item.
    return (): void => { active = false; }; // Stop stale draft restoration.
  }, []); // Restore once.
  useEffect(() => { if (!cartReady.current) return; if (cartItem) localStorage.setItem(CART_KEY, JSON.stringify({ item_id: cartItem.item_id, quantity: cartItem.quantity })); else localStorage.removeItem(CART_KEY); }, [cartItem]); // Persist only item selection and quantity.

  const login = async (email: string, password: string, role: AccountRole): Promise<Account> => { const result = await authApi.login(email, password, role); clearPrivate(); setAccessToken(result.access_token); applyAccount(result.account); return result.account; }; // Replace local passwordless authentication.
  const register = async (name: string, email: string, password: string, role: AccountRole, storeName?: string): Promise<Account> => { const result = await authApi.register({ name, email, password, ...(role === "seller" ? { store_name: storeName } : {}) }, role); clearPrivate(); setAccessToken(result.access_token); applyAccount(result.account); return result.account; }; // Keep the initial wallet server-managed.
  const logout = async (): Promise<void> => { const confirmation = authApi.logout(); setAccessToken(null); expire(); await confirmation.catch(() => undefined); }; // Clear the tab immediately even when the backend sleeps.
  const mutate = async <T,>(operation: () => Promise<T>): Promise<T> => { const result = await operation(); await refresh(); return result; }; // Refresh after success without retrying a committed write.
  const defaultAddress = useMemo(() => addresses.find((address) => address.is_default) || null, [addresses]); // Derive only presentation state locally.
  const value: StoreContextValue = { // Keep existing page responsibilities stable.
    account, authLoading, dataLoading, dataError, refresh, login, register, logout, isAuthModalOpen, authTab, authSource, openAuthModal: (options = {}): void => { setAuthTab(options.tab || "login"); setAuthSource(options.source || "account"); setAuthModalOpen(true); }, closeAuthModal: (): void => setAuthModalOpen(false), // Share authentication and loading state.
    products, createItem: (body): Promise<Product> => mutate(() => sellerApi.createItem(body)), updateItem: async (id, body): Promise<void> => { await mutate(() => sellerApi.updateItem(id, body)); }, deleteItem: async (id): Promise<void> => { await mutate(() => sellerApi.deleteItem(id)); }, // Maintain actual seller inventory.
    cartItem, selectCartItem: (item): void => setCartItem(item), updateCartQuantity: (quantity): void => setCartItem((item) => item ? { ...item, quantity: Math.max(1, Math.floor(quantity)) } : null), clearCart: (): void => setCartItem(null), // Keep the cart a browser draft.
    orders, createOrder: (body): Promise<OrderRecord> => mutate(() => orderApi.create(body)), payOrder: async (id): Promise<void> => { await mutate(() => orderApi.pay(id)); }, cancelOrder: async (id): Promise<void> => { await mutate(() => orderApi.cancel(id)); }, updateOrderStatus: async (id, status): Promise<void> => { await mutate(() => sellerApi.advance(id, status)); }, // Use server-authorized order transitions.
    addresses, defaultAddress, addAddress: async (body): Promise<void> => { await mutate(() => addressApi.create(body)); }, updateAddress: async (id, body): Promise<void> => { await mutate(() => addressApi.update(id, body)); }, deleteAddress: async (id): Promise<void> => { await mutate(() => addressApi.remove(id)); }, setDefaultAddress: async (id): Promise<void> => { await mutate(() => addressApi.default(id, true)); }, unsetDefaultAddress: async (id): Promise<void> => { await mutate(() => addressApi.default(id, false)); }, // Scope address mutations on the backend.
    isAddressModalOpen, openAddressModal: (): void => { if (accountRef.current?.role === "customer") setAddressModalOpen(true); else { setAuthTab("login"); setAuthSource("account"); setAuthModalOpen(true); } }, closeAddressModal: (): void => setAddressModalOpen(false), // Require customer login before address use.
    complaints, refunds, submitComplaint: async (body): Promise<void> => { await mutate(() => complaintApi.create(body)); }, reviewComplaint: async (id, decision): Promise<void> => { await mutate(() => sellerApi.review(id, decision)); }, // Keep refund approvals and wallet credit in backend transactions.
  }; // End context value.
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>; // Preserve the existing component tree.
} // End shared provider.
export function useStore(): StoreContextValue { const value = useContext(StoreContext); if (!value) throw new Error("useStore requires StoreProvider."); return value; } // Keep consumption typed.
