// Display formatting only. All numbers come from the server; nothing is computed here.
export const fmt1 = (x) => (x === null || x === undefined ? "–" : Number(x).toFixed(1));
export const fmt2 = (x) => (x === null || x === undefined ? "–" : Number(x).toFixed(2));
export const pct = (x) => (x === null || x === undefined ? "–" : (Number(x) * 100).toFixed(0));
export const int = (x) => (x === null || x === undefined ? "–" : Math.round(Number(x)).toLocaleString("en"));
