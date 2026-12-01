import { readChatImage, MAX_IMAGES, type ChatImage } from "../lib/chatImages"; // Share attachment policy across both chat views.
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
import type { ThinkingMode } from "../types/optimaval"; // Preserve existing graph choices.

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
  images: ChatImage[];
  setImages: Dispatch<SetStateAction<ChatImage[]>>;
  addImages: (files: File[]) => Promise<void>;
  imageError: string;
  imagesPending: boolean;
  draft: string;
  setDraft: Dispatch<SetStateAction<string>>;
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
  const [images, setImages] = useState<ChatImage[]>([]); // Keep attachments out of browser storage.
  const [imageError, setImageError] = useState<string>(""); // Preserve useful attachment failures.
  const [imagesPending, setImagesPending] = useState<boolean>(false); // Lock sending while bytes are being read.
  const imageGeneration = useRef<number>(0); // Reject callbacks from discarded drafts.
  const readingImages = useRef<boolean>(false); // Prevent overlapping file batches.
  const clearImages = (): void => {
    imageGeneration.current += 1;
    setImages([]);
    setImageError("");
    setImagesPending(false);
    readingImages.current = false;
  }; // Invalidate pending reads on account or selection changes.
  const addImages = async (files: File[]): Promise<void> => {
    // Apply one policy to picker, paste, and drop.
    if (!files.length || readingImages.current) return; // Read a single ordered batch.
    if (images.length + files.length > MAX_IMAGES) {
      setImageError("Attach up to 4 images per message.");
      return;
    } // Keep the existing draft.
    const generation: number = imageGeneration.current; // Bind the result to this draft.
    readingImages.current = true;
    setImagesPending(true);
    setImageError(""); // Show preparation progress.
    try {
      const incoming: ChatImage[] = await Promise.all(files.map(readChatImage));
      if (generation === imageGeneration.current)
        setImages((current): ChatImage[] => [...current, ...incoming]);
    } catch (error: unknown) {
      // Commit only a fully valid batch.
      if (generation === imageGeneration.current)
        setImageError(
          error instanceof Error ? error.message : "Could not read the images.",
        );
    } finally {
      // Retain text and previous images.
      if (generation === imageGeneration.current) {
        readingImages.current = false;
        setImagesPending(false);
      }
    } // Never unlock a later draft's read.
  }; // End attachment preparation.
  const [draft, setDraft] = useState<string>(""); // Preserve the same unsent text during view transfer.
  const [thinking, setThinking] = useState<ThinkingMode>("off"); // Preserve the existing initial thinking setting.
  const [sending, setSending] = useState<boolean>(false); // Retain handshake state during view transfer.
  const previousAccount = useRef<number | undefined>(account?.account_id); // Keep panel visibility across a login from chat.
  const sharedLocation = useAgentLocation(account?.account_id); // Location has the same account boundary as conversation state.
  const onSelect = useCallback(
    (id?: string): void => {
      setThreadId(id);
      if (!id) {
        setDraft("");
        clearImages();
      } // Deleting the selected conversation must also discard its unsent draft.
      if (currentPath.current.startsWith("/optimaval/chat"))
        navigate(id ? `/optimaval/chat/${id}` : "/optimaval/chat");
    },
    [navigate],
  ); // A compact send must never navigate the storefront.
  const select = (id?: string): void => {
    setDraft("");
    clearImages();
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
        clearImages();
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
    clearImages();
    setThinking("off");
    setSending(false);
    if (
      priorAccount !== undefined &&
      currentPath.current.startsWith("/optimaval/chat")
    )
      navigate("/optimaval/chat", { replace: true }); // Remove the previous account's conversation link on logout or switching accounts.
  }, [account?.account_id, navigate]); // Never show one account's private state in another session.
  const openPanel = (): void => { // Reopen the same account-scoped conversation.
    setEnabled(true); // Load the shared native controller on demand.
    setOpen(true); // Every conversation uses the same protected graph.
  }; // Closing or reopening does not reset the draft.
  useEffect(
    () => (): void => {
      imageGeneration.current += 1;
    },
    [],
  ); // Reject file reads after unmount.
  const value: Session = {
    chat: previousAccount.current === account?.account_id ? chat : null,
    threadId,
    open,
    openPanel,
    closePanel: (): void => setOpen(false),
    select,
    images,
    setImages,
    addImages,
    imageError,
    imagesPending,
    draft,
    setDraft,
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
