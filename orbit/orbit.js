import {copy} from "./copy.js";
import {setLanguage} from "./control.js";
import {annotate, compare, history, filtered, totals} from "./ledger.js";
import {connectTransfer} from "./handoff.js";

let state = null;
let message = null;
let syncTransfer = () => {};
const drafts = new Map();
const $ = id => document.getElementById(id);

function setStatus(kind, key) {
  const el = $("status");
  if (!key) {
    message = null;
    el.hidden = true;
    delete el.dataset.message;
    el.textContent = "";
    return;
  }
  message = {kind, key};
  el.hidden = false;
  el.dataset.kind = kind;
  el.dataset.message = key;
  el.textContent = copy(key);
}
function setText(id, key) {
  $(id).textContent = copy(key);
}
function applyStaticText() {
  document.title = "Constellation — " + copy("title");
  document.querySelectorAll("[data-i18n]").forEach(el => el.textContent = copy(el.dataset.i18n));
  $("filter-search").placeholder = copy("filter_search");
  if (message) setStatus(message.kind, message.key);
}

function renderFilters() {
  const rows = state ? [...state.current.rows, ...(state.prior?.rows || [])] : [];
  const authors = [...new Set(rows.map(r => r.author))].sort();
  const projects = [...new Set(rows.map(r => r.project).filter(Boolean))].sort();
  const fill = (id, values, allLabel) => {
    const el = $(id);
    if (!el) return;
    const current = el.value;
    el.innerHTML = "";
    const all = document.createElement("option");
    all.value = "";
    all.textContent = allLabel;
    el.appendChild(all);
    for (const v of values) {
      const o = document.createElement("option");
      o.value = v;
      o.textContent = v;
      el.appendChild(o);
    }
    el.value = values.includes(current) ? current : "";
  };
  fill("filter-author", authors, copy("filter_all"));
  fill("filter-project", projects, copy("filter_all"));
  const changeSel = $("filter-change");
  if (changeSel) {
    const cur = changeSel.value;
    changeSel.innerHTML = "";
    const all = document.createElement("option");
    all.value = "";
    all.textContent = copy("filter_all");
    changeSel.appendChild(all);
    for (const v of ["added", "changed", "same", "recorded", "removed"]) {
      const o = document.createElement("option");
      o.value = v;
      o.textContent = copy(v);
      changeSel.appendChild(o);
    }
    changeSel.value = ["added", "changed", "same", "recorded", "removed"].includes(cur)
      ? cur
      : "";
  }
  const labels = {
    "filter-search-label": "filter_search",
    "filter-author-label": "filter_author",
    "filter-project-label": "filter_project",
    "filter-change-label": "filter_change",
    "hide-archived-label": "hide_archived",
  };
  for (const [id, k] of Object.entries(labels)) setText(id, k);
}
function renderTable() {
  const tbody = $("records-body");
  const empty = $("records-empty");
  if (!tbody) return;
  tbody.replaceChildren();
  const labels = [...document.querySelectorAll("#records-table th")].map(el => el.textContent);
  function append(tr) {
    [...tr.children].forEach((td, index) => td.dataset.label = labels[index]);
    tbody.appendChild(tr);
  }
  if (!state) {
    if (empty) {
      empty.hidden = false;
      empty.textContent = copy("no_rows");
    }
    return;
  }
  const filters = {
    hide: $("hide-archived")?.checked || false,
    author: $("filter-author")?.value || "",
    project: $("filter-project")?.value || undefined,
    change: $("filter-change")?.value || "",
    search: $("filter-search")?.value || "",
  };
  const entries = filtered(state, filters);
  const removed = filters.change === "removed"
    ? compare(state.prior, state.current).removed.filter(row =>
      (!filters.author || row.author === filters.author) &&
      (!filters.project || row.project === filters.project) &&
      (!filters.hide || !state.prior.archived.includes(row.author)) &&
      (!filters.search || [row.memory_id, row.author, row.project, ...row.technical_steps, ...row.evidence]
        .join(" ").toLowerCase().includes(filters.search.toLowerCase())))
    : [];
  let shown = entries;
  if (filters.change === "removed") shown = [];
  if (empty)
    empty.hidden =
      shown.length > 0 || (filters.change === "removed" && removed.length > 0);
  if (empty && empty.hidden === false) empty.textContent = copy("no_rows");
  for (const { row, change } of shown) {
    const tr = document.createElement("tr");
    const note = state.current.notes.find((n) => n.id === row.memory_id);
    const cells = [
      row.memory_id,
      row.author,
      row.project,
      row.technical_steps.join("; ") || "—",
      row.evidence.join("; ") || "—",
    ];
    for (const text of cells) {
      const td = document.createElement("td");
      td.textContent = text;
      tr.appendChild(td);
    }
    const changeTd = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = copy(change);
    changeTd.appendChild(badge);
    tr.appendChild(changeTd);
    const noteTd = document.createElement("td");
    if (note) {
      const s = document.createElement("span");
      s.textContent = copy("status_" + note.status) + " · " + note.note;
      noteTd.appendChild(s);
      noteTd.appendChild(document.createElement("br"));
    }
    const form = document.createElement("form");
    form.className = "note-form";
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const sel = form.querySelector("select");
      const input = form.querySelector("input");
      try {
        state = annotate(state, row.memory_id, sel.value, input.value);
        drafts.delete(row.memory_id);
        syncTransfer();
        renderTable();
        setStatus("ok", "note_kept");
      } catch {
        setStatus("error", "status_error");
      }
    });
    const sel = document.createElement("select");
    for (const [v, k] of [
      ["reviewed", "status_reviewed"],
      ["question", "status_question"],
      ["follow", "status_follow"],
    ]) {
      const o = document.createElement("option");
      o.value = v;
      o.textContent = copy(k);
      sel.appendChild(o);
    }
    sel.setAttribute("aria-label", copy("col_note") + " · " + row.memory_id);
    const input = document.createElement("input");
    input.type = "text";
    input.maxLength = 1500;
    input.placeholder = copy("note_placeholder");
    input.setAttribute(
      "aria-label",
      copy("note_placeholder") + " " + row.memory_id,
    );
    const draft = drafts.get(row.memory_id);
    if (draft) {
      sel.value = draft.status;
      input.value = draft.text;
    }
    const updateDraft = () => {
      if (input.value) drafts.set(row.memory_id, {text: input.value, status: sel.value});
      else drafts.delete(row.memory_id);
    };
    sel.addEventListener("change", updateDraft);
    input.addEventListener("input", updateDraft);
    const submit = document.createElement("button");
    submit.type = "submit";
    submit.textContent = copy("note_submit");
    form.append(sel, input, submit);
    noteTd.appendChild(form);
    tr.appendChild(noteTd);
    const actionTd = document.createElement("td");
    const ab = document.createElement("button");
    ab.type = "button";
    ab.textContent = state.current.archived.includes(row.author)
      ? copy("unarchive")
      : copy("archived");
    ab.setAttribute("aria-label", ab.textContent + " · " + row.author);
    ab.addEventListener("click", () => {
      try {
        state = history(state, row.author);
        renderAll();
      } catch {
        setStatus("error", "status_error");
      }
    });
    actionTd.appendChild(ab);
    tr.appendChild(actionTd);
    append(tr);
  }
  if (filters.change === "removed") {
    for (const row of removed) {
      const tr = document.createElement("tr");
      for (const text of [row.memory_id, row.author, row.project, "—", "—"]) {
        const td = document.createElement("td");
        td.textContent = text;
        tr.appendChild(td);
      }
      const td = document.createElement("td");
      const b = document.createElement("span");
      b.className = "badge";
      b.textContent = copy("removed");
      td.appendChild(b);
      tr.appendChild(td);
      const emptyTd = document.createElement("td");
      emptyTd.textContent = "—";
      tr.appendChild(emptyTd);
      const emptyTd2 = document.createElement("td");
      emptyTd2.textContent = "—";
      tr.appendChild(emptyTd2);
      append(tr);
    }
  }
  const t = totals(filtered(state, {}));
  $("summary").textContent = [
    copy("records") + " " + state.current.rows.length,
    copy("authors") + " " + t.agents.size,
    copy("projects") + " " + t.projects.size,
  ].join(" · ");
}

function renderAll() {
  renderFilters();
  renderTable();
  syncTransfer();
}

function replace(workspace) {
  state = workspace;
  $("filter-search").value = "";
  for (const key of ["author", "project", "change"]) $("filter-" + key).value = "";
  $("hide-archived").checked = false;
  renderAll();
}

function init() {
  document.querySelectorAll('input[name="language"]').forEach(radio => {
    radio.checked = radio.value === document.documentElement.lang;
    radio.addEventListener("change", () => {
      if (setLanguage(radio.value)) {
        applyStaticText();
        renderAll();
      }
    });
  });
  for (const id of ["filter-search", "filter-author", "filter-project", "filter-change", "hide-archived"]) {
    $(id).addEventListener(id === "filter-search" ? "input" : "change", renderTable);
  }
  applyStaticText();
  syncTransfer = connectTransfer({get: () => state, replace, hasDraft: () => drafts.size > 0, report: setStatus});
  renderAll();
}
document.addEventListener("DOMContentLoaded", init);
