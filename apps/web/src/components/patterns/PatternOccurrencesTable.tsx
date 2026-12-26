"use client";

import React from "react";
import { PatternOccurrence } from "../../lib/types";

interface PatternOccurrencesTableProps {
  occurrences: PatternOccurrence[];
  selectedId: string | null;
  summary: string;
  error: string | null;
  onSelect: (occ: PatternOccurrence) => void;
}

export default function PatternOccurrencesTable({
  occurrences,
  selectedId,
  summary,
  error,
  onSelect,
}: PatternOccurrencesTableProps) {
  return (
    <section className="card results-panel">
      <div className="panel-head">
        <h2>Occurrences</h2>
        <span id="pat-summary" className="muted">
          {summary || "—"}
        </span>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="table-wrap">
        <table className="occ-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Pattern</th>
              <th>Time</th>
              <th>Conf</th>
              <th>Outcome</th>
              <th>R</th>
            </tr>
          </thead>
          <tbody>
            {occurrences.length === 0 ? (
              <tr>
                <td colSpan={6} className="muted py-6 text-center">
                  Run a backtest or live scan to list pattern locations.
                </td>
              </tr>
            ) : (
              occurrences.map((o, idx) => {
                const t = o.confirmation_time
                  ? new Date(o.confirmation_time * 1000)
                      .toISOString()
                      .replace("T", " ")
                      .slice(0, 16)
                  : "—";
                const r =
                  o.r_multiple == null ? "—" : Number(o.r_multiple).toFixed(2);
                const isActive = o.id === selectedId;

                return (
                  <tr
                    key={o.id}
                    onClick={() => onSelect(o)}
                    className={isActive ? "active" : ""}
                  >
                    <td>{idx + 1}</td>
                    <td>{o.pattern}</td>
                    <td>{t}</td>
                    <td>{o.confidence ?? "—"}</td>
                    <td>{o.outcome ?? "—"}</td>
                    <td>{r}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
