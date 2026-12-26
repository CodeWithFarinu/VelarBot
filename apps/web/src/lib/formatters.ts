export const num = (
  v: number | null | undefined,
  digits: number = 2,
): string => {
  if (v === null || v === undefined || Number.isNaN(+v)) return "–";
  return (+v).toFixed(digits);
};

export const signed = (
  v: number | null | undefined,
  digits: number = 2,
): string => {
  if (v === null || v === undefined || Number.isNaN(+v)) return "–";
  return (+v >= 0 ? "+" : "") + (+v).toFixed(digits);
};

export const pnlClass = (v: number | string | null | undefined): string => {
  return (+v! || 0) >= 0 ? "text-emerald-400" : "text-rose-400";
};

export function duration(sec: number | null | undefined): string {
  if (sec === null || sec === undefined || Number.isNaN(+sec)) return "–";
  sec = Math.round(sec);
  if (sec >= 86400)
    return (
      Math.floor(sec / 86400) + "d " + Math.floor((sec % 86400) / 3600) + "h"
    );
  if (sec >= 3600)
    return Math.floor(sec / 3600) + "h " + Math.floor((sec % 3600) / 60) + "m";
  if (sec >= 60) return Math.floor(sec / 60) + "m";
  return sec + "s";
}

export const dur = (t: number | null | undefined): string => {
  if (t === null || t === undefined || Number.isNaN(+t)) return "–";
  t = Math.round(t);
  return t >= 3600
    ? Math.floor(t / 3600) + "h " + Math.floor((t % 3600) / 60) + "m"
    : Math.floor(t / 60) + "m " + (t % 60) + "s";
};

export const money = (v: number | null | undefined): string => {
  if (v === null || v === undefined || Number.isNaN(+v)) return "–";
  return (+v).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

export const pct = (v: number | null | undefined): string => {
  if (v === null || v === undefined || Number.isNaN(+v)) return "–";
  return num(v, 1) + "%";
};
