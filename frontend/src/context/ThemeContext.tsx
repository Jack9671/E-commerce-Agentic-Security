import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react"; // Share one appearance preference across the site.

type Theme = "light" | "dark"; // Offer the requested white and black themes.
type ThemeValue = { theme: Theme; toggleTheme: () => void }; // Keep the setting simple and explicit.
const ThemeContext = createContext<ThemeValue | null>(null); // Require one application-level provider.

export function ThemeProvider({
  children,
}: {
  children: ReactNode;
}): ReactNode {
  // Preserve appearance through route and account changes.
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "dark" ? "dark" : "light",
  ); // Reuse the pre-render bootstrap choice.
  useEffect((): void => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("cd_theme_v1", theme);
    } catch {
      /* The theme still works when storage is unavailable. */
    }
  }, [theme]); // Save only a non-sensitive preference.
  return (
    <ThemeContext.Provider
      value={{
        theme,
        toggleTheme: (): void =>
          setTheme(
            (current: Theme): Theme => (current === "light" ? "dark" : "light"),
          ),
      }}
    >
      {children}
    </ThemeContext.Provider>
  ); // Reuse one toggle everywhere.
} // End theme provider.

export function useTheme(): ThemeValue {
  // Read the shared appearance controls.
  const value: ThemeValue | null = useContext(ThemeContext); // Keep configuration errors visible during development.
  if (value === null) throw new Error("ThemeProvider is required."); // Avoid silently independent theme states.
  return value; // Return the current theme and toggle.
} // End theme hook.
