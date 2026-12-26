"use client";

import React, {
  createContext,
  useContext,
  useState,
  useCallback,
  useRef,
} from "react";

interface ToastState {
  show: boolean;
  message: string;
  ok: boolean;
}

interface ModalState {
  show: boolean;
  title: string;
  message: string;
}

interface UIContextType {
  toast: (msg: string, ok?: boolean) => void;
  confirmModal: (title: string, message: string) => Promise<boolean>;
}

const UIContext = createContext<UIContextType | null>(null);

export function UIProvider({ children }: { children: React.ReactNode }) {
  const [toastState, setToastState] = useState<ToastState>({
    show: false,
    message: "",
    ok: true,
  });
  const [modalState, setModalState] = useState<ModalState>({
    show: false,
    title: "",
    message: "",
  });

  const toastTimerRef = useRef<NodeJS.Timeout | null>(null);
  const modalResolverRef = useRef<((value: boolean) => void) | null>(null);

  const toast = useCallback((message: string, ok = true) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToastState({ show: true, message, ok });
    toastTimerRef.current = setTimeout(() => {
      setToastState((prev) => ({ ...prev, show: false }));
    }, 4000);
  }, []);

  const confirmModal = useCallback(
    (title: string, message: string): Promise<boolean> => {
      return new Promise((resolve) => {
        setModalState({ show: true, title, message });
        modalResolverRef.current = resolve;
      });
    },
    [],
  );

  const handleModalClose = useCallback((result: boolean) => {
    setModalState((prev) => ({ ...prev, show: false }));
    if (modalResolverRef.current) {
      modalResolverRef.current(result);
      modalResolverRef.current = null;
    }
  }, []);

  return (
    <UIContext.Provider value={{ toast, confirmModal }}>
      {children}

      {/* Confirmation Modal */}
      {modalState.show && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-cardbg border border-bordercol rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center space-x-3 text-amber-500">
              <i className="fa-solid fa-triangle-exclamation text-2xl"></i>
              <h3 className="font-bold text-base text-white">
                {modalState.title}
              </h3>
            </div>
            <p className="text-sm text-slate-300">{modalState.message}</p>
            <div className="flex justify-end space-x-3 pt-2">
              <button
                type="button"
                onClick={() => handleModalClose(false)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-300 border border-bordercol transition-all"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => handleModalClose(true)}
                className="px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-all shadow-lg shadow-blue-600/30"
              >
                Confirm
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Toast Notification */}
      {toastState.show && (
        <div
          className={`fixed bottom-5 right-5 z-[60] max-w-sm px-4 py-3 rounded-xl text-xs font-semibold shadow-2xl border transition-all ${
            toastState.ok
              ? "bg-emerald-950 text-emerald-300 border-emerald-500/40"
              : "bg-rose-950 text-rose-300 border-rose-500/40"
          }`}
        >
          {toastState.message}
        </div>
      )}
    </UIContext.Provider>
  );
}

export function useUI(): UIContextType {
  const ctx = useContext(UIContext);
  if (!ctx) {
    throw new Error("useUI must be used within a UIProvider");
  }
  return ctx;
}
