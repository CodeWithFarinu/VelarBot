import { initShell } from "./shell.js";
import { store, poll, fastWhenRunning } from "../core/store.js";
import { renderPipeline } from "../features/pipeline.js";
import { renderKpis } from "../features/kpis.js";
import { renderPositions, initPositions } from "../features/positions.js";
import { renderHistory } from "../features/history.js";
import { renderSpeed } from "../features/speed.js";
import { initLogs, refreshLogs } from "../features/logs.js";
import { initStrategies, loadStrategies } from "../features/strategies.js";

initShell();
initPositions();
initLogs();
initStrategies();

store.subscribe(s => {
    renderPipeline(s);
    renderKpis(s);
    renderPositions(s);
    renderHistory(s);
    renderSpeed(s);
});

poll(refreshLogs, fastWhenRunning);
poll(loadStrategies, 15000);
