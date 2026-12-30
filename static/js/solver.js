const METHOD_NAMES = {
  FORCED_DIGIT: "Forced digit",
  HIDDEN_SINGLE: "Hidden single",
  NAKED_PAIR: "Naked pair",
  LINE_BOX_REDUCTION: "Line-box reduction",
  BOX_LINE_REDUCTION: "Box-line reduction",
};

const $ = (id) => document.getElementById(id);
const app = { data: null, puzzle: null, pos: 0, timer: null, cells: [] };

/* ---------- loading + menu ---------- */

async function loadPuzzles() {
  $("menuBody").textContent = "Loading today\u2019s puzzles\u2026";
  try {
    const res = await fetch("/api/puzzles");
    if (!res.ok) throw new Error("Server returned " + res.status);
    app.data = await res.json();
    showMenu();
  } catch (err) {
    $("menuBody").innerHTML =
      '<div class="error"><p>Couldn\u2019t load the puzzles. Check that the server is running.</p>' +
      '<button id="retry">Try again</button></div>';
    $("retry").onclick = loadPuzzles;
  }
}

function showMenu() {
  stopPlaying();
  $("solver").hidden = true;
  $("toMenu").hidden = true;
  $("menu").hidden = false;

  const body = $("menuBody");
  body.innerHTML = "";
  const choices = document.createElement("div");
  choices.className = "choices";
  app.data.puzzles.forEach((p, i) => {
    const b = document.createElement("button");
    b.textContent = p.name;
    if (!p.solved) {
      const s = document.createElement("small");
      s.textContent = "partly solvable";
      b.appendChild(s);
    }
    b.onclick = () => openPuzzle(i);
    choices.appendChild(b);
  });
  body.appendChild(choices);

  if (app.data.source === "sample") {
    const n = document.createElement("p");
    n.className = "notice";
    n.textContent = "Couldn\u2019t reach the New York Times, so these are built-in sample puzzles.";
    body.appendChild(n);
  }
}

/* ---------- board ---------- */

function openPuzzle(i) {
  app.puzzle = app.data.puzzles[i];
  app.pos = 0;
  buildBoard();
  $("menu").hidden = true;
  $("solver").hidden = false;
  $("toMenu").hidden = false;
  render();
  $("next").focus();
}

function buildBoard() {
  const board = $("board");
  board.innerHTML = "";
  app.cells = [];
  for (let i = 0; i < 81; i++) {
    const r = Math.floor(i / 9), c = i % 9;
    const el = document.createElement("div");
    el.className = "cell" +
      (c === 2 || c === 5 ? " boxR" : "") + (r === 2 || r === 5 ? " boxB" : "") +
      (c === 8 ? " lastCol" : "") + (r === 8 ? " lastRow" : "");
    el.setAttribute("role", "gridcell");
    if (app.puzzle.given[i]) el.classList.add("given");
    board.appendChild(el);
    app.cells.push(el);
  }
}

/* pos 0 = intro, 1..n = showing step pos-1, n+1 = finished */
function render() {
  const p = app.puzzle;
  const n = p.steps.length;
  const stateIdx = Math.max(0, Math.min(app.pos - 1, n));
  const state = p.states[stateIdx];
  const step = app.pos >= 1 && app.pos <= n ? p.steps[app.pos - 1] : null;
  const after = step ? p.states[stateIdx + 1] : null;

  const focus = new Set(step ? step.focus : []);
  const unit = new Set(step ? step.unit : []);
  const keyDigits = step ? (step.kind === "place" ? [step.digit] : step.digits) : [];

  for (let i = 0; i < 81; i++) {
    const el = app.cells[i];
    el.classList.toggle("focus", focus.has(i));
    el.classList.toggle("unit", unit.has(i));
    el.textContent = "";

    const r = Math.floor(i / 9) + 1, c = (i % 9) + 1;
    const value = state.v[i];
    if (value !== 0) {
      const d = document.createElement("span");
      d.className = "digit";
      d.textContent = value;
      el.appendChild(d);
      el.setAttribute("aria-label", `Row ${r}, column ${c}: ${value}`);
      continue;
    }

    // candidates that this step removes (a placed cell's own candidates don't count)
    let removed = 0;
    if (after && !(step.kind === "place" && focus.has(i))) removed = state.c[i] & ~after.c[i];

    const grid = document.createElement("div");
    grid.className = "cands";
    const present = [];
    for (let d = 1; d <= 9; d++) {
      const s = document.createElement("span");
      if (state.c[i] & (1 << (d - 1))) {
        s.textContent = d;
        present.push(d);
        if (removed & (1 << (d - 1))) s.className = "out";
        else if (focus.has(i) && keyDigits.includes(d)) s.className = "key";
      }
      grid.appendChild(s);
    }
    el.appendChild(grid);
    el.setAttribute("aria-label", `Row ${r}, column ${c}: empty, candidates ${present.join(", ") || "none"}`);
  }

  // text panel
  const method = $("method"), text = $("text"), counter = $("counter");
  if (step) {
    method.textContent = METHOD_NAMES[step.method] || step.method;
    text.textContent = step.text;
    counter.textContent = `Step ${app.pos} of ${n}`;
  } else if (app.pos === 0) {
    method.textContent = "";
    text.textContent = n > 0 ? "Press \u201cNext\u201d for the first step." : "No steps found for this puzzle.";
    counter.textContent = `${n} steps`;
  } else {
    method.textContent = "";
    text.textContent = p.solved
      ? "\u2026And the sudoku is solved!"
      : "That\u2019s as far as this solver can go. The remaining cells need a technique it doesn\u2019t have yet.";
    counter.textContent = "Finished";
  }

  $("back").disabled = app.pos === 0;
  $("next").disabled = app.pos >= n + 1;
  if ($("next").disabled) stopPlaying();
}

/* ---------- controls ---------- */

function go(delta) {
  const n = app.puzzle.steps.length;
  app.pos = Math.max(0, Math.min(n + 1, app.pos + delta));
  render();
}

function stopPlaying() {
  if (app.timer) clearInterval(app.timer);
  app.timer = null;
  $("play").textContent = "Play";
  $("play").setAttribute("aria-pressed", "false");
}

function togglePlay() {
  if (app.timer) { stopPlaying(); return; }
  if (app.pos > app.puzzle.steps.length) app.pos = 0;
  $("play").textContent = "Pause";
  $("play").setAttribute("aria-pressed", "true");
  go(1);
  app.timer = setInterval(() => go(1), 1400);
}

$("back").onclick = () => { stopPlaying(); go(-1); };
$("next").onclick = () => { stopPlaying(); go(1); };
$("play").onclick = togglePlay;
$("toMenu").onclick = showMenu;

document.addEventListener("keydown", (e) => {
  if ($("solver").hidden) return;
  if (e.key === "ArrowRight") { stopPlaying(); go(1); }
  if (e.key === "ArrowLeft")  { stopPlaying(); go(-1); }
});

loadPuzzles();
