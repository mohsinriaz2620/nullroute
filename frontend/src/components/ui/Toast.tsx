import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

interface ToastItem {
  id: number;
  message: string;
  kind: "info" | "error";
}

interface ToastContextValue {
  notify: (message: string, kind?: "info" | "error") => void;
}

const ToastContext = createContext<ToastContextValue>({ notify: () => {} });

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const notify = useCallback((message: string, kind: "info" | "error" = "info") => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, kind }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }, []);

  return (
    <ToastContext.Provider value={{ notify }}>
      {children}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2" aria-live="polite">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={`flex items-center gap-2 rounded-md border px-3.5 py-2.5 font-mono text-xs font-semibold shadow-xl ${
              t.kind === "error"
                ? "border-rose-500/50 bg-rose-950 text-rose-200"
                : "border-cyan-400/50 bg-slate-950 text-cyan-200"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                t.kind === "error" ? "bg-rose-500" : "bg-cyan-400"
              }`}
            />
            {t.message}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
