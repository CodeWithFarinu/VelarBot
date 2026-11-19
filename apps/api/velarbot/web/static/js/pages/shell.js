// Behaviour shared by every page: modal, header controls, status pill, alerts, state polling.
import { initModal } from "../core/ui.js";
import { store, poll, fastWhenRunning } from "../core/store.js";
import { initControls, renderPill, renderConnectionLost } from "../features/controls.js";
import { initAlerts } from "../features/alerts.js";

/** @param {{lite?: boolean}} opts lite=true -> poll the lightweight /api/state?lite=1 */
export function initShell({ lite = false } = {}) {
    initModal();
    initControls({ lite });
    initAlerts();
    store.subscribe(renderPill);
    store.onError(renderConnectionLost);
    poll(() => store.refresh(lite), fastWhenRunning);
}
