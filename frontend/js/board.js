// Corkboard rendering (docs/04 §7). Cards are keyed by id so a move can slide (FLIP, ≤ 200 ms).
import { h, icon, clear, reducedMotion } from "./dom.js";
import { fmt1 } from "./format.js";

const MAX_VISIBLE = 4;
const ROT = [-0.6, 0.5, -0.3, 0.8]; // degrees, fixed list (DESIGN.md: never more than 1°)
const WORKER_WORDS = {
  busy: "busy", swarming: "swarming", held: "held by a frozen card", wip_capped: "idle, column at WIP limit",
  starved: "idle, nothing to pull", no_work_left: "idle, no work left",
};

export class Board {
  constructor(root, { onCard, onMore, onRemove, onAdd }) {
    this.root = root;
    this.onCard = onCard;
    this.onMore = onMore;
    this.onRemove = onRemove;
    this.onAdd = onAdd;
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

  // available: stages of the industry not on the board (for the "Add column" slot)
  mount(run, available = []) {
    this.run = run;
    this.cardEls.clear();
    clear(this.root);
    const stages = run.columns;
    const canAdd = available.length > 0 && stages.length < 6;
    const tracks = [`repeat(${stages.length + 1}, minmax(0, 1fr))`, canAdd ? "112px" : null, "minmax(0, 1fr)"];
    this.root.style.setProperty("grid-template-columns", tracks.filter(Boolean).join(" "));
    this.cols = new Map();
    const make = (c, isStage) => {
      const wip = h("span", { class: "wip num" });
      const workers = h("div", { class: "workers" });
      const cards = h("div", { class: "cards" });
      const pen = c.pen === "plain" ? "plain" : `pen-${c.pen}`;
      const remove = isStage ? h("button", {
        class: "col-x", type: "button", title: `Remove ${c.label}`, "aria-label": `Remove the ${c.label} column`,
        disabled: stages.length <= 1, on: { click: () => this.onRemove(c.id) },
      }, icon("i-x")) : null;
      const col = h("div", { class: "col", data: { col: c.id } },
        h("div", { class: `strip ${pen}` }, h("h2", { title: c.label }, h("span", { class: "hl", text: c.label })), wip, remove),
        workers, cards);
      this.root.append(col);
      this.cols.set(c.id, { wip, workers, cards, label: c.label });
    };
    make({ id: "backlog", label: "Backlog", pen: "plain" }, false);
    for (const c of stages) make(c, true);
    if (canAdd) this.root.append(this.addSlot(available));
    make({ id: "done", label: "Done", pen: "plain" }, false);
  }

  addSlot(available) {
    const menu = h("ul", { class: "add-menu", role: "menu", hidden: true },
      ...available.map((st) => h("li", { role: "none" }, h("button", {
        type: "button", role: "menuitem", on: { click: () => { close(); this.onAdd(st.id); } },
      }, h("span", { class: "pos num", text: String(st.position) }), st.label))));
    const btn = h("button", { class: "add-col", type: "button", "aria-haspopup": "menu", "aria-expanded": "false" },
      icon("i-plus"), "Add column");
    const close = () => { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); };
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = menu.hidden;
      menu.hidden = !open;
      btn.setAttribute("aria-expanded", String(open));
      if (open) menu.querySelector("button")?.focus();
    });
    document.addEventListener("click", (e) => { if (!menu.contains(e.target)) close(); });
    menu.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); btn.focus(); } });
    return h("div", { class: "col add" }, btn, menu);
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
    const label = `Card ${c.id}, size ${c.size}, ${this.stateText(c, colId)}`;
    el.setAttribute("aria-label", label);
    el.replaceChildren(
      h("span", { class: "top" }, h("span", { text: `#${c.id}` }), h("span", { class: "size", text: c.size })),
      h("span", { class: "t", text: this.title(c.id) }),
      h("span", { class: "state" }, ...this.stateLine(c, colId)),
    );
    return el;
  }

  isSwarmHelp(c) {
    const cv = this.run.cv;
    return cv && c.worker === "CV" && c.stage_idx !== null && this.run.columns[c.stage_idx].id !== cv.home;
  }

  stateLine(c, colId) {
    if (colId === "backlog") return ["waiting"];
    if (colId === "done") return [h("span", { class: "num", text: `lead ${fmt1(c.lead)} h` })];
    if (c.state === "done_wait") {
      return [h("span", { class: "tag freeze" }, icon("i-pause"), `freeze ${fmt1(c.wait)} h`)];
    }
    if (c.state === "blocked") {
      return [h("span", { class: "tag blocked" }, icon("i-block"), "blocked (external)")];
    }
    const parts = [];
    if (c.rework) parts.push(h("span", { class: "tag rework" }, icon("i-back"), `rework · attempt ${c.attempt + (c.state === "active" ? 0 : 1)}`));
    if (c.state === "active") {
      if (this.isSwarmHelp(c)) parts.push(h("span", { class: "mini", "aria-hidden": "true" }), "swarming · CV");
      else parts.push(`in progress · ${c.worker}`);
    } else if (!c.rework) parts.push("waiting");
    return parts;
  }

  stateText(c, colId) {
    if (colId === "backlog") return "waiting in backlog";
    if (colId === "done") return `done, lead ${fmt1(c.lead)} hours`;
    return { queued: c.rework ? "rework, waiting" : "waiting", active: `in progress by ${c.worker}`,
      done_wait: `frozen for ${fmt1(c.wait)} hours, waiting for a slot`, blocked: "blocked by an external dependency" }[c.state] || c.state;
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
        const cls = ["av"];
        if (w.cv) cls.push("cv");
        if (w.state === "swarming") cls.push("swarm");
        if (w.state === "held") cls.push("held");
        if (["starved", "wip_capped", "no_work_left"].includes(w.state)) cls.push("idle");
        const why = w.state === "held" ? "held" : w.state === "swarming" ? "swarm" : null;
        if (why) tagged = true;
        return h("span", {
          class: cls.join(" "), title: `${w.id}: ${WORKER_WORDS[w.state] || w.state}`,
          role: "img", "aria-label": `${w.id}${w.cv ? " (CV)" : ""}, ${WORKER_WORDS[w.state] || w.state}`,
        }, w.id, why ? h("span", { class: "why", text: why }) : null);
      }));
      col.workers.classList.toggle("tagged", tagged);
    }
  }
}
