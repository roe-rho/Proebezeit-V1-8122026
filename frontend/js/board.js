// Corkboard rendering (docs/04 §7). Cards are keyed by id so a move can slide (FLIP, ≤ 200 ms).
import { h, icon, clear, reducedMotion } from "./dom.js";
import { fmt1 } from "./format.js";

const SIZE_NAME = { S: "Small card", M: "Medium card", L: "Large card" };

const MAX_VISIBLE = 4;
const ROT = [-0.6, 0.5, -0.3, 0.8]; // degrees, fixed list (DESIGN.md: never more than 1°)
const WORKER_WORDS = {
  busy: "busy", swarming: "swarming", held: "held (keeps a card in a handoff freeze)", wip_capped: "idle, home column at WIP limit",
  starved: "starved, nothing to pull", no_work_left: "idle, no work left",
};
const out = (milli) => `${(1000 / milli).toFixed(1)}x`;

export class Board {
  constructor(root, { onCard, onMore, onSeat, onRename }) {
    this.root = root;
    this.onCard = onCard;
    this.onMore = onMore;
    this.onSeat = onSeat;
    this.onRename = onRename;
    this.cardEls = new Map();
    this.run = null;
  }

  title(id) {
    const t = this.run.titles;
    return t.length ? t[(id - 1) % t.length] : `Work item ${id}`;
  }

  empty(message) {
    this.run = null;
    this.cardEls.clear();
    clear(this.root);
    this.root.style.removeProperty("grid-template-columns");
    this.root.style.setProperty("--cols", "1");
    this.root.append(h("div", { class: "empty-board" }, h("p", { text: message })));
  }

  // Before the first run: the columns from the setup editor, no cards, no seats, and a note.
  skeleton(columns, message) {
    this.mount({ columns, titles: [] });
    for (const c of columns) this.cols.get(c.id).wip.textContent = `– / ${c.wip_limit}`;
    for (const id of ["backlog", "done"]) this.cols.get(id).wip.textContent = "–";
    for (const col of this.cols.values()) col.heading.querySelector("button")?.setAttribute("disabled", "");
    this.root.append(h("div", { class: "idle-note", role: "status" }, h("p", { text: message })));
    this.run = null; // render() ignores frames until a real run is mounted
  }

  // Backlog and Done are fixed ends; the stages in between come from the setup editor.
  mount(run) {
    this.run = run;
    this.cardEls.clear();
    clear(this.root);
    this.root.style.removeProperty("grid-template-columns");
    this.root.style.setProperty("--cols", String(run.columns.length + 2));
    this.cols = new Map();
    this.pens = new Map(run.columns.map((c) => [c.id, c.pen]));
    const make = (c, isStage) => {
      const wip = h("span", { class: "wip num" });
      const workers = h("div", { class: "workers" });
      const cards = h("div", { class: "cards" });
      const pen = c.pen === "plain" ? "plain" : `pen-${c.pen}`;
      const name = h("span", { class: "hl", text: c.label });
      const heading = isStage
        ? h("h2", {}, h("button", { class: "rename", type: "button", title: "Click to rename (the run stays the same)",
            "aria-label": `${c.label}, rename stage`, on: { click: () => this.startRename(c.id) } }, name))
        : h("h2", { title: c.label }, name);
      const strip = h("div", { class: `strip ${pen}` }, heading, wip);
      const col = h("div", { class: "col", data: { col: c.id } }, strip, workers, cards);
      this.root.append(col);
      this.cols.set(c.id, { wip, workers, cards, label: c.label, strip, heading, name });
    };
    make({ id: "backlog", label: "Backlog", pen: "plain" }, false);
    for (const c of run.columns) make(c, true);
    make({ id: "done", label: "Done", pen: "plain" }, false);
  }

  setLabel(id, label) {
    const col = this.cols && this.cols.get(id);
    if (!col) return;
    col.label = label;
    col.name.textContent = label;
    col.heading.querySelector("button")?.setAttribute("aria-label", `${label}, rename stage`);
  }

  // Inline rename: Enter or leaving the field saves, Esc cancels. Display only, no re-run.
  startRename(id) {
    const col = this.cols.get(id);
    const btn = col.heading.querySelector("button");
    const input = h("input", { class: "rename-input", type: "text", value: col.label, maxlength: 40,
      "aria-label": `New name for ${col.label}` });
    let done = false;
    const finish = (save) => {
      if (done) return;
      done = true;
      const v = input.value.replace(/\s+/g, " ").trim();
      input.replaceWith(btn);
      if (save && v && v !== col.label) this.onRename(id, v);
      btn.focus();
    };
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(false); }
    });
    input.addEventListener("blur", () => finish(true));
    btn.replaceWith(input);
    input.focus();
    input.select();
  }

  // ---------------------------------------------------------------- per frame
  render(frame, animate) {
    if (!this.run) return;
    const before = new Map();
    const slide = animate && !reducedMotion();
    if (slide) for (const [id, el] of this.cardEls) if (el.isConnected) before.set(id, el.getBoundingClientRect());

    const seen = new Set();
    // Backlog and Done: counts + first / last 4 cards (server-side, docs/04 overflow rule)
    this.fillColumn("backlog", frame.backlog.top, frame.backlog.n, `${frame.backlog.n}`, false, frame, seen);
    this.fillColumn("done", frame.done.top, frame.done.n, `${frame.done.n}`, false, frame, seen);
    for (const c of this.run.columns) {
      const list = frame.cols[c.id];
      const [n, lim] = frame.wip[c.id];
      this.fillColumn(c.id, list, list.length, `${n} / ${lim}`, true, frame, seen, n >= lim, n > lim);
      const col = this.cols.get(c.id);
      col.strip.classList.toggle("capped", n >= lim);
      col.strip.title = n >= lim ? `At its WIP limit (${n} / ${lim}): nothing new can be pulled in` : "";
    }
    for (const [id, el] of this.cardEls) if (!seen.has(id)) { el.remove(); this.cardEls.delete(id); }
    this.renderWorkers(frame);

    if (slide) {
      const moved = [];
      for (const [id, el] of this.cardEls) {
        const a = before.get(id);
        if (!a) continue;
        const b = el.getBoundingClientRect();
        const dx = a.left - b.left, dy = a.top - b.top;
        if (Math.abs(dx) < 1 && Math.abs(dy) < 1) continue;
        el.classList.remove("moving");
        el.style.setProperty("--dx", `${dx}px`);
        el.style.setProperty("--dy", `${dy}px`);
        moved.push(el);
      }
      if (moved.length) {
        void this.root.offsetWidth; // commit the inverted position before transitioning
        for (const el of moved) {
          el.classList.add("moving");
          el.style.setProperty("--dx", "0px");
          el.style.setProperty("--dy", "0px");
        }
      }
    }
  }

  fillColumn(colId, list, total, pill, isStage, frame, seen, full = false, over = false) {
    const col = this.cols.get(colId);
    col.wip.textContent = pill;
    col.wip.classList.toggle("full", full && !over);
    col.wip.classList.toggle("over", over);
    if (over) col.wip.title = "Over the limit: a rework return was sent back"; else col.wip.removeAttribute("title");
    const shown = list.slice(0, MAX_VISIBLE);
    const nodes = shown.map((c) => {
      seen.add(c.id);
      return this.cardEl(c, colId, frame);
    });
    const extra = total - shown.length;
    if (extra > 0) {
      nodes.push(h("button", {
        class: "more", type: "button", text: `+${extra} more`,
        on: { click: () => this.onMore(colId, col.label, isStage ? list : null, total) },
      }));
    }
    col.cards.replaceChildren(...nodes);
  }

  cardEl(c, colId, frame) {
    let el = this.cardEls.get(c.id);
    if (!el) {
      el = h("button", { class: "card", type: "button", data: { id: c.id } });
      el.style.setProperty("--rot", `${ROT[c.id % ROT.length]}deg`);
      el.addEventListener("click", () => this.onCard(Number(el.dataset.id), el));
      el.addEventListener("transitionend", () => el.classList.remove("moving"));
      this.cardEls.set(c.id, el);
    }
    el.classList.toggle("cvlink", !!c.cv);
    el.dataset.col = colId;
    // bottom hairline: only for cards being worked on (solid) or frozen with a held seat (muted)
    const inStage = colId !== "backlog" && colId !== "done";
    el.classList.toggle("st-active", inStage && c.state === "active");
    el.classList.toggle("st-held", inStage && c.state === "done_wait");
    const label = `Card ${c.id}, size ${c.size}, ${this.stateText(c, colId, frame)}`;
    el.setAttribute("aria-label", label);
    el.replaceChildren(
      h("span", { class: "top" }, h("span", { text: `#${c.id}` }), h("span", { class: `size size-${c.size}`, text: c.size, title: SIZE_NAME[c.size] })),
      h("span", { class: "t", text: this.title(c.id) }),
      h("span", { class: "state" }, ...this.stateLine(c, colId, frame)),
    );
    return el;
  }

  seat(id, frame) {
    return frame.workers.find((w) => w.id === id);
  }

  stateLine(c, colId, frame) {
    if (colId === "backlog") return ["waiting"];
    if (colId === "done") return [h("span", { class: "num", text: `lead ${fmt1(c.lead)} h` })];
    if (c.state === "done_wait") {
      // one concept per word: the card is in a handoff freeze, the seat that keeps it is held
      return [h("span", { class: "tag freeze" }, icon("i-pause"), `freeze ${fmt1(c.wait)} h`),
        c.worker ? `${c.worker} held` : "no seat held"];
    }
    if (c.state === "blocked") {
      return [h("span", { class: "tag blocked" }, icon("i-block"), "blocked (external)"), c.worker ? `${c.worker} waits` : null];
    }
    const parts = [];
    if (c.rework) parts.push(h("span", { class: "tag rework" }, icon("i-back"), `rework · attempt ${c.attempt + (c.state === "active" ? 0 : 1)}`));
    if (c.state === "active") {
      const w = this.seat(c.worker, frame);
      const speed = w && w.factor_milli !== 1000 ? ` (${out(w.factor_milli)})` : "";
      if (w && w.state === "swarming") parts.push(h("span", { class: "mini", "aria-hidden": "true" }), `${c.worker} swarming${speed}`);
      else parts.push(`${c.worker} working${speed}`);
    } else if (!c.rework) parts.push("waiting");
    return parts;
  }

  stateText(c, colId, frame) {
    if (colId === "backlog") return "waiting in backlog";
    if (colId === "done") return `done, lead ${fmt1(c.lead)} hours`;
    const w = c.worker ? this.seat(c.worker, frame) : null;
    return { queued: c.rework ? "rework, waiting" : "waiting",
      active: `${w && w.state === "swarming" ? "swarming" : "worked on"} by ${c.worker}`,
      done_wait: `in a handoff freeze for ${fmt1(c.wait)} hours, ${c.worker || "no seat"} held`,
      blocked: "blocked by an external dependency" }[c.state] || c.state;
  }

  renderWorkers(frame) {
    const byCol = new Map();
    for (const w of frame.workers) {
      if (!byCol.has(w.col)) byCol.set(w.col, []);
      byCol.get(w.col).push(w);
    }
    for (const c of this.run.columns) {
      const col = this.cols.get(c.id);
      const ws = byCol.get(c.id) || [];
      let tagged = false;
      col.workers.replaceChildren(...ws.map((w) => {
        // ring = state (solid busy, dashed swarming, muted idle, amber held); fill = home-stage tint
        const cls = ["av", `home-${this.pens.get(w.home) || "plain"}`];
        if (w.cv) cls.push("cv");
        if (w.state === "busy") cls.push("busy");
        if (w.state === "swarming") cls.push("swarm");
        if (w.state === "held") cls.push("held");
        if (["starved", "wip_capped", "no_work_left"].includes(w.state)) cls.push("idle");
        if (w.home !== c.id) cls.push("away");
        const why = w.state === "held" ? "held" : w.state === "swarming" ? "swarm" : null;
        if (why) tagged = true;
        const words = WORKER_WORDS[w.state] || w.state;
        return h("button", {
          class: cls.join(" "), type: "button", data: { seat: w.id }, title: `${w.id}${w.cv ? " (CV seat)" : ""}: ${words}. Click for details.`,
          "aria-label": `${w.id}${w.cv ? ", CV seat" : ""}, ${words}. Open seat inspector`,
          on: { click: (e) => this.onSeat(w.id, e.currentTarget) },
        }, w.id, why ? h("span", { class: "why", text: why }) : null);
      }));
      col.workers.classList.toggle("tagged", tagged);
    }
  }
}
