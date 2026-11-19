// Single source of truth for /api/state + a tiny pub/sub + adaptive polling.
import { get } from "./api.js";

let last = null;
const listeners = new Set();
const errorListeners = new Set();

export const store = {
    get state() { return last; },
    subscribe(fn) { listeners.add(fn); if (last) fn(last); return () => listeners.delete(fn); },
    onError(fn) { errorListeners.add(fn); },

    /** lite=true skips the heavy parts (history, speed, strategies) - used by the analytics page. */
    async refresh(lite = false) {
        try {
            last = await get("state", lite ? { lite: 1 } : undefined);
            listeners.forEach(fn => fn(last));
        } catch (e) {
            console.error(e);
            errorListeners.forEach(fn => fn(e, last !== null));
        }
        return last;
    },
};

/** Run ``fn`` repeatedly; the delay is re-evaluated after every run (2 s while the bot runs, 12 s otherwise). */
export function poll(fn, delayMs) {
    const tick = async () => {
        try { await fn(); } finally { setTimeout(tick, typeof delayMs === "function" ? delayMs() : delayMs); }
    };
    tick();
}

export const fastWhenRunning = () => (last && last.running ? 2000 : 12000);
