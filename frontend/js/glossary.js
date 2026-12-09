// Plain-language glossary (header button "Glossary", key "?"). One term per concept, same words
// as the board, the charts and the CSV export.
import { h, $ } from "./dom.js";

export const GLOSSARY = [
  ["The board", [
    ["Backlog", "Cards that have not started yet. Fixed first column; the first stage pulls from it in number order."],
    ["Done", "Finished cards. Fixed last column."],
    ["Stage (column)", "A step of the work between Backlog and Done, e.g. Development. Each has a stable id (st_1, st_2, …); renaming it changes only the label, never the run."],
    ["Pull", "A card moves only when the next column has a free WIP slot. Nobody pushes work forward."],
    ["WIP limit", "Most cards a stage may hold at once (waiting, in work or frozen). The header gets an amber border when the stage is full."],
    ["Seat", "One worker position (S1, S2, …). Its home stage is where it normally works; the tint of the circle shows that home."],
    ["CV seat", "The one seat whose speed comes from the demo CV profile (months of experience per stage). Marked with a thin plum ring."],
    ["Synthetic seat", "A seat with base speed at its home stage. It never leaves home."],
    ["Swarming", "An idle CV seat with nothing at home pulls its own queued card in a later stage where it is eligible (≥ 3 months). Dashed ring."],
    ["Handoff freeze", "A finished card that cannot move because the next column is full. It keeps its WIP slot. Shown as an amber “freeze” tag on the card."],
    ["Held", "The seat that keeps a frozen card. It cannot start anything else until the card moves on."],
    ["Blocked", "A card waiting on something outside the board for a random time."],
    ["Rework", "A finished card sent back to the stage directly before, with the stage's rework chance."],
    ["Seed", "Starting number of the random draws. Same seed + same topology = exactly the same run."],
    ["Topology (topo)", "Short hash of stages, WIP limits, seats, rework and CV settings. Names are not part of it."],
  ]],
  ["Seat states", [
    ["Busy", "Working on a card at its home stage. Solid ring."],
    ["Swarming", "Working on a card in a later stage (CV seat only). Dashed ring."],
    ["Held", "Keeping a frozen card (see Handoff freeze). Amber ring."],
    ["WIP cap", "Idle because its home stage is full."],
    ["Starved", "Idle because nothing is waiting at home while work still exists upstream. Muted ring."],
    ["No work left", "Idle because no card can reach it any more."],
    ["Effective output", "How fast the seat works right now compared with base speed: 1.0x = base, 1.2x = faster, 0.0x = not working."],
  ]],
  ["Classic Kanban metrics", [
    ["Lead time", "Backlog to Done for one card, in hours (waiting in the Backlog counts)."],
    ["Cycle time", "First stage to Done for one card, in hours."],
    ["Throughput", "Finished cards per hour so far."],
    ["WIP", "Cards inside the stages right now. Avg WIP is the time-weighted average."],
    ["WIP age", "How long a card still in progress has been inside the stages."],
    ["Flow efficiency", "Working time ÷ lead time of finished cards. The rest is waiting, freeze or blocked time."],
    ["Percentiles (p50 / p85 / p95)", "p85 = 85 % of finished cards took this long or less. Used as a service level expectation (SLE)."],
    ["Time in column", "Average hours a card spends in a stage (all states)."],
    ["Cumulative flow (CFD)", "Stacked count of cards per column over time. Wide bands = queues building up."],
    ["Little's law", "Avg WIP = throughput × avg cycle time over a whole run. A check that the numbers fit together."],
  ]],
  ["Measures of this study", [
    ["S_up · starved", "Share of staffed seat time with nothing to pull. High = seats wait for upstream work."],
    ["Handoff freeze (card-h)", "Total hours finished cards spent frozen, waiting for a downstream slot."],
    ["D_CFD (item-h)", "Area between the arrivals line and the Done line of the CFD: all unfinished card-hours added up."],
  ]],
];

export function mountGlossary() {
  const list = $("gl-list");
  const render = (q) => {
    const needle = q.trim().toLowerCase();
    const groups = GLOSSARY.map(([group, terms]) => {
      const hits = terms.filter(([t, d]) => !needle || t.toLowerCase().includes(needle) || d.toLowerCase().includes(needle));
      if (!hits.length) return null;
      return h("section", {}, h("h4", { text: group }),
        h("dl", {}, ...hits.flatMap(([t, d]) => [h("dt", { text: t }), h("dd", { text: d })])));
    }).filter(Boolean);
    list.replaceChildren(...(groups.length ? groups : [h("p", { class: "muted", text: "No term matches." })]));
  };
  $("gl-search").addEventListener("input", (e) => render(e.target.value));
  render("");
}
