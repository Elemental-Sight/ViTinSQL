"use strict";

const $ = (id) => document.getElementById(id);
const STORE = "vitinsql.chats";
const MAX_CHATS = 30;
const ROWS_KEPT = 50; // rows saved in the browser per answer, so the history stays small

let databases = [];
let modelStatus = "loading";
let chats = load(); // [{id, db, turns: [{question, answer}]}], newest first
let current = null; // null = a new chat that has no question yet
let db = null;
let waiting = false;

// --- Small helpers -------------------------------------------------------------------------

function el(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children); // strings become text, never HTML
  return node;
}

function icon(path) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", path);
  svg.append(p);
  return svg;
}

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE));
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function save() {
  chats = chats.slice(0, MAX_CHATS);
  const small = chats.map((c) => ({
    ...c,
    turns: c.turns.filter((t) => t.answer).map((t) => {
      const cut = t.answer.rows.length > ROWS_KEPT;
      const rows = t.answer.rows.slice(0, ROWS_KEPT);
      return { ...t, answer: { ...t.answer, rows, truncated: t.answer.truncated || cut } };
    }),
  }));
  try {
    localStorage.setItem(STORE, JSON.stringify(small));
  } catch { /* storage full or blocked: the chat still works, it is just not kept */ }
}

// --- Values shared by the question and the SQL ----------------------------------------------

const TOKEN = /'(?:[^']|'')*'|"(?:[^"]|"")*"|`[^`]*`|--[^\n]*|\d+(?:\.\d+)?|[\p{L}_][\p{L}\p{N}_]*|\s+|./gu;
const KEYWORDS = new Set(("select distinct from where group by order having limit offset join left " +
  "right full inner outer cross natural on using as and or not in is null like glob between exists " +
  "case when then else end union all intersect except with recursive asc desc cast over partition " +
  "count sum avg min max").split(" "));
const CLAUSES = new Set(["from", "where", "group", "order", "having", "limit", "union", "intersect",
  "except", "join", "left", "right", "full", "inner", "cross", "natural"]);
const JOIN_WORDS = new Set(["left", "right", "full", "inner", "outer", "cross", "natural"]);

const isWordChar = (c) => c !== undefined && /[\p{L}\p{N}]/u.test(c);

/** Where `value` stands in `text` as a whole word, or -1. */
function findWord(text, value) {
  const [low, needle] = [text.toLowerCase(), value.toLowerCase()];
  for (let i = low.indexOf(needle); i >= 0; i = low.indexOf(needle, i + 1)) {
    if (!isWordChar(low[i - 1]) && !isWordChar(low[i + needle.length])) return i;
  }
  return -1;
}

/** The text a SQL string or number stands for ('%Hà Nội%' -> Hà Nội), else "". */
function literal(token) {
  // SQLite also reads "Nữ" as a string when no column has that name.
  const quote = token[0];
  if (quote === "'" || quote === '"') {
    return token.slice(1, -1).replaceAll(quote + quote, quote).replace(/^%|%$/g, "").trim();
  }
  return /^\d/.test(token) ? token : "";
}

function markQuestion(question, sql) {
  const spans = [];
  for (const token of (sql ?? "").match(TOKEN) ?? []) {
    const value = literal(token);
    const at = value ? findWord(question, value) : -1;
    const end = at + value.length;
    if (at >= 0 && !spans.some(([a, b]) => at < b && end > a)) spans.push([at, end]);
  }
  const out = [];
  let from = 0;
  for (const [a, b] of spans.sort((x, y) => x[0] - y[0])) {
    out.push(question.slice(from, a), el("mark", "", question.slice(a, b)));
    from = b;
  }
  return [...out, question.slice(from)];
}

/** Colour the SQL and start a new line at each main clause. Only whitespace changes. */
function drawSql(sql, question) {
  const out = [];
  let depth = 0;
  let previous = "";
  for (const token of sql.match(TOKEN) ?? []) {
    if (/^\s+$/.test(token)) { out.push(" "); continue; }
    const word = token.toLowerCase();
    if (token === "(") depth += 1;
    if (token === ")") depth -= 1;
    const newLine = depth === 0 && previous !== "" &&
      ((CLAUSES.has(word) && !JOIN_WORDS.has(previous)) ||
       (word === "select" && ["union", "all", "intersect", "except"].includes(previous)));
    if (newLine) {
      if (out.at(-1) === " ") out.pop();
      out.push("\n");
    }
    const value = literal(token);
    if (value && findWord(question, value) >= 0) out.push(el("mark", "", token));
    else if (token[0] === "'") out.push(el("span", "str", token));
    else if (/^\d/.test(token)) out.push(el("span", "num", token));
    else if (KEYWORDS.has(word)) out.push(el("span", "kw", token));
    else out.push(token);
    if (token.startsWith("--")) out.push("\n");
    previous = word;
  }
  return out;
}

// --- Answers --------------------------------------------------------------------------------

/** Vietnamese digits (4.990.000), except for ids and for numbers that may be years. */
function format(value, column = "") {
  if (typeof value !== "number") return String(value);
  if (/^(ma|id)_|_id$|^id$/i.test(column) || (Number.isInteger(value) && Math.abs(value) < 10000)) {
    return String(value);
  }
  return value.toLocaleString("vi-VN", { maximumFractionDigits: 2 });
}

function cell(value, column) {
  if (value === null) return el("td", "null", "trống");
  const td = el("td", typeof value === "number" ? "n" : "", format(value, column));
  td.title = String(value);
  return td;
}

function drawRows({ columns, rows, truncated }) {
  if (rows.length === 0) return [el("p", "", "Không có dòng nào khớp với câu hỏi.")];
  if (rows.length === 1 && columns.length === 1) {
    const value = rows[0][0];
    const text = value === null ? "Không có giá trị" : format(value, columns[0]);
    return [el("p", "single", text)];
  }
  const count = truncated ? `${rows.length} dòng đầu tiên:` : `Có ${rows.length} dòng:`;
  return [el("p", "", count), drawGrid(columns, rows)];
}

function drawGrid(columns, rows) {
  const numeric = columns.map((_, i) => rows.some((r) => typeof r[i] === "number"));
  const head = el("tr", "", ...columns.map((c, i) => {
    const th = el("th", numeric[i] ? "n" : "", c);
    th.scope = "col";
    return th;
  }));
  const body = rows.map((r) => el("tr", "", ...r.map((v, i) => cell(v, columns[i]))));
  const grid = el("div", "grid", el("table", "", el("thead", "", head), el("tbody", "", ...body)));
  grid.tabIndex = 0;
  return grid;
}

function drawSqlBox(sql, question) {
  const copy = el("button", "quiet", "Sao chép");
  copy.type = "button";
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(sql);
      copy.textContent = "Đã sao chép";
    } catch {
      copy.textContent = "Không sao chép được";
    }
    setTimeout(() => { copy.textContent = "Sao chép"; }, 1600);
  };
  return el("div", "sql", el("div", "sql-head", "SQL", copy),
    el("pre", "", el("code", "", ...drawSql(sql, question))));
}

function drawReply({ question, answer }) {
  const reply = el("div", "reply");
  if (!answer) {
    reply.append(el("p", "writing", "Đang tìm câu trả lời"));
    return reply;
  }
  if (answer.text) {
    const redo = el("button", "quiet redo", "Tra trong database");
    redo.type = "button";
    redo.title = "Dùng khi tin nhắn này thật ra là câu hỏi về dữ liệu";
    redo.disabled = waiting;
    redo.onclick = () => ask(question, true);
    reply.append(el("p", "said", answer.text), redo);
    return reply;
  }
  if (answer.error) {
    const box = el("div", "problem", el("p", "", answer.error.message));
    if (answer.error.detail) {
      box.append(el("details", "", el("summary", "", "Chi tiết lỗi"), answer.error.detail));
    }
    reply.append(box);
  } else {
    reply.append(...drawRows(answer));
  }
  if (answer.sql) reply.append(drawSqlBox(answer.sql, question));
  if (answer.seconds) {
    reply.append(el("p", "took", `Xong trong ${answer.seconds.toLocaleString("vi-VN")} giây`));
  }
  return reply;
}

// --- Page -----------------------------------------------------------------------------------

function drawThread() {
  const turns = current?.turns ?? [];
  $("main").classList.toggle("empty", turns.length === 0);
  $("chat-title").textContent = turns[0]?.question ?? "";
  $("thread").replaceChildren(...turns.flatMap((t) => [
    el("div", "asked", ...markQuestion(t.question, t.answer?.sql)), drawReply(t),
  ]));
  // Show the last question at the top of the view, with its answer below it.
  $("thread").querySelector(".asked:last-of-type, .asked:nth-last-child(2)")
    ?.scrollIntoView({ block: "start" });
}

/** Heading of a chat in the history. A chat's id is the time it was started. */
function dayOf(time) {
  const midnight = new Date().setHours(0, 0, 0, 0);
  if (time >= midnight) return "Hôm nay";
  return time >= midnight - 7 * 24 * 3600 * 1000 ? "7 ngày qua" : "Cũ hơn";
}

function drawHistory() {
  let group = "";
  $("history").replaceChildren(...chats.flatMap((chat) => {
    const day = dayOf(chat.id);
    const heading = day === group ? [] : [el("h2", "", day)];
    group = day;
    const title = chat.turns[0].question;
    const open = el("button", "chat-open", title);
    open.title = title;
    if (chat === current) open.setAttribute("aria-current", "true");
    open.onclick = () => openChat(chat);
    const remove = el("button", "chat-del", icon("M6 6l12 12M18 6 6 18"));
    remove.setAttribute("aria-label", `Xóa: ${title}`);
    remove.disabled = waiting && chat === current;
    remove.onclick = () => {
      chats = chats.filter((c) => c !== chat);
      save();
      if (chat === current) openChat(null);
      else drawHistory();
    };
    return [...heading, el("div", chat === current ? "chat-row current" : "chat-row", open, remove)];
  }));
}

function drawDatabase() {
  $("db").value = db.id;
  $("hello").textContent = `Bạn muốn biết gì về ${db.name.toLowerCase()}?`;
  $("examples").replaceChildren(...db.examples.map((question) => {
    const button = el("button", "", question);
    button.type = "button";
    button.onclick = () => ask(question);
    return button;
  }));
  drawTables();
}

// --- Tables: the side list and the diagram ----------------------------------------------------

const ICONS = {
  key: "M15 3a6 6 0 1 0-5.2 9L3 18.5V21h4v-3h3v-3l2-2.3A6 6 0 0 0 15 3zM16 8h.01",
  link: "M10 14a4 4 0 0 0 6 .5l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6-.5l-3 3a4 4 0 0 0 6 6l1-1",
};
const previews = {}; // db id -> {table: {count, columns, rows}}
let picked = null; // table whose rows are shown under the diagram

/** Names used by the last SQL of this chat, to show where the answer came from. */
function lastUsed() {
  const sql = current?.turns.findLast((t) => t.answer?.sql)?.answer.sql ?? "";
  const words = (sql.match(TOKEN) ?? []).map((t) => t.replace(/^["`]|["`]$/g, "").toLowerCase());
  return new Set(words);
}

function drawCard(table, used, inMap = false) {
  const isUsed = used.has(table.name.toLowerCase());
  const count = previews[db.id]?.[table.name]?.count;
  const columns = table.columns.map((c) => {
    const row = el("li", isUsed && used.has(c.name.toLowerCase()) ? "used" : "");
    row.dataset.column = c.name;
    let role = /char|text|date|time/i.test(c.type) ? "chữ" : "số";
    if (c.ref) role = inMap ? "khóa ngoại" : `nối với ${c.ref}`; // the map has lines instead
    else if (c.key) role = "khóa chính";
    const mark = el("span", "mark");
    if (c.ref || c.key) mark.append(icon(c.ref ? ICONS.link : ICONS.key));
    row.append(mark, el("span", "name", c.name), el("span", "role", role));
    return row;
  });
  const head = el("button", "card-head", el("span", "name", table.name),
    el("span", "role", count == null ? "" : `${count.toLocaleString("vi-VN")} dòng`));
  head.type = "button";
  const card = el("div", isUsed ? "card used" : "card", head, el("ul", "", ...columns));
  card.dataset.table = table.name;
  return [card, head];
}

function drawTables() {
  const used = lastUsed();
  $("table-list").replaceChildren(...db.tables.map((t) => {
    const [card, head] = drawCard(t, used);
    head.title = "Xem dữ liệu của bảng này";
    head.onclick = () => openMap(t.name);
    return card;
  }));
  if ($("map").open) drawMap();
}

/** Tables in columns, left to right: a table stands to the right of the tables it points at. */
function layers() {
  const byName = new Map(db.tables.map((t) => [t.name.toLowerCase(), t]));
  const parents = (t) => t.columns.filter((c) => c.ref)
    .map((c) => byName.get(c.ref.toLowerCase())).filter((p) => p && p !== t);
  const depth = new Map();
  const visit = (t, path) => {
    if (depth.has(t)) return depth.get(t);
    if (path.has(t)) return 0; // tables that point at each other
    const above = parents(t).map((p) => visit(p, new Set([...path, t])));
    const d = above.length ? Math.max(...above) + 1 : 0;
    depth.set(t, d);
    return d;
  };
  db.tables.forEach((t) => visit(t, new Set()));
  // Move a table with no parents next to its nearest child, which shortens the lines.
  for (const t of db.tables) {
    const children = db.tables.filter((c) => parents(c).includes(t));
    if (!parents(t).length && children.length) {
      depth.set(t, Math.max(0, Math.min(...children.map((c) => depth.get(c))) - 1));
    }
  }
  const out = [];
  for (const t of db.tables) (out[depth.get(t)] ??= []).push(t);
  const rows = out.filter(Boolean);
  for (let i = 1; i < rows.length; i += 1) {
    const place = (t) => {
      const at = parents(t).map((p) => rows[i - 1].indexOf(p)).filter((n) => n >= 0);
      return at.length ? at.reduce((a, b) => a + b, 0) / at.length : rows[i - 1].length;
    };
    rows[i].sort((a, b) => place(a) - place(b));
  }
  return rows;
}

function drawMap() {
  const used = lastUsed();
  $("map-title").textContent = db.name;
  $("map-used").hidden = !db.tables.some((t) => used.has(t.name.toLowerCase()));
  const cards = new Map();
  const columns = layers().map((tables) => el("div", "layer", ...tables.map((t) => {
    const [card, head] = drawCard(t, used, true);
    head.onclick = () => pick(t.name);
    card.onmouseenter = () => focusLines(t.name);
    card.onmouseleave = () => focusLines(picked);
    cards.set(t.name.toLowerCase(), card);
    return card;
  })));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "lines");
  svg.setAttribute("aria-hidden", "true");
  $("map-canvas").replaceChildren(svg, ...columns);

  const box = $("map-canvas").getBoundingClientRect();
  const row = (card, name) => [...card.querySelectorAll("li")]
    .find((li) => li.dataset.column.toLowerCase() === name?.toLowerCase()) ?? card.firstChild;
  for (const t of db.tables) {
    for (const c of t.columns.filter((x) => x.ref)) {
      const target = cards.get(c.ref.toLowerCase());
      if (!target) continue;
      const toTable = db.tables.find((x) => x.name.toLowerCase() === c.ref.toLowerCase());
      const key = c.ref_column ?? toTable.columns.find((x) => x.key)?.name;
      const a = row(cards.get(t.name.toLowerCase()), c.name).getBoundingClientRect();
      const b = row(target, key).getBoundingClientRect();
      const y1 = a.top + a.height / 2 - box.top;
      const y2 = b.top + b.height / 2 - box.top;
      // Leave from the side that faces the other table; both on the right if they share a column.
      const right = a.left <= b.left;
      const x1 = (right ? a.right : a.left) - box.left;
      const x2 = (a.left < b.left ? b.left : b.right) - box.left;
      const bend = Math.max(36, Math.abs(x2 - x1) / 2);
      const c1 = right ? x1 + bend : x1 - bend;
      const c2 = a.left < b.left ? x2 - bend : x2 + bend;
      const line = document.createElementNS("http://www.w3.org/2000/svg", "path");
      line.setAttribute("d", `M${x1} ${y1} C${c1} ${y1} ${c2} ${y2} ${x2} ${y2}`);
      const dot = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      dot.setAttribute("cx", x2);
      dot.setAttribute("cy", y2);
      dot.setAttribute("r", 4);
      const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
      group.dataset.ends = JSON.stringify([t.name, toTable.name]);
      group.append(line, dot);
      svg.append(group);
    }
  }
  pick(picked);
}

function focusLines(name) {
  for (const g of $("map-canvas").querySelectorAll("g")) {
    g.classList.toggle("on", JSON.parse(g.dataset.ends).includes(name));
  }
}

function pick(name) {
  picked = db.tables.some((t) => t.name === name) ? name : db.tables[0].name;
  for (const card of $("map-canvas").querySelectorAll(".card")) {
    const on = card.dataset.table === picked;
    card.classList.toggle("picked", on);
    card.firstChild.setAttribute("aria-pressed", String(on));
  }
  focusLines(picked);
  const data = previews[db.id]?.[picked];
  if (!data) return $("map-rows").replaceChildren(el("p", "", "Đang đọc dữ liệu"));
  const title = data.rows.length ? `${data.rows.length} dòng đầu của ${picked}` : `${picked} chưa có dữ liệu`;
  $("map-rows").replaceChildren(el("h3", "", title), drawGrid(data.columns, data.rows));
}

async function loadPreview() {
  const id = db.id;
  if (previews[id]) return;
  try {
    const res = await fetch(`/api/tables?db=${encodeURIComponent(id)}`);
    if (!res.ok) return;
    previews[id] = await res.json();
    if (db.id === id) drawTables();
  } catch { /* the list still shows names and links, only counts and rows are missing */ }
}

function openMap(name) {
  const used = lastUsed();
  picked = name ?? db.tables.find((t) => used.has(t.name.toLowerCase()))?.name ?? null;
  $("map").showModal();
  drawMap();
  loadPreview();
}

function drawModel(text) {
  const names = { loading: "Đang nạp model", ready: "Model đã sẵn sàng",
    failed: "Không nạp được model. Xem cửa sổ dòng lệnh." };
  $("model-status").textContent = text ?? names[modelStatus];
  $("model-status").className = `status ${text ? "failed" : modelStatus}`;
  refreshSend();
}

function refreshSend() {
  $("send").disabled = waiting || modelStatus !== "ready" || !$("question").value.trim();
  for (const b of $("examples").children) b.disabled = waiting || modelStatus !== "ready";
}

function openChat(chat) {
  current = chat;
  db = databases.find((d) => d.id === chat?.db) ?? db;
  drawDatabase();
  drawThread();
  drawHistory();
  refreshSend();
  if (!$("tables").hidden) loadPreview();
  showSidebar(false);
  if (matchMedia("(min-width: 761px)").matches) $("question").focus();
}

function showSidebar(open) {
  $("sidebar").classList.toggle("open", open);
  $("scrim").hidden = !open;
}

/** On a wide window the sidebar can be put away; on a phone it is always a drawer. */
function foldSidebar(closed) {
  if (matchMedia("(max-width: 760px)").matches) return;
  document.body.classList.toggle("side-closed", closed);
}

function showTables(open) {
  $("tables").hidden = !open;
  $("toggle-tables").setAttribute("aria-expanded", String(open));
  $("toggle-tables").lastElementChild.textContent = open ? "Ẩn các bảng" : "Xem các bảng";
  if (open) loadPreview();
}

function fitQuestion() {
  const box = $("question");
  box.style.height = "auto";
  box.style.height = `${box.scrollHeight}px`;
}

async function ask(text, forceSql = false) {
  const question = text.trim();
  if (!question || waiting || modelStatus !== "ready") return;
  waiting = true;
  if (!current) {
    current = { id: Date.now(), db: db.id, turns: [] };
    chats.unshift(current);
  }
  const chat = current;
  const turn = { question, answer: null };
  chat.turns.push(turn);
  $("question").value = "";
  drawThread();
  fitQuestion(); // after drawThread: the box is taller on the empty page
  drawHistory();
  refreshSend();

  const failed = (message) => ({ sql: null, columns: [], rows: [], truncated: false, seconds: 0,
    error: { type: "request", message, detail: "" } });
  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ db: chat.db, question, force_sql: forceSql }),
    });
    const data = await res.json();
    turn.answer = res.ok ? data : failed(data.message);
  } catch {
    turn.answer = failed("Không kết nối được với demo. Kiểm tra cửa sổ dòng lệnh còn mở không.");
  }
  waiting = false;
  save();
  if (chat === current) {
    drawThread();
    $("thread").lastElementChild.classList.add("fresh");
    drawTables();
  }
  drawHistory();
  refreshSend();
}

async function refreshState() {
  try {
    const state = await (await fetch("/api/state")).json();
    modelStatus = state.model.status;
    if (databases.length === 0) {
      databases = state.databases;
      chats = chats.filter((c) => c.turns?.length && databases.some((d) => d.id === c.db));
      $("db").replaceChildren(...databases.map((d) => new Option(d.name, d.id)));
      db = databases[0];
      openChat(null);
    }
    drawModel();
  } catch {
    drawModel("Mất kết nối với demo");
  }
  if (modelStatus === "loading") setTimeout(refreshState, 1000);
}

$("open-map").onclick = () => openMap();
$("close-map").onclick = () => $("map").close();
$("map").onclick = (e) => { if (e.target === $("map")) $("map").close(); }; // outside the box
window.onresize = () => { if ($("map").open) drawMap(); };
$("form").onsubmit = (e) => { e.preventDefault(); ask($("question").value); };
$("question").oninput = () => { fitQuestion(); refreshSend(); };
$("question").onkeydown = (e) => {
  // isComposing: Enter is confirming a word in a Vietnamese input method, not sending.
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    ask($("question").value);
  }
};
$("new-chat").onclick = () => openChat(null);
$("db").onchange = () => {
  db = databases.find((d) => d.id === $("db").value);
  openChat(null); // one conversation stays on one database
};
$("menu").onclick = () => { foldSidebar(false); showSidebar(true); };
$("close-side").onclick = () => { foldSidebar(true); showSidebar(false); $("menu").focus(); };
$("scrim").onclick = () => showSidebar(false);
$("toggle-tables").onclick = () => showTables($("tables").hidden);
$("close-tables").onclick = () => { showTables(false); $("toggle-tables").focus(); };
$("theme").onclick = () => {
  const root = document.documentElement;
  const dark = root.dataset.theme
    ? root.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;
  root.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("vitinsql.theme", root.dataset.theme); } catch { /* not kept */ }
};
document.onkeydown = (e) => {
  if (e.key === "Escape" && !$("map").open) { showSidebar(false); showTables(false); }
};
refreshState();
