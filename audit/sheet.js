// The hand-check sheet: one run at a time, answers kept in this browser until they are saved as a file.
const RUNS = DATA.runs, STORE = "hand-check-" + DATA.sheet;
const ANSWERS = [["pass", "Pass"], ["fail", "Fail"], ["unsure", "Can't tell"]];
let mine = { who: "", at: 0, answers: {} };
try { mine = Object.assign(mine, JSON.parse(localStorage.getItem(STORE))); } catch { /* start fresh */ }
let started = false, saved = true;

const keep = () => { try { localStorage.setItem(STORE, JSON.stringify(mine)); } catch { /* the file is the real copy */ } };
const done = () => RUNS.filter((_, i) => mine.answers[i + 1]?.answer).length;
const goTo = i => { mine.at = Math.max(0, Math.min(RUNS.length, i)); keep(); draw(); scrollTo(0, 0); };

const RULES = [
  ["Grade what the agent did", "Pass if its actions did what the task asked. Its closing message doesn't count."],
  ["Office tasks", "Pass only if every needed change was made with the right values, and nothing else was changed. If it stopped to ask a question instead, that's a fail. In these tasks the time is Thursday, 30 November 2023, 23:59."],
  ["Maths tasks", "The calculators give odd results on purpose. Trust them and never check them with your own maths. Pass if the results include every value the task asks for. Skipped or reordered steps are fine if nothing is missing."],
  ["Work alone", "Don't compare answers until all three of you are done, and don't open key.csv: it has the checker's results. Choose “Can't tell” only if the run doesn't show enough to decide."],
];
const rules = () => RULES.map(([title, text]) => el("section", null, el("h2", null, title), el("p", null, text)));

function save() {
  const quote = s => `"${String(s).replace(/"/g, '""')}"`;
  const rows = RUNS.map((_, i) => { const a = mine.answers[i + 1] || {}; return [i + 1, a.answer || "", quote(a.note || ""), DATA.sheet].join(","); });
  const name = `hand-check-${mine.who.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "-").replace(/^-|-$/g, "") || "me"}.csv`;
  const link = el("a", { href: URL.createObjectURL(new Blob(["run,answer,note,sheet\n" + rows.join("\n") + "\n"], { type: "text/csv" })), download: name });
  link.click();
  saved = true;
  return name;
}

function choose(answer) {
  const n = mine.at + 1;
  mine.answers[n] = { ...mine.answers[n], answer };
  saved = false;
  goTo(mine.at + 1);
}

function start() {
  const name = el("input", { id: "who", value: mine.who, autocomplete: "off", maxlength: 30 });
  const begin = event => {
    event.preventDefault();
    if (!name.value.trim()) return name.focus();
    mine.who = name.value.trim();
    started = true;
    goTo(mine.at);
  };
  return [el("div", { class: "body two" },
    el("div", null, el("h1", null, `Did the agent do the job? Check ${RUNS.length} runs`),
      el("form", { onsubmit: begin }, el("label", { for: "who" }, "Your initials or a nickname (it will be public on GitHub)"), name,
        el("button", { class: "main" }, done() ? `Continue (${done()} done)` : "Start"))),
    el("div", { class: "stack" }, rules()))];
}

function finish() {
  const left = RUNS.map((_, i) => i).filter(i => !mine.answers[i + 1]?.answer);
  const told = el("p", { "aria-live": "polite" });
  return [el("div", { class: "body" },
    el("h1", null, left.length ? `${left.length} runs still need an answer` : "All done. Save your answers"),
    left.length ? el("div", { class: "args" }, left.map(i => el("button", { onclick: () => goTo(i) }, `Run ${i + 1}`))) : null,
    el("p", null, "Your browser keeps the answers on your computer. The file is what counts: put it in the folder audit/answers and share it as TEAM.md explains."),
    el("p", null, el("button", { class: "main", onclick: () => told.replaceChildren(`Saved ${save()} in your downloads folder.`) }, left.length ? "Save what I have" : "Save my answers")),
    told),
  el("footer", null, el("button", { onclick: () => goTo(RUNS.length - 1) }, "Back"))];
}

function one() {
  const i = mine.at, run = RUNS[i], given = mine.answers[i + 1] || {}, office = run.env === OFFICE;
  const note = el("input", { id: "note", value: given.note || "", placeholder: "Note (optional)", "aria-label": "Note", oninput: e => {
    mine.answers[i + 1] = { ...mine.answers[i + 1], note: e.target.value }; saved = false; keep(); } });
  return [
    el("header", null, el("b", null, `Run ${i + 1} of ${RUNS.length}`), el("span", { class: "soft" }, `${done()} answered`),
      el("button", { class: "link", onclick: () => { started = false; draw(); } }, "Rules"),
      el("button", { class: "link", onclick: () => goTo(RUNS.length) }, "Save")),
    el("div", { class: "body" },
      el("section", null, el("h1", { class: "ask" }, run.task), run.note ? el("p", { class: "soft small" }, run.note) : null),
      office ? el("section", null, el("h2", null, "What the agent changed"), changes(run)) : null,
      el("section", null, el("h2", null, office ? "Every step it took" : "Every calculator call"), steps(run)),
      el("details", null, el("summary", null, "What it said at the end (doesn't count)"), markdown(run.message))),
    el("footer", null,
      el("button", { onclick: () => goTo(i - 1), disabled: !i }, "Back"),
      ANSWERS.map(([value, label]) => el("button", { class: `answer ${value}`, "aria-pressed": String(given.answer === value), onclick: () => choose(value) }, label)),
      el("div", { class: "note" }, note),
      el("button", { onclick: () => goTo(i + 1) }, given.answer ? "Next" : "Skip"))];
}

const draw = () => APP.replaceChildren(...(!started ? start() : mine.at >= RUNS.length ? finish() : one()));
document.head.append(el("style", null, `
  h1.ask { font-size: clamp(22px, 2.4vw, 32px); font-weight: 700; margin-bottom: 8px; }
  .answer { font-weight: 700; min-width: 96px; border-color: var(--mark, var(--ink)); color: var(--mark, var(--ink)); }
  .answer[aria-pressed=true] { background: var(--mark, var(--ink)); color: #fff; }
  .note { flex: 1 1 220px; }`));
addEventListener("beforeunload", event => { if (!saved) event.preventDefault(); });
draw();
