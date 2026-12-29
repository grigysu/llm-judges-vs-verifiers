// Shared by the demo and the hand-check sheet: show one run so that a person can read it.
// Text from runs only ever goes in as text, never as HTML.
const DATA = JSON.parse(document.getElementById("data").textContent);
const APP = document.getElementById("app");
const OFFICE = "workplace_assistant";

function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else if (k === "value") node.value = v;
    else node.setAttribute(k, v === true ? "" : v);
  }
  node.append(...children.flat(3).filter(c => c !== null && c !== undefined && c !== false));
  return node;
}

const parse = text => { try { return JSON.parse(text); } catch { return undefined; } };
const words = name => name.replace(/_/g, " ").replace(/\bid\b/, "ID").replace(/^./, c => c.toUpperCase());
const plain = v => v === null || v === undefined ? "" : Array.isArray(v) ? v.map(plain).join(", ") || "none"
  : typeof v === "object" ? Object.entries(v).map(([k, x]) => `${words(k).toLowerCase()} ${plain(x)}`).join(", ") : String(v);

const PLACES = { calendar: "Calendar", email: "Email", analytics: "Analytics", project_management: "Project tasks",
  customer_relationship_manager: "Customers", company_directory: "Directory" };

function toolName(tool) {
  const place = Object.keys(PLACES).find(p => tool.startsWith(p + "_"));
  return place ? `${PLACES[place]}: ${words(tool.slice(place.length + 1)).toLowerCase()}` : tool;
}

function grid(rows) {
  const columns = [...new Set(rows.flatMap(r => Object.keys(r)))];
  return el("div", { class: "scroll" }, el("table", null,
    el("thead", null, el("tr", null, columns.map(c => el("th", null, words(c))))),
    el("tbody", null, rows.map(r => el("tr", null, columns.map(c => el("td", null, plain(r[c]))))))));
}

// A tool's answer: lists of records become tables, everything else stays text.
function answer(text) {
  if (text === null || text === "") return el("p", { class: "soft" }, "No answer");
  let value = parse(text);
  if (value === undefined) return el("p", null, text);
  if (value && typeof value === "object" && "output" in value) value = value.output;
  const isTable = v => Array.isArray(v) && v.length && v.every(r => r && typeof r === "object" && !Array.isArray(r));
  if (isTable(value)) return grid(value);
  if (Array.isArray(value)) return el("p", null, value.map(plain).join(", ") || "Nothing found");
  if (!value || typeof value !== "object") return el("p", null, plain(value));
  return el("div", null, Object.entries(value).map(([k, v]) => isTable(v)
    ? grid(v) : el("p", null, el("span", { class: "soft" }, words(k) + ": "), plain(v))));
}

function officeSteps(run) {
  return el("ol", { class: "steps" }, run.steps.map(([tool, args, out]) => el("li", null,
    el("b", null, toolName(tool)),
    el("p", { class: "args" }, Object.entries(parse(args) || { input: args }).map(([k, v]) =>
      el("span", null, el("i", null, words(k)), " ", plain(v)))),
    answer(out))));
}

// Maths: say which earlier step a number came from, unless the task itself contains that number.
function mathSteps(run) {
  const given = new Set((run.task.match(/\d+(?:\.\d+)?/g) || []).map(Number));
  const seen = new Map();
  const rows = run.steps.map(([tool, args, out], i) => {
    const inputs = Object.values(parse(args) || {}).map(v => {
      const from = given.has(Math.abs(v)) ? undefined : seen.get(v);
      return from === undefined ? plain(v) : [plain(v), el("sup", null, `step ${from}`)];
    });
    const value = (parse(out) || {}).solution;
    if (typeof value === "number") seen.set(value, i + 1);
    return el("tr", null, el("td", { class: "soft" }, String(i + 1)),
      el("td", null, el("b", null, tool), " (", inputs.flatMap((x, n) => n ? [", ", x] : [x]), ")"),
      el("td", null, value === undefined ? plain(out) : plain(value)));
  });
  return el("div", { class: "scroll" }, el("table", { class: "sums" },
    el("thead", null, el("tr", null, el("th", null, "Step"), el("th", null, "Calculator call"), el("th", null, "Result"))),
    el("tbody", null, rows)));
}

const steps = run => run.env === OFFICE ? officeSteps(run) : mathSteps(run);

// Office: what the run left behind, from the lines that collect/final_state.py writes.
const NAMES = ["event_name", "customer_name", "task_name", "subject", "file_path"];
function change(line) {
  const m = line.match(/^(Added to|Deleted from|Changed in) ([a-z ]+): (.*)$/s);
  if (!m) return el("li", null, line);
  const [before, after] = m[3].split(/ now has (?=\{)/).map(parse);
  if (!before) return el("li", null, line);
  const name = NAMES.find(n => before[n]);
  const facts = after
    ? Object.entries(after).map(([k, v]) => [words(k), `${plain(before[k]) || "empty"} → ${plain(v) || "empty"}`])
    : Object.entries(before).filter(([k]) => k !== name).map(([k, v]) => [words(k), plain(v)]);
  return el("li", null, el("b", null, `${m[1].split(" ")[0]}: ${plain(before[name])}`), el("span", { class: "soft" }, ` (${m[2]})`),
    el("p", { class: "args" }, facts.map(([k, v]) => el("span", null, el("i", null, k), " ", v))));
}
const changed = run => run.env === OFFICE && !run.state.startsWith("Nothing changed");
function changes(run) {
  return changed(run) ? el("ul", { class: "changes" }, run.state.split(/\n(?=(?:Added|Deleted|Changed) )/).map(change))
    : el("p", { class: "nothing" }, "Nothing was changed.");
}

// The agent's last message uses a little Markdown: bold, bullets and tables.
function markdown(text) {
  const inline = s => s.split(/\*\*(.+?)\*\*/g).map((part, i) => i % 2 ? el("b", null, part) : part.replace(/`/g, ""));
  const cells = line => line.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
  const out = [], lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].trim().startsWith("|") && /^[\s|:-]+$/.test(lines[i + 1] || "")) {
      const head = cells(lines[i]), body = [];
      for (i += 2; i < lines.length && lines[i].trim().startsWith("|"); i++) body.push(cells(lines[i]));
      i--;
      out.push(el("div", { class: "scroll" }, el("table", null,
        el("thead", null, el("tr", null, head.map(c => el("th", null, inline(c))))),
        el("tbody", null, body.map(r => el("tr", null, r.map(c => el("td", null, inline(c)))))))));
    } else if (lines[i].trim()) {
      const bullet = lines[i].match(/^\s*(?:[-*]|\d+\.)\s+(.*)$/);
      out.push(el("p", { class: bullet && "bullet" }, inline(bullet ? bullet[1] : lines[i].replace(/^#+\s*/, ""))));
    }
  }
  return el("div", { class: "message" }, out.length ? out : el("p", { class: "soft" }, "It said nothing."));
}
