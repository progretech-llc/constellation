import {copy, lang} from "./copy.js";
import {sample} from "./fixture.js";
import {localCopy, openBackup, seal} from "./vault.js";
import {activityCandidate, changes, checkedCopy, overview, sealedCandidate} from "./transfer.js";

const $ = id => document.getElementById(id);
const element = (name, text) => {
  const node = document.createElement(name);
  node.textContent = text;
  return node;
};

function preview(before, after) {
  const fragment = document.createDocumentFragment();
  const metrics = document.createElement("dl");
  const old = before && overview(before);
  for (const [key, count] of Object.entries(overview(after))) {
    const item = document.createElement("div");
    item.append(element("dt", copy(key)), element("dd", old ? old[key] + " → " + count : count));
    metrics.append(item);
  }
  fragment.append(element("p", copy(old ? "comparison" : "incoming")), metrics);
  if (old) {
    const summary = Object.entries(changes(before, after))
      .map(([key, count]) => copy(key) + " " + count).join(" · ");
    fragment.append(element("p", summary));
  }
  const date = new Intl.DateTimeFormat(lang(), {dateStyle:"medium", timeStyle:"short"});
  fragment.append(element("h3", copy("examples") + " · " + date.format(new Date(after.current.opened))));
  const list = document.createElement("ul");
  for (const row of after.current.rows.slice(0, 3)) {
    list.append(element("li", [row.memory_id, row.author, row.project].filter(Boolean).join(" · ")));
  }
  fragment.append(list);
  return fragment;
}

function download(sealed) {
  const url = URL.createObjectURL(new Blob([sealed], {type:"application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "constellation-sealed.json";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function connectTransfer({get, replace, hasDraft, report}) {
  const dialog = $("review");
  let busy = false, ready = false, version = null, previous = false;
  let saved = null, back = null, pending = null, opener = null;
  function sync() {
    const state = get();
    const hasSave = version !== null;
    $("local-detail").textContent = copy(!ready ? "unavailable" : !hasSave ? "no_save" :
      previous ? "two_saves" : "one_save");
    $("workspace-summary").textContent = state
      ? state.current.rows.length + " " + copy("records") + " · " + state.current.notes.length + " " + copy("notes") + " · " + copy(state === saved ? "saved_copy" : "working_copy")
      : copy("no_workspace");
    $("seal-download").disabled = !state;
    $("save-local").disabled = !ready || !state || state === saved;
    $("open-local").disabled = $("clear-local").disabled = !ready || !hasSave;
    $("open-previous").disabled = !ready || !previous;
    $("undo-import").hidden = !back;
    $("review-file").disabled = !$("restore-file").files.length;
  }
  function remember(row, active = null) {
    ready = true;
    version = row?.version ?? null;
    previous = Boolean(row?.previous);
    saved = active;
  }
  async function refresh() {
    ready = false;
    try { remember(await localCopy()); } catch { /* Portable files still work. */ }
    sync();
  }
  function password(id) {
    const input = $(id);
    const secret = input.value;
    input.value = "";
    return secret;
  }
  function notify(kind, message) {
    report(kind, message);
    $("status").focus();
  }
  const messages = new Set(["short","badArchive","tooLarge","conflict","unsupported","storage","draft",
    "columns","duplicates","limit","extension","encoding","invalid","required","badTime","unlock_first"]);
  async function run(task) {
    if (busy || dialog.open) return;
    opener = document.activeElement;
    busy = true;
    $("main").setAttribute("aria-busy", "true");
    $("main").inert = true;
    let error;
    try {
      await task();
    } catch (failure) {
      error = messages.has(failure.message) ? failure.message : "status_error";
      if (error === "conflict") await refresh();
    } finally {
      busy = false;
      $("main").inert = false;
      $("main").removeAttribute("aria-busy");
      sync();
    }
    if (error) notify("error", error);
    else if (pending) {
      dialog.showModal();
      $("review-heading").focus();
    } else if (!$("status").hidden) $("status").focus();
  }
  function requireFinishedNote() {
    if (hasDraft()) throw Error("draft");
  }
  function stage(action, source, data) {
    report(null, null);
    const edit = action === "clear" || action === "save";
    const replacing = edit || Boolean(get());
    const title = edit ? action + "_title" : "review_title";
    $("review-heading").textContent = copy(title);
    $("review-source").textContent = source;
    $("review-source").hidden = !source;
    $("preview").replaceChildren();
    if (!edit) $("preview").append(preview(get(), data.workspace));
    $("review-help").textContent = copy(edit ? action + "_risk" : "switch_help");
    $("review-ack").hidden = !replacing;
    $("review-warning").textContent = copy(edit ? action + "_ack" : "switch_ack");
    $("acknowledge").checked = false;
    $("apply-review").disabled = replacing;
    $("apply-review").textContent = copy(edit ? action + "_apply" : "open_workspace");
    $("apply-review").classList.toggle("destructive", action === "clear");
    pending = {action, ...data};
  }
  function close() {
    pending = null;
    dialog.close();
    opener?.focus();
    $("preview").replaceChildren();
    $("review-source").textContent = "";
  }
  function open(workspace, origin) {
    back = get();
    if (origin === "latest") saved = workspace;
    replace(workspace);
    report("ok", origin === "latest" ? "opened_saved" : "opened");
  }
  function on(id, callback) {
    $(id).addEventListener("click", () => {
      $(id).focus();
      run(callback);
    });
  }
  function listen() {
    $("review-file").disabled = true;
    $("restore-file").addEventListener("change", sync);
    $("acknowledge").addEventListener("change", e => $("apply-review").disabled = !e.target.checked);
    $("cancel-review").addEventListener("click", close);
    dialog.addEventListener("cancel", event => {
      event.preventDefault();
      close();
    });
    $("apply-review").addEventListener("click", () => {
      if (!pending || $("apply-review").disabled) return;
      const request = pending;
      close();
      run(async () => {
        if (request.action === "clear") {
          remember(await localCopy(version, null));
          report("ok", "status_cleared");
        } else if (request.action === "save") {
          remember(await localCopy(version, request.sealed), get());
          report("ok", "status_saved");
        } else {
          if (request.action === "latest" || request.action === "prior") {
            await checkedCopy(localCopy, version);
          }
          open(request.workspace, request.action);
        }
      });
    });
    on("load-sample", () => {
      requireFinishedNote();
      const workspace = sample(copy);
      if (get()) stage("sample", copy("load_sample"), {workspace});
      else {
        replace(workspace);
        report("ok", "status_loaded");
      }
    });
    $("upload-file").addEventListener("change", event => {
      const file = event.target.files[0];
      event.target.value = "";
      if (!file) return;
      run(async () => {
        requireFinishedNote();
        stage("activity", file.name, {workspace: await activityCandidate(file, get())});
      });
    });
    on("review-file", async () => {
      requireFinishedNote();
      const file = $("restore-file").files[0];
      const workspace = await sealedCandidate(file, password("restore-password"));
      $("restore-file").value = "";
      stage("file", file.name, {workspace});
    });
    on("undo-import", () => {
      requireFinishedNote();
      stage("back", copy("undo"), {workspace: back});
    });
    on("seal-download", async () => {
      requireFinishedNote();
      download(await seal(get(), password("password")));
      report("ok", "status_sealed");
    });
    for (const [button, action] of [["open-local", "latest"], ["open-previous", "prior"]]) {
      on(button, async () => {
        requireFinishedNote();
        const item = await checkedCopy(localCopy, version);
        const archive = action === "latest" ? item.encrypted : item.previous;
        const workspace = await openBackup(archive, password("restore-password"));
        stage(action, $(button).textContent, {workspace});
      });
    }
    // A shared browser can hold a copy this window hasn't opened. Verify the
    // current copy's password before offering a destructive operation.
    async function authorize() {
      const item = await checkedCopy(localCopy, version);
      if (item && !saved) {
        if (!$("restore-password").value) throw Error("unlock_first");
        await openBackup(item.encrypted, password("restore-password"));
      }
    }
    on("save-local", async () => {
      requireFinishedNote();
      await authorize();
      const sealed = await seal(get(), password("password"));
      if (version !== null) stage("save", "", {sealed});
      else {
        remember(await localCopy(null, sealed), get());
        report("ok", "status_saved");
      }
    });
    on("clear-local", async () => {
      await authorize();
      stage("clear", "", {});
    });
    sync();
    refresh();
  }
  listen();
  return sync;
}
