import pandas as pd

df_week = pd.read_csv("weekly_2025_summary.csv")
print("=" * 85)
print(" 2025 WEEKLY PERFORMANCE AUDIT SUMMARY (52 WEEKS)")
print("=" * 85)
print(f"Total trading weeks: {len(df_week)}")
positive_weeks = df_week[df_week["net_profit"] > 0]
negative_weeks = df_week[df_week["net_profit"] < 0]
print(
    f"Winning weeks: {len(positive_weeks)} ({len(positive_weeks) / len(df_week) * 100:.1f}%)"
)
print(
    f"Losing weeks:  {len(negative_weeks)} ({len(negative_weeks) / len(df_week) * 100:.1f}%)"
)
print(f"Average weekly net profit: ${df_week['net_profit'].mean():.2f}")
print(
    f"Best week:     {df_week.loc[df_week['net_profit'].idxmax()]['week']} -> ${df_week['net_profit'].max():.2f} (+{df_week['net_profit'].max() / 1000.0 * 100:.1f}%)"
)
print(
    f"Worst week:    {df_week.loc[df_week['net_profit'].idxmin()]['week']} -> ${df_week['net_profit'].min():.2f} ({df_week['net_profit'].min() / 1000.0 * 100:.1f}%)"
)
print("-" * 85)
print("Top 10 strongest weeks:")
for _, r in df_week.sort_values("net_profit", ascending=False).head(10).iterrows():
    print(
        f"  Week {r['week']}: Net ${r['net_profit']:>+7.2f} | WR: {r['win_rate']:>5.1f}% | Pips: {r['total_pips']:>+8.1f} | Trades: {int(r['trades'])}"
    )
print("=" * 85)
