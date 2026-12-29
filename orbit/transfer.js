// A file can only produce a candidate. The caller decides whether to switch the open workspace.
import {advance, compare, create, read, restore} from "./ledger.js";
import {MAX_ARCHIVE, openBackup} from "./vault.js";

export async function activityCandidate(file, current) {
  const rows = await read(file);
  return restore(current ? advance(current, rows) : create(rows));
}

export async function sealedCandidate(file, password) {
  if (!file || !/\.json$/i.test(file.name) || !file.size) throw Error("badArchive");
  if (file.size > MAX_ARCHIVE) throw Error("tooLarge");
  let text;
  try {
    text = new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
  } catch {
    throw Error("badArchive");
  }
  return openBackup(text, password);
}

export function overview(workspace) {
  const snapshot = workspace.current;
  return {
    records: snapshot.rows.length,
    authors: new Set(snapshot.rows.map(row => row.author)).size,
    notes: snapshot.notes.length,
    hidden_authors: snapshot.archived.length,
    prior_records: workspace.prior?.rows.length || 0,
  };
}

export function changes(before, incoming) {
  const {entries, removed} = compare(before.current, incoming.current);
  return {
    added: entries.filter(item => item.change === "added").length,
    changed: entries.filter(item => item.change === "changed").length,
    removed: removed.length,
  };
}

// The version belongs to the copy this window observed. Reading the latest version
// immediately before writing would silently authorize another window's changes.
export async function checkedCopy(readCopy, expected) {
  const copy = await readCopy();
  if ((copy?.version ?? null) !== expected) throw Error("conflict");
  return copy;
}
