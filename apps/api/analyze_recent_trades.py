import json
from collections import defaultdict
from pathlib import Path

var_dir = Path("apps/api/var")
db_file = var_dir / "trade_learning_db.json"
ticket_file = var_dir / "ticket_initial_risk.json"

if not db_file.exists():
    print("DB file not found")
    exit(1)

with open(db_file, "r", encoding="utf-8") as f:
    data = json.load(f)

trades = data.get("trades", [])
print(f"Total historical trades in learning database: {len(trades)}")

ticket_risks = {}
if ticket_file.exists():
    with open(ticket_file, "r", encoding="utf-8") as f:
        ticket_risks = json.load(f)

# Sort trades by close_time
trades_by_day = defaultdict(list)
for t in trades:
    ct = t.get("close_time", "")
    day = ct[:10] if ct else "unknown"
    trades_by_day[day].append(t)

print("\n--- PERFORMANCE BY DAY ---")
for day in sorted(trades_by_day.keys()):
    day_trades = trades_by_day[day]
    wins = [t for t in day_trades if t.get("outcome") == "WIN"]
    losses = [t for t in day_trades if t.get("outcome") == "LOSS"]
    total_pnl = sum(t.get("profit", 0.0) or 0.0 for t in day_trades)
    wr = (len(wins) / len(day_trades) * 100) if day_trades else 0
    print(
        f"Day: {day:<12} | Trades: {len(day_trades):<3} | Wins: {len(wins):<3} | Losses: {len(losses):<3} | WinRate: {wr:>5.1f}% | Net PnL: ${total_pnl:>7.2f}"
    )

# Detail for Nov 22, Nov 23, and Nov 24
target_days = [d for d in trades_by_day.keys() if d >= "2026-11-20"]
print("\n--- DETAILED TRADE LOG (NOV 20 - NOV 24) ---")
for day in sorted(target_days):
    print(f"\n=== DATE: {day} ===")
    for t in trades_by_day[day]:
        tk = str(t.get("ticket"))
        risk_info = ticket_risks.get(tk, {})
        sym = t.get("symbol", "")
        strat = t.get("strategy", "")
        dir_ = t.get("direction", "")
        prof = t.get("profit", 0.0) or 0.0
        outc = t.get("outcome", "")
        reason = t.get("reason", "")
        diag = t.get("loss_diagnosis", "")
        ct = t.get("close_time", "")
        ent = risk_info.get("entry", t.get("entry_price", 0.0))
        sl = risk_info.get("initial_sl", 0.0)
        risk_m = risk_info.get("initial_risk_money", 0.0)
        print(
            f"  [{ct[11:19]}] Ticket: {tk:<10} | {sym:<7} | {strat:<16} | {dir_:<4} | Profit: ${prof:>6.2f} | Result: {outc:<4} | Reason: {reason} | Entry: {ent} | SL: {sl} | InitialRisk: ${risk_m:.2f} | Diagnosis: {diag}"
        )

# Breakdown by strategy and symbol
strat_perf = defaultdict(lambda: {"trades": 0, "wins": 0, "losses": 0, "pnl": 0.0})
sym_perf = defaultdict(lambda: {"trades": 0, "wins": 0, "losses": 0, "pnl": 0.0})

for t in trades:
    s = t.get("strategy") or "Unknown"
    sym = t.get("symbol") or "Unknown"
    p = t.get("profit", 0.0) or 0.0
    out = t.get("outcome")

    strat_perf[s]["trades"] += 1
    strat_perf[s]["pnl"] += p
    if out == "WIN":
        strat_perf[s]["wins"] += 1
    elif out == "LOSS":
        strat_perf[s]["losses"] += 1

    sym_perf[sym]["trades"] += 1
    sym_perf[sym]["pnl"] += p
    if out == "WIN":
        sym_perf[sym]["wins"] += 1
    elif out == "LOSS":
        sym_perf[sym]["losses"] += 1

print("\n--- ALL-TIME PERFORMANCE BY STRATEGY ---")
for s, stats in sorted(strat_perf.items(), key=lambda x: x[1]["pnl"], reverse=True):
    wr = (stats["wins"] / stats["trades"] * 100) if stats["trades"] else 0
    print(
        f"Strategy: {s:<18} | Trades: {stats['trades']:<4} | WinRate: {wr:>5.1f}% | Net PnL: ${stats['pnl']:>8.2f}"
    )

print("\n--- ALL-TIME PERFORMANCE BY SYMBOL ---")
for sym, stats in sorted(sym_perf.items(), key=lambda x: x[1]["pnl"], reverse=True):
    wr = (stats["wins"] / stats["trades"] * 100) if stats["trades"] else 0
    print(
        f"Symbol: {sym:<9} | Trades: {stats['trades']:<4} | WinRate: {wr:>5.1f}% | Net PnL: ${stats['pnl']:>8.2f}"
    )
