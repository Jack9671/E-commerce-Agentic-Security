import {
  createContext,
  lazy,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react"; // Share one session across full and compact chat.
import { useLocation, useNavigate } from "react-router-dom"; // Keep routing outside the native chat transport.
import { useStore } from "./StoreContext"; // Bind private feature state to verified accounts.
import { useAgentLocation } from "../hooks/useAgentLocation"; // Share optional location between both surfaces.
import type { useAgentChat } from "../hooks/useAgentChat"; // Erase the heavy native client import from the storefront bundle.
import type { SecurityMode, ThinkingMode } from "../types/optimaval"; // Preserve existing graph choices.

export type AgentChatController = ReturnType<typeof useAgentChat>; // Use the controller's exact public shape.
export type OptimavalControllerProps = {
  threadId?: string;
  location: string | null;
  prepareLocation: () => Promise<string | null>; // Resolve fresh opted-in coordinates before sending.
  readLocation: () => string | null; // Recheck consent at the moment of transmission.
  onSelect: (id?: string) => void;
  onChange: (chat: AgentChatController) => void;
}; // Keep the lazy bridge independent of presentation.
const Controller = lazy(() => import("../components/OptimavalController")); // Load native SDK code only when chat is first needed.
type Session = {
  chat: AgentChatController | null;
  threadId?: string;
  open: boolean;
  openPanel: () => void;
  closePanel: () => void;
  select: (id?: string) => void;
  draft: string;
  setDraft: Dispatch<SetStateAction<string>>;
  mode: SecurityMode;
  setMode: Dispatch<SetStateAction<SecurityMode>>;
  thinking: ThinkingMode;
  setThinking: Dispatch<SetStateAction<ThinkingMode>>;
  sending: boolean;
  setSending: Dispatch<SetStateAction<boolean>>;
  location: ReturnType<typeof useAgentLocation>;
}; // Keep private data in memory only.
const OptimavalContext = createContext<Session | null>(null); // Require the application-level session owner.

export function OptimavalProvider({
  children,
}: {
  children: ReactNode;
}): ReactNode {
  // Retain the controller when switching chat surfaces.
  const { account } = useStore(); // Reset state whenever verified identity changes.
  const route = useLocation(); // Read direct links and browser back/forward navigation.
  const navigate = useNavigate(); // Navigate only while the full workspace is active.
  const currentPath = useRef<string>(route.pathname);
  currentPath.current = route.pathname; // Keep the selection callback stable during route changes.
  const initialThread: string | undefined = route.pathname.match(
    /^\/optimaval\/chat\/([^/]+)$/,
  )?.[1]; // Restore a direct conversation link.
  const [threadId, setThreadId] = useState<string | undefined>(initialThread); // Own selection independently of the current page.
  const [chat, setChat] = useState<AgentChatController | null>(null); // Receive state from one lazy controller instance.
  const [enabled, setEnabled] = useState<boolean>(
    route.pathname.startsWith("/optimaval"),
  ); // Preserve storefront code splitting.
  const [open, setOpen] = useState<boolean>(false); // Opening chat never changes the storefront route.
  const [draft, setDraft] = useState<string>(""); // Preserve the same unsent text during view transfer.
  const [mode, setMode] = useState<SecurityMode>("secure"); // Full-page new conversations start Secure.
  const [thinking, setThinking] = useState<ThinkingMode>("off"); // Preserve the existing initial thinking setting.
  const [sending, setSending] = useState<boolean>(false); // Retain handshake state during view transfer.
  const lastSecure = useRef<string | undefined>(undefined); // Comparison threads never become Secure implicitly.
  const previousAccount = useRef<number | undefined>(account?.account_id); // Keep panel visibility across a login from chat.
  const sharedLocation = useAgentLocation(account?.account_id); // Location has the same account boundary as conversation state.
  const onSelect = useCallback(
    (id?: string): void => {
      setThreadId(id);
      if (!id) setDraft(""); // Deleting the selected conversation must also discard its unsent draft.
      if (currentPath.current.startsWith("/optimaval/chat"))
        navigate(id ? `/optimaval/chat/${id}` : "/optimaval/chat");
    },
    [navigate],
  ); // A compact send must never navigate the storefront.
  const select = (id?: string): void => {
    setDraft("");
    if (id !== threadId) setChat(null);
    onSelect(id);
  }; // Explicit history changes start a separate draft.
  useEffect((): void => {
    if (!route.pathname.startsWith("/optimaval")) return;
    setEnabled(true);
    if (route.pathname.startsWith("/optimaval/chat")) {
      const id: string | undefined = route.pathname.match(
        /^\/optimaval\/chat\/([^/]+)$/,
      )?.[1];
      if (id !== threadId) {
        setThreadId(id);
        setDraft("");
      }
    }
  }, [route.pathname]); // Reflect deep links without remounting the controller.
  useEffect((): void => {
    if (previousAccount.current === account?.account_id) return;
    const priorAccount: number | undefined = previousAccount.current; // Distinguish restored authentication from a real account change.
    previousAccount.current = account?.account_id;
    const requestedThread: string | undefined = currentPath.current.match(
      /^\/optimaval\/chat\/([^/]+)$/,
    )?.[1]; // Preserve the URL while the initial account is being verified.
    setThreadId(
      priorAccount === undefined && account ? requestedThread : undefined,
    );
    setChat(null);
    setDraft("");
    setMode("secure");
    setThinking("off");
    setSending(false);
    lastSecure.current = undefined;
    if (
      priorAccount !== undefined &&
      currentPath.current.startsWith("/optimaval/chat")
    )
      navigate("/optimaval/chat", { replace: true }); // Remove the previous account's conversation link on logout or switching accounts.
  }, [account?.account_id, navigate]); // Never show one account's private state in another session.
  useEffect((): void => {
    if (
      chat?.thread &&
      chat.thread.thread_id === threadId &&
      chat.thread.metadata?.security_mode !== "comparison" &&
      chat.thread.metadata?.graph_id !== "agent_without_security_control"
    )
      lastSecure.current = threadId;
  }, [chat?.thread, threadId]); // Remember only a confirmed Secure selection.
  const openPanel = (): void => {
    setEnabled(true);
    setMode("secure");
    if (
      chat?.thread?.metadata?.security_mode === "comparison" ||
      chat?.thread?.metadata?.graph_id === "agent_without_security_control"
    ) {
      const previousSecure = chat.threads.find(
        (item): boolean =>
          item.thread_id === lastSecure.current &&
          item.metadata?.security_mode !== "comparison" &&
          item.metadata?.graph_id !== "agent_without_security_control",
      ); // A previously selected Secure conversation may have been deleted.
      select(previousSecure?.thread_id); // Start a new Secure draft when the previous selection no longer exists.
    }
    setOpen(true);
  }; // Compact chat is always Secure.
  const value: Session = {
    chat: previousAccount.current === account?.account_id ? chat : null,
    threadId,
    open,
    openPanel,
    closePanel: (): void => setOpen(false),
    select,
    draft,
    setDraft,
    mode,
    setMode,
    thinking,
    setThinking,
    sending,
    setSending,
    location: sharedLocation,
  }; // Keep all presentation operations explicit.
  return (
    <OptimavalContext.Provider value={value}>
      {children}
      {enabled && account && (
        <Suspense fallback={null}>
          <Controller
            key={account.account_id}
            threadId={threadId}
            location={sharedLocation.value}
            prepareLocation={sharedLocation.prepare}
            readLocation={sharedLocation.read}
            onSelect={onSelect}
            onChange={setChat}
          />
        </Suspense>
      )}
    </OptimavalContext.Provider>
  ); // Closing the panel leaves accepted work and the stream controller alive.
} // End session ownership.

export function useOptimaval(): Session {
  const value: Session | null = useContext(OptimavalContext);
  if (!value) throw new Error("OptimavalProvider is required.");
  return value;
} // Require a single account-scoped controller owner.
