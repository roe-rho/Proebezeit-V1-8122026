// Plain-language glossary (header button "Glossary", key "?"). One term per concept, same words
// as the board, the charts and the CSV export.
import { h, $ } from "./dom.js";

export const GLOSSARY = [
  ["Cards", [
    ["Card", "One piece of work, for example a feature or a bug fix. Every card goes Backlog → each stage in order → Done. A card never skips a stage and is never split."],
    ["#12 (card number)", "The card's number. Cards are numbered in the order they leave the Backlog, so #1 starts first."],
    ["S / M / L (size)", "How big the card is. A larger card needs more working time in every stage. The size is fixed when the run starts."],
    ["Status line", "The last line on a card says what is happening to it right now: “waiting”, “S2 working (1.2x)”, “S3 swarming”, “freeze 1.4 h · S1 held”, “blocked (external)” or, in Done, its lead time."],
    ["Waiting", "The card is in the column but nobody works on it yet: all seats of that stage are busy, or the card is still in the Backlog."],
    ["Dark line under a card", "A card with a darker bottom edge is being worked on right now. A frozen card has the amber freeze tag instead."],
    ["Freeze tag", "Amber “freeze 1.4 h” label: the card is finished in this stage, but the next column is full, so it has been waiting this long to move on."],
    ["Blocked tag", "The card waits for something outside the board (e.g. an answer from a customer) for a random time. Nobody can work on it meanwhile."],
    ["Rework tag", "“rework · attempt 2”: the card failed its check and was sent back one stage to be fixed. The number counts the tries in that stage."],
    ["+3 more", "A column shows at most four cards. The button lists the rest."],
  ]],
  ["Seats (S1, S2, …)", [
    ["Seat", "A seat is one person's place on the team. S1, S2, … are the seats, numbered from left to right. A seat works on at most one card at a time. The number of seats in a stage is how many people work there in parallel."],
    ["Home stage", "The stage a seat belongs to. The seat's circle is tinted in that stage's colour, and it normally works only there."],
    ["Synthetic seat", "An ordinary seat that works at base speed (1.0x) and never leaves its home stage. All seats are synthetic unless a demo CV is chosen."],
    ["CV seat", "The one seat whose speed comes from the demo CV profile, i.e. how many months of experience it has in each stage. Marked with a thin plum ring."],
    ["Effective output", "How fast a seat works right now compared with a synthetic seat: 1.0x = base speed, 1.2x = 20 % faster, 0.8x = slower, 0.0x = not working at the moment. Speed is a setting of this simulation, not a judgement of a person."],
    ["Swarming", "When the CV seat has nothing to do at home, it may take a waiting card in a later stage where it has at least 3 months of experience. Only the CV seat does this, and only when “Swarming” is switched on."],
    ["Seat inspector", "Click a seat to see its shares of busy, starved and held time, its current output and the last thing it did."],
  ]],
  ["Seat states (ring on the circle)", [
    ["Busy", "Solid ring. Working on a card in its home stage."],
    ["Swarming", "Dashed ring. Working on a card in a later stage (CV seat only)."],
    ["Held", "Amber ring. The seat finished a card that cannot move on yet (handoff freeze) and keeps it, so it cannot start anything else."],
    ["Starved", "Muted ring. Idle because nothing is waiting in its stage while work still exists further left (upstream)."],
    ["WIP cap", "Idle because its own stage is full and it cannot pull a new card."],
    ["No work left", "Idle because no card can reach this stage any more (near the end of the run)."],
  ]],
  ["The board", [
    ["Backlog", "The fixed first column: all cards that have not started yet. The first stage pulls from it in number order."],
    ["Done", "The fixed last column: finished cards."],
    ["Stage (column)", "One step of the work between Backlog and Done, e.g. Development or Testing. Each stage has a stable id (st_1, st_2, …); renaming it only changes the label, never the run."],
    ["Custom stage", "A stage with your own name and colour. It has no stage type, so the demo CV has no experience for it: the CV seat works there at the newcomer speed and never swarms into it."],
    ["Pull", "A card only moves when the next column has a free place. Nobody pushes work forward."],
    ["WIP limit", "The most cards a stage may hold at the same time, counting waiting, in work and frozen cards. Shown as “3 / 4” in the column header, which gets an amber border when the stage is full."],
    ["Handoff freeze", "A card that is finished in its stage but cannot move because the next column is full. It keeps its place and its seat (see Held)."],
    ["Rework chance", "The chance that a finished card is sent back to the stage directly before, e.g. 20 % from Testing back to Development."],
    ["Seed", "The starting number of the random draws. The same seed and the same board give exactly the same run."],
    ["Topology (topo)", "A short code for the board's shape: stages, WIP limits, seats, rework and CV settings. Names do not change it."],
  ]],
  ["Classic Kanban metrics", [
    ["Lead time", "Hours from the start of the run (card in the Backlog) until the card reaches Done."],
    ["Cycle time", "Hours from the moment the card enters the first stage until it reaches Done."],
    ["Throughput", "Finished cards per hour so far."],
    ["WIP", "Number of cards inside the stages right now. Avg WIP is the average over time."],
    ["WIP age", "How long a card that is not finished yet has been inside the stages."],
    ["Flow efficiency", "Working time ÷ lead time of finished cards. 30 % means the card was worked on for 30 % of its life and waited the rest."],
    ["Percentiles (p50 / p85 / p95)", "p85 = 85 % of the finished cards took this long or less. Teams use it as a service level expectation (SLE)."],
    ["Time in column", "Average hours a card spends in one stage, in all states together."],
    ["Cumulative flow (CFD)", "Stacked count of cards per column over time. A band that gets wider means a queue is building up there."],
    ["Little's law", "Avg WIP = throughput × avg cycle time over a whole run. Used here as a check that the numbers fit together."],
    ["Percentile line colours", "Every chart uses the same four lines: 50 % orange (a coin flip), 70 % olive, 85 % green and solid (the SLE), 95 % teal. Warm = less sure, cool = surer."],
    ["Throughput histogram", "How many 8-hour blocks finished 0, 1, 2, … cards. A wide spread means delivery is uneven."],
  ]],
  ["Forecasting", [
    ["Monte Carlo forecast", "10,000 random trials that replay this run's throughput so far, block by block. It shows the spread the past allows, not a promise."],
    ["How many", "How many cards will be finished in the next N blocks of 8 h? Read “85 %: at least 4 cards” as: in 85 % of the trials, 4 or more cards were done."],
    ["When", "How long until the next N cards are done? Read “85 %: within 40 h” as: in 85 % of the trials they were done within 40 hours."],
    ["Likelihood", "The share of trials that reached the result. Higher likelihood = later date (When) or fewer cards (How many)."],
    ["Actual", "The plum line: what really happened later in this simulated run, to compare the forecast with."],
  ]],
  ["Measures of this study", [
    ["S_up · starved", "Share of all seat time in which seats had nothing to pull. High = seats wait for work from upstream."],
    ["Handoff freeze (card-h)", "Total hours that finished cards spent frozen, waiting for a free place in the next column."],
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
