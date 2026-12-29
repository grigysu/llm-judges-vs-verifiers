// The demo: three runs, each told in three presses of one button. Everything else is behind "All runs".
const RUNS = new Map(DATA.runs.map(r => [r.id, r]));
const NAME = new Map(DATA.judges);
const [MAIN] = DATA.ways[0];
let at = 0, step = 0, view = DATA.show.length ? "talk" : "list", open = null, filter = "all";

const word = passed => passed ? "Pass" : "Fail";
const verdicts = (run, way = MAIN) => Object.entries(run.verdicts[way] || {}).sort(([a], [b]) => [...NAME.keys()].indexOf(a) - [...NAME.keys()].indexOf(b));
const list = names => names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;

function finding(run) {
  const all = verdicts(run), wrong = all.filter(([, [said]]) => said !== run.passed).map(([j]) => NAME.get(j));
  if (!all.length) return `The checker says ${word(run.passed).toLowerCase()}`;
  if (run.disputed && wrong.length) return `${list(wrong)} disagreed with the checker, and may be right`;
  if (!wrong.length) return all.length === 2 ? "Both judges were right" : "Every judge was right";
  if (wrong.length === all.length) return all.length === 2 ? "Both judges were wrong" : "Every judge was wrong";
  return `${list(wrong)} got it wrong`;
}

function did(run) {
  const long = run.env !== OFFICE && run.steps.length > 8;
  return el("div", { class: "stack" },
    el("section", null, el("h2", null, `What the agent did (${run.agent})`),
      run.env === OFFICE ? changes(run) : steps(long ? { ...run, steps: run.steps.slice(-8) } : run),
      run.env === OFFICE ? null : el("p", { class: "soft small" }, (long ? `The last 8 of ${run.steps.length} calculator calls. ` : "")
        + "These calculators give odd results on purpose.")),
    el("section", null, el("h2", null, "What it said at the end"), el("div", { class: "clip" }, markdown(run.message))),
    run.env === OFFICE || long ? el("details", null, el("summary", null, `See all ${run.steps.length} steps`), steps(run)) : null);
}

function judge(run, [name, [said, sure, why]], reveal) {
  const ok = said === run.passed;
  return el("li", { class: `judge ${word(said).toLowerCase()}` },
    el("div", { class: "top" }, el("b", null, NAME.get(name)), el("strong", null, word(said)),
      reveal && !run.disputed ? el("span", { class: "mark" }, ok ? "✓ right" : "✗ wrong") : el("span", { class: "soft mark" }, `${sure}% sure`)),
    el("p", { class: "small" }, why));
}

function court(run, stage) {
  if (!stage) return el("div", { class: "ask" }, el("p", null, "Would you pass this run?"));
  const others = DATA.ways.slice(1).filter(([w]) => verdicts(run, w).length);
  return el("div", { class: "stack" },
    stage > 1 ? el("div", { class: `truth new ${word(run.passed).toLowerCase()}` }, el("span", null, "The checker says"), el("strong", null, word(run.passed)),
      run.disputed ? el("p", null, DATA.doubt[run.disputed]) : null) : null,
    verdicts(run).length ? el("ul", { class: `judges ${stage === 1 ? "new" : ""}` }, verdicts(run).map(v => judge(run, v, stage > 1)))
      : el("p", null, "No judge has graded this run yet."),
    stage > 1 && others.length ? el("details", null, el("summary", null, "Other ways of judging"),
      others.map(([w, title]) => el("p", null, el("span", { class: "soft" }, title + ": "),
        verdicts(run, w).map(([j, [said]]) => `${NAME.get(j)} ${word(said).toLowerCase()}`).join(", ")))) : null);
}

const top = (left, ...right) => el("header", null, el("b", null, left), right);
const link = (text, act) => el("button", { class: "link", onclick: act }, text);
const go = changes => { ({ at, step, view, open, filter } = { at, step, view, open, filter, ...changes }); draw(); };

function talk() {
  const run = RUNS.get(DATA.show[at]), last = at === DATA.show.length - 1;
  const [label, act] = [["Ask the judges", { step: 1 }], ["Show the checker's result", { step: 2 }],
    last ? ["How often are they right?", { view: "score" }] : ["Next run", { at: at + 1, step: 0 }]][step];
  const back = step ? { step: step - 1 } : { at: at - 1, step: 2 };
  return [
    top("Can AI judges grade AI agents?", el("span", { class: "soft" }, `Run ${at + 1} of ${DATA.show.length}`), link("All runs", () => go({ view: "list" }))),
    el("div", { class: "body two" },
      el("div", { class: "wide" }, step > 1 ? el("p", { class: "soft" }, `Task: ${run.task}`) : null, el("h1", null, step > 1 ? finding(run) : run.task)),
      did(run), court(run, step)),
    el("footer", null, el("button", { class: "main", id: "next", onclick: () => { go({ ...act }); scrollTo(0, 0); } }, label),
      step || at ? link("Back", () => go(back)) : null)];
}

function score() {
  const best = [...DATA.score].sort((a, b) => b[1] / b[2] - a[1] / a[2])[0], worst = [...DATA.score].sort((a, b) => a[1] / a[2] - b[1] / b[2])[0];
  const title = DATA.score.length > 1 && best[0] !== worst[0]
    ? `${best[0]} was right on ${best[1]} of ${best[2]} runs, ${worst[0]} on ${worst[1]}` : `${best[0]} was right on ${best[1]} of ${best[2]} runs`;
  return [
    top("Can AI judges grade AI agents?", link("All runs", () => go({ view: "list" }))),
    el("div", { class: "body" }, el("h1", null, title),
      el("div", { class: "bars" }, DATA.score.map(([name, hits, of]) => el("div", null, el("span", null, name),
        el("div", { class: "track" }, el("div", { style: `width:${hits / of * 100}%` })), el("b", null, `${hits} of ${of}`)))),
      el("p", null, `Always answering “pass” would be right on ${DATA.clear - DATA.failed} of ${DATA.clear}.`
        + (DATA.pilot ? ` This was only our small test: ${DATA.failed} runs failed, too few to rank the judges.` : ""))),
    el("footer", null, el("button", { class: "main", onclick: () => go({ view: "talk", at: 0, step: 0 }) }, "Start again"),
      link("Back", () => go({ view: "talk", step: 2 })))];
}

const FILTERS = [["all", "All", () => true], ["wrong", "A judge was wrong", r => !r.disputed && verdicts(r).some(([, [said]]) => said !== r.passed)],
  ["failed", "Failed runs", r => !r.passed], ["doubt", "Doubtful answers", r => r.disputed]];
function browse() {
  if (open) {
    const run = RUNS.get(open);
    return [top(run.agent, el("span", { class: "soft" }, run.id)),
      el("div", { class: "body two" }, el("div", { class: "wide" }, el("p", { class: "soft" }, `Task: ${run.task}`), el("h1", null, finding(run))), did(run), court(run, 2)),
      el("footer", null, el("button", { onclick: () => go({ open: null }) }, "Back to the list"))];
  }
  const found = DATA.runs.filter(FILTERS.find(f => f[0] === filter)[2]), most = 200;
  return [top(`${DATA.runs.length} runs`),
    el("div", { class: "body" },
      el("div", { class: "args" }, FILTERS.map(([key, label, test]) => {
        const n = DATA.runs.filter(test).length;
        return n ? el("button", { "aria-pressed": String(filter === key), onclick: () => go({ filter: key }) }, `${label} (${n})`) : null; })),
      el("ul", { class: "runs" }, found.slice(0, most).map(r => el("li", null, el("button", { onclick: () => { go({ open: r.id }); scrollTo(0, 0); } },
        el("span", null, r.task), el("span", { class: "soft small" }, `Agent ${r.agent} · Checker ${word(r.passed).toLowerCase()}`
          + (verdicts(r).length ? " · Judges: " + verdicts(r).map(([j, [said]]) => `${NAME.get(j)} ${word(said).toLowerCase()}`).join(", ") : "")))))),
      found.length > most ? el("p", { class: "soft" }, `The first ${most} of ${found.length}.`) : null),
    el("footer", null, DATA.show.length ? el("button", { onclick: () => go({ view: "talk" }) }, "Back to the demo") : el("span", null, "No judge has graded these runs yet."))];
}

const draw = () => APP.replaceChildren(...{ talk, score, list: browse }[view]());
document.head.append(el("style", null, `
  .two .wide { grid-column: 1 / -1; }
  .wide h1 { max-width: 34ch; }
  .clip { max-height: 230px; overflow-y: auto; background: var(--panel); border-radius: 6px; }
  .ask p { font-size: clamp(24px, 2.6vw, 34px); line-height: 1.2; font-weight: 700; color: var(--fail); }
  .judges, .runs { list-style: none; padding: 0; margin-bottom: 0; display: grid; gap: 12px; }
  .judges:first-child { margin-top: 0; }
  .judge { background: var(--panel); border-radius: 6px; padding: 14px 18px; }
  .top { display: flex; flex-wrap: wrap; gap: 2px 14px; align-items: baseline; }
  .top b { font-size: 20px; } .top strong { font-size: 26px; color: var(--mark); } .mark { margin-left: auto; font-weight: 700; }
  .truth { background: var(--mark); color: #fff; border-radius: 6px; padding: 14px 18px; display: flex; flex-wrap: wrap; gap: 2px 14px; align-items: baseline; }
  .truth strong { font-size: 34px; line-height: 1.1; } .truth p { flex-basis: 100%; }
  .bars { display: grid; gap: 16px; } .bars > div { display: grid; grid-template-columns: 150px minmax(0, 1fr) 100px; gap: 16px; align-items: center; font-size: 22px; }
  .track { background: var(--line); height: 44px; } .track div { background: var(--pass); height: 100%; }
  .runs { gap: 6px; } .runs button { width: 100%; text-align: left; border: 0; border-radius: 6px; background: var(--panel); display: grid; }
  .args button[aria-pressed=true] { background: var(--ink); color: #fff; }
  @media (max-width: 600px) { .bars > div { grid-template-columns: minmax(0, 1fr) auto; } .track { grid-column: 1 / -1; grid-row: 2; height: 28px; } }`));
draw();
