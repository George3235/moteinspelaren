// The page talks to Python only through window.pywebview.api (see app.py).
// All text from meetings is put in with textContent, never as HTML.

const $ = (id) => document.getElementById(id);
const api = () => window.pywebview.api;

const state = {
  view: "record",       // "record" or a meeting id
  meetings: [],
  meeting: null,        // the open meeting
  recording: false,
  processingId: null,
  timers: { record: 0, process: 0 },
};

const STEPS = ["transkribering", "talare", "dokument"];
const STEP_NAMES = { transkribering: "Text", talare: "Talare", dokument: "Dokument" };
const TRACK_NAMES = { mic: "Mikrofon", system: "Datorljud" };
const MONTHS = ["jan", "feb", "mars", "april", "maj", "juni", "juli", "aug", "sep", "okt", "nov", "dec"];

window.addEventListener("pywebviewready", start);

async function start() {
  bindRecordView();
  bindTabs();
  $("new-meeting").addEventListener("click", () => showRecordView());
  $("rewrite").addEventListener("click", rewriteDocuments);
  $("retry").addEventListener("click", rewriteDocuments);
  bindExportMenu();
  await refreshList();
  const current = await api().recording_state();
  if (current.aktiv) showRecording(current);
  else showRecordView();
  if (!current.bearbetning.klar) followProcessing(current.bearbetning.mote);
}

// --- Meeting list --------------------------------------------------------------

async function refreshList() {
  const data = await api().overview();
  state.meetings = data.moten;
  fillTemplates(data.mallar);
  const list = $("meeting-list");
  list.replaceChildren();
  if (!data.moten.length) {
    list.append(el("li", "empty-list", "Inga möten än."));
    return;
  }
  for (const meeting of data.moten) {
    const button = el("button");
    button.type = "button";
    button.dataset.id = meeting.id;
    button.append(
      el("span", "meeting-name", longDate(meeting.datum) + ", " + meeting.klockslag),
      el("span", "meeting-length", minutes(meeting.langd_s)),
      subline(meeting),
    );
    button.addEventListener("click", () => openMeeting(meeting.id));
    const item = el("li");
    item.append(button);
    list.append(item);
  }
  markCurrent();
}

function subline(meeting) {
  const failed = STEPS.find((step) => meeting.steg[step] === "misslyckades");
  if (meeting.id === state.processingId) return el("span", "meeting-sub busy", "Bearbetas …");
  if (failed) return el("span", "meeting-sub failed", "Bearbetningen stannade");
  if (!meeting.klar) return el("span", "meeting-sub", "Inte bearbetat");
  const days = meeting.dagar_kvar;
  const text = days === 0 ? "Anteckningar raderas i dag" : `Anteckningar raderas om ${days} ${days === 1 ? "dag" : "dagar"}`;
  return el("span", days <= 3 ? "meeting-sub soon" : "meeting-sub", text);
}

function markCurrent() {
  for (const button of $("meeting-list").querySelectorAll("button")) {
    button.toggleAttribute("aria-current", button.dataset.id === state.view);
    if (button.dataset.id === state.view) button.setAttribute("aria-current", "page");
  }
  $("new-meeting").toggleAttribute("aria-current", state.view === "record");
  if (state.view === "record") $("new-meeting").setAttribute("aria-current", "page");
}

function fillTemplates(names) {
  const select = $("template");
  const chosen = select.value;
  select.replaceChildren(
    ...names.map((name) => {
      const option = el("option", "", name === "styrelsemote" ? "Styrelsemöte" : name);
      option.value = name;
      return option;
    }),
  );
  if (names.includes(chosen)) select.value = chosen;
}

// --- New meeting and recording ---------------------------------------------------

function bindRecordView() {
  for (const radio of document.querySelectorAll('input[name="mode"]')) {
    radio.addEventListener("change", () => {
      $("mode-hint").textContent = radio.value === "samtal"
        ? "Spelar in din mikrofon och ljudet från datorn. Ställ ljudutgången i Discord, WhatsApp eller Messenger på Standard."
        : "Spelar bara in mikrofonen. Ställ datorn mitt på bordet.";
    });
  }
  $("start").addEventListener("click", startRecording);
  $("pause").addEventListener("click", async () => showRecording(await api().pause()));
  $("sensitive").addEventListener("click", async () => {
    showRecording(await api().sensitive());
    flash("Inspelningen är pausad. Tryck på Fortsätt när punkten är klar.");
  });
  $("stop").addEventListener("click", stopRecording);
}

function showRecordView() {
  state.view = "record";
  $("view-meeting").hidden = true;
  $("view-record").hidden = false;
  $("record-setup").hidden = state.recording;
  $("recording").hidden = !state.recording;
  markCurrent();
}

async function startRecording() {
  const button = $("start");
  button.disabled = true;
  hide("record-error");
  const mode = document.querySelector('input[name="mode"]:checked').value;
  const count = Number.parseInt($("count").value, 10) || null;
  const result = await api().start_recording(mode, $("template").value, count);
  button.disabled = false;
  if (result.fel) return show("record-error", result.fel);
  showRecording(result);
}

function showRecording(current) {
  state.recording = current.aktiv;
  if (!current.aktiv) {
    clearInterval(state.timers.record);
    showRecordView();
    return;
  }
  state.view = "record";
  $("view-meeting").hidden = true;
  $("view-record").hidden = false;
  $("record-setup").hidden = true;
  $("recording").hidden = false;
  updateRecording(current);
  if (!state.timers.record) {
    state.timers.record = setInterval(async () => updateRecording(await api().recording_state()), 250);
  }
  markCurrent();
}

function updateRecording(current) {
  if (!current.aktiv) return;
  const box = $("recording");
  box.toggleAttribute("data-paused", current.pausad);
  $("recording-label").textContent = current.pausad ? "Pausad" : "Spelar in";
  $("timer").textContent = clock(current.sekunder);
  const pause = $("pause");
  pause.querySelector("span").textContent = current.pausad ? "Fortsätt" : "Paus";
  pause.querySelector("use").setAttribute("href", current.pausad ? "#i-play" : "#i-pause");
  $("sensitive").disabled = current.pausad;
  drawLevels(current.nivaer, current.pausad);
  const note = $("switch-note");
  note.hidden = !current.enhetsbyten;
  note.textContent = current.enhetsbyten ? "Ljudenheten byttes. Inspelningen fortsätter från den nya enheten." : "";
}

function drawLevels(levels, paused) {
  const box = $("levels");
  for (const [track, value] of Object.entries(levels)) {
    let row = box.querySelector(`[data-track="${track}"]`);
    if (!row) {
      row = el("div", "level");
      row.dataset.track = track;
      const bar = el("div", "level-bar");
      bar.append(el("span"));
      row.append(el("span", "", TRACK_NAMES[track] || track), bar);
      box.append(row);
    }
    // Speech sits low on a linear scale; the square root makes it visible.
    const shown = paused ? 0 : Math.min(1, Math.sqrt(value) * 1.4);
    row.querySelector(".level-bar span").style.transform = `scaleX(${shown})`;
  }
}

async function stopRecording() {
  $("stop").disabled = true;
  const result = await api().stop();
  $("stop").disabled = false;
  clearInterval(state.timers.record);
  state.timers.record = 0;
  state.recording = false;
  $("levels").replaceChildren();
  const work = result.bearbetning;
  await refreshList();
  if (work && !work.klar) {
    await openMeeting(work.mote);
    followProcessing(work.mote);
  } else {
    showRecordView();
    flash("Inspelningen var för kort för att sparas.");
  }
}

// --- Processing -----------------------------------------------------------------

function followProcessing(id) {
  state.processingId = id;
  clearInterval(state.timers.process);
  const tick = async () => {
    const work = await api().processing_state();
    drawProcessing(work);
    if (work.klar) {
      clearInterval(state.timers.process);
      state.processingId = null;
      await refreshList();
      if (state.view === work.mote) await openMeeting(work.mote, true);
      flash(work.fel ? "Bearbetningen stannade. Ljudet finns kvar." : "Dokumenten är klara.");
    }
  };
  tick();
  state.timers.process = setInterval(tick, 700);
}

function drawProcessing(work) {
  if (state.view !== work.mote) return;
  const box = $("processing");
  box.hidden = work.klar && !work.fel;
  $("processing-text").textContent = work.fel ? "Bearbetningen stannade" : work.text;
  const bar = $("processing-bar");
  if (work.procent == null) bar.removeAttribute("value");
  else bar.value = work.procent;
  bar.hidden = Boolean(work.fel);
  if (work.fel) show("processing-error", work.fel);
  else hide("processing-error");
  $("retry").hidden = !work.fel;
}

async function rewriteDocuments() {
  const id = state.meeting.id;
  const result = await api().process(id);
  if (result.fel) return flash(result.fel);
  $("rewrite").hidden = true;
  $("processing").hidden = false;
  followProcessing(id);
}

// --- One meeting ----------------------------------------------------------------

async function openMeeting(id, keepTab = false) {
  const meeting = await api().meeting(id);
  if (meeting.fel) {
    flash(meeting.fel);
    await refreshList();
    return showRecordView();
  }
  state.view = id;
  state.meeting = meeting;
  $("view-record").hidden = true;
  $("view-meeting").hidden = false;
  $("meeting-title").textContent = `Styrelsemöte ${longDate(meeting.datum)}`;
  drawMeta(meeting);
  renderDoc($("summary"), meeting.sammanfattning, "Sammanfattningen skrivs när mötet har bearbetats.");
  renderDoc($("notes"), meeting.anteckningar, meeting.klar
    ? "Anteckningarna är raderade. Sammanfattningen finns kvar."
    : "Anteckningarna skrivs när mötet har bearbetats.");
  drawSpeakers(meeting);
  drawTranscript(meeting);
  if (!keepTab) selectTab($("tab-summary"));
  else updateExport();
  hide("export-note");
  const busy = state.processingId === id;
  $("processing").hidden = !busy && !failedStep(meeting);
  if (!busy && failedStep(meeting)) {
    drawProcessing({ mote: id, klar: true, fel: "Ett steg misslyckades. Ljudet finns kvar.", text: "" });
  }
  $("processing-steps").textContent = STEPS.map((s) => `${STEP_NAMES[s]}: ${meeting.steg[s]}`).join(" · ");
  markCurrent();
}

function failedStep(meeting) {
  return STEPS.some((step) => meeting.steg[step] === "misslyckades");
}

function drawMeta(meeting) {
  const meta = $("meeting-meta");
  meta.replaceChildren();
  const parts = [
    meeting.klockslag,
    meeting.lage === "samtal" ? "Samtal" : "Fysiskt möte",
    minutes(meeting.langd_s),
  ];
  meta.append(parts.join(" · "));
  if (meeting.klar) {
    const due = el("span", meeting.dagar_kvar <= 3 ? "soon" : "",
      ` · Anteckningar och transkript raderas ${longDate(meeting.raderas)}`);
    meta.append(due);
  } else if (meeting.ljud_finns) {
    meta.append(" · Ljudet finns kvar tills alla steg är klara");
  }
}

// --- Tabs -----------------------------------------------------------------------

function bindTabs() {
  const tabs = [...$("tablist").querySelectorAll("button")];
  for (const tab of tabs) tab.addEventListener("click", () => selectTab(tab));
  // Arrow keys move between tabs. Native focusgroup does this in new WebView2;
  // this covers older versions.
  if (!Object.hasOwn(HTMLElement.prototype, "focusGroup")) {
    $("tablist").addEventListener("keydown", (event) => {
      const index = tabs.indexOf(document.activeElement);
      if (index < 0) return;
      const moves = { ArrowRight: 1, ArrowLeft: -1, Home: -index, End: tabs.length - 1 - index };
      if (!(event.key in moves)) return;
      event.preventDefault();
      const next = tabs[(index + moves[event.key] + tabs.length) % tabs.length];
      next.focus();
      selectTab(next);
    });
    for (const tab of tabs) tab.tabIndex = tab.ariaSelected === "true" ? 0 : -1;
  }
}

function selectTab(selected) {
  for (const tab of $("tablist").querySelectorAll("button")) {
    const on = tab === selected;
    tab.ariaSelected = String(on);
    tab.toggleAttribute("focusgroupstart", on);
    if (!Object.hasOwn(HTMLElement.prototype, "focusGroup")) tab.tabIndex = on ? 0 : -1;
    const panel = document.querySelector(`[aria-labelledby="${tab.id}"]`);
    panel.hidden = !on;
    panel.tabIndex = on ? 0 : -1;
  }
  updateExport();
}

// --- Export -----------------------------------------------------------------------
// The menu exports the document in the open tab. The transcript belongs to the notes.

function exportKind() {
  return $("tab-summary").ariaSelected === "true" ? "sammanfattning" : "anteckningar";
}

function updateExport() {
  const kind = exportKind();
  $("export-label").textContent = kind === "sammanfattning" ? "Exportera sammanfattningen" : "Exportera anteckningarna";
  $("export-trigger").hidden = !state.meeting?.finns?.[kind];
}

function bindExportMenu() {
  const trigger = $("export-trigger");
  const menu = $("export-menu");
  const group = menu.querySelector("[focusgroup]");
  const items = [...group.querySelectorAll("button")];
  let enterOnOpen = false;

  trigger.addEventListener("keydown", (event) => {
    if (["Enter", " "].includes(event.key)) enterOnOpen = true;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (menu.matches(":popover-open")) items[0].focus();
      else { enterOnOpen = true; trigger.click(); }
    }
  });
  menu.addEventListener("toggle", (event) => {
    trigger.ariaExpanded = String(event.newState === "open");
    if (event.newState === "open" && enterOnOpen) items[0].focus();
    enterOnOpen = false;
  });
  for (const item of items) {
    item.addEventListener("pointermove", () => item.focus({ focusVisible: false }));
    item.addEventListener("click", async () => {
      menu.hidePopover();
      await exportAs(item.dataset.format);
    });
  }
  // WebView2 before focusgroup: arrow keys and roles by hand.
  if (!("focusGroup" in HTMLElement.prototype)) {
    group.setAttribute("role", "menu");
    for (const item of items) item.setAttribute("role", "menuitem");
    group.addEventListener("keydown", (event) => {
      const index = items.indexOf(document.activeElement);
      const moves = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: items.length - 1 };
      if (index < 0 || !(event.key in moves)) return;
      event.preventDefault();
      items[(moves[event.key] + items.length) % items.length].focus();
    });
  }
}

async function exportAs(format) {
  const { id } = state.meeting;
  const kind = exportKind();
  hide("export-note");
  if (format === "notion" || format === "pdf") {
    const doc = await api().document(id, kind);
    if (doc.fel) return flash(doc.fel);
    if (format === "notion") {
      try {
        await navigator.clipboard.writeText(doc.text);
      } catch {
        return flash("Det gick inte att kopiera. Klicka i fönstret och försök igen.");
      }
      return show("export-note", "Kopierat. Klistra in i en tom Notion-sida med Ctrl+V. Det du klistrar in raderas inte av appen, så ta bort det själv när protokollet är justerat.");
    }
    renderDoc($("print-view"), doc.text, "");
    await new Promise(requestAnimationFrame);
  }
  const result = await api().export(id, kind, format);
  $("print-view").replaceChildren();
  if (result.avbrutet) return;
  if (result.fel) return flash(result.fel);
  show("export-note", `Sparade ${result.fil}. Appen raderar inte filen. Radera den själv när protokollet är justerat.`);
}

// --- Speakers and transcript -------------------------------------------------------

function drawSpeakers(meeting) {
  const list = $("speakers");
  list.replaceChildren();
  $("board").replaceChildren(...(meeting.forslag || []).map((name) => {
    const option = el("option");
    option.value = name;
    return option;
  }));
  $("rewrite").hidden = true;
  hide("rename-error");
  for (const speaker of meeting.talare) {
    const row = el("li", "speaker");
    const input = el("input");
    input.type = "text";
    input.setAttribute("list", "board");
    input.value = speaker.namn === speaker.etikett ? "" : speaker.namn;
    input.placeholder = speaker.etikett === "Du" ? "Ditt namn" : "Namn";
    input.setAttribute("aria-label", `Namn för ${speaker.etikett}`);
    input.addEventListener("change", () => renameSpeaker(speaker, input));
    row.append(
      el("span", "speaker-label", speaker.etikett),
      input,
      el("span", "speaker-count", `${speaker.repliker} repliker`),
    );
    list.append(row);
  }
  $("speakers-title").parentElement.hidden = meeting.talare.length === 0;
}

async function renameSpeaker(speaker, input) {
  const name = input.value.trim();
  if (!name || name === speaker.namn) return;
  const result = await api().rename(state.meeting.id, speaker.etikett, name);
  if (result.fel) {
    show("rename-error", result.fel);
    input.value = speaker.namn === speaker.etikett ? "" : speaker.namn;
    return;
  }
  hide("rename-error");
  state.meeting = result;
  speaker.namn = name;
  drawTranscript(result);
  $("rewrite").hidden = false;
  flash(`${speaker.etikett} heter nu ${name}.`);
}

function drawTranscript(meeting) {
  const list = $("transcript");
  list.replaceChildren();
  if (!meeting.transkript.length) {
    list.append(el("li", "doc-empty", meeting.klar
      ? "Transkriptet är raderat efter 15 dagar."
      : "Transkriptet skrivs när mötet bearbetas."));
    return;
  }
  const lines = meeting.transkript.map((line) => {
    const item = el("li");
    const named = line.namn && line.namn !== line.talare;
    item.append(
      el("span", "time", line.tid),
      el("span", named || line.talare === "Du" ? "who" : "who unnamed", line.namn || line.talare),
      el("span", "text", line.text),
    );
    return item;
  });
  list.append(...lines);
}

// --- Rendering the Markdown documents -----------------------------------------------
// Only the few forms our templates write: headings, notes, lists, tables, labelled lines.

function renderDoc(target, markdown, emptyText) {
  target.replaceChildren();
  if (!markdown.trim()) {
    target.append(el("p", "doc-empty", emptyText));
    return;
  }
  let list = null;
  let table = null;
  for (const raw of markdown.split("\n")) {
    const line = raw.trimEnd();
    if (!line.startsWith("- ")) list = null;
    if (!line.startsWith("|")) table = null;
    if (!line.trim() || line === "---") continue;
    if (line.startsWith("# ")) target.append(el("h1", "", line.slice(2)));
    else if (line.startsWith("## ")) {
      const text = line.slice(3);
      target.append(el("h2", text.includes("[Punkten fördes utan inspelning]") ? "unrecorded" : "", text));
    } else if (line.startsWith("> ")) target.append(el("p", "draft", line.slice(2)));
    else if (line.startsWith("- ")) {
      if (!list) target.append((list = el("ul")));
      const item = el("li");
      inline(item, line.slice(2));
      list.append(item);
    } else if (line.startsWith("|")) {
      const cells = line.split("|").slice(1, -1).map((c) => c.trim());
      if (cells.every((c) => /^-+$/.test(c))) continue;
      if (!table) {
        table = el("table");
        const head = el("tr");
        head.append(...cells.map((c) => el("th", "", c)));
        table.append(head);
        target.append(table);
        continue;
      }
      const row = el("tr");
      for (const cell of cells) {
        const td = el("td");
        inline(td, cell);
        row.append(td);
      }
      table.append(row);
    } else if (line.includes("____")) target.append(el("p", "signatures", line));
    else {
      const p = el("p");
      inline(p, line);
      target.append(p);
    }
  }
}

// "[00:01:02]" becomes a quiet time stamp, "ej angivet" a quiet gap.
function inline(target, text) {
  for (const part of text.split(/(\[\d\d:\d\d:\d\d\]|ej angivet)/)) {
    if (!part) continue;
    if (/^\[\d\d:\d\d:\d\d\]$/.test(part)) target.append(el("span", "time", part.slice(1, -1)));
    else if (part === "ej angivet") target.append(el("span", "unknown", part));
    else target.append(part);
  }
}

// --- Small helpers -------------------------------------------------------------------

function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function show(id, text) {
  $(id).textContent = text;
  $(id).hidden = false;
}

function hide(id) {
  $(id).hidden = true;
}

let flashTimer = 0;
function flash(text) {
  const status = $("status");
  status.textContent = text;
  status.classList.add("show");
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => status.classList.remove("show"), 3500);
}

function clock(seconds) {
  const s = Math.floor(seconds);
  return [s / 3600, (s % 3600) / 60, s % 60].map((n) => String(Math.floor(n)).padStart(2, "0")).join(":");
}

function minutes(seconds) {
  const m = Math.round(seconds / 60);
  return m < 1 ? "under 1 min" : `${m} min`;
}

function longDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  const thisYear = new Date().getFullYear();
  return `${day} ${MONTHS[month - 1]}${year === thisYear ? "" : " " + year}`;
}
