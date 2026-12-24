// The page talks to Python only through window.pywebview.api (see app.py).
// All text from meetings is put in with textContent, never as HTML.

const $ = (id) => document.getElementById(id);
const api = () => window.pywebview.api;

const state = {
  view: "record",       // "record" or a meeting id
  meetings: [],
  meeting: null,        // the open meeting
  picked: new Set(),    // transcript lines chosen for deletion
  recording: false,
  processingId: null,
  recordingId: null,    // the meeting being recorded, never offered Försök igen
  timers: { record: 0, process: 0 },
};

const STEPS = ["transkribering", "talare", "dokument"];
const STEP_NAMES = { transkribering: "Text", talare: "Talare", dokument: "Dokument" };
const TRACK_NAMES = { mic: "Mikrofon", system: "Datorljud" };
const MONTHS = ["jan", "feb", "mars", "april", "maj", "juni", "juli", "aug", "sep", "okt", "nov", "dec"];

window.addEventListener("pywebviewready", start);
// A bug or a file Windows would not give us: say so, instead of a button that does nothing.
window.addEventListener("unhandledrejection", () => flash("Något gick fel. Försök igen, eller starta om appen."));

async function start() {
  bindRecordView();
  bindTabs();
  $("new-meeting").addEventListener("click", () => showRecordView());
  $("rewrite").addEventListener("click", async () => {
    if (await editsMayGo()) rewriteDocuments();
  });
  $("retry").addEventListener("click", rewriteDocuments);
  bindEditing();
  // A file dropped on the window would else open in place of the app.
  for (const type of ["dragover", "drop"]) {
    window.addEventListener(type, (event) => event.preventDefault());
  }
  bindExportMenu();
  bindTemplates();
  bindAssociation();
  bindGdpr();
  bindSetup();
  state.association = await api().association();
  drawRecordAttendance();
  await loadGdpr();
  await refreshList();
  await loadSetup();
  const current = await api().recording_state();
  if (current.aktiv) showRecording(current);
  else if (!state.setup.guide_klar) showGuide(0);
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
  hide("unreadable");
  if (data.olasbara) {
    show("unreadable", data.olasbara === 1
      ? "Ett möte går inte att läsa. Filen meta.json är skadad."
      : `${data.olasbara} möten går inte att läsa. Filen meta.json är skadad.`);
  }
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
  const nav = [
    ["new-meeting", state.view === "record"],
    ["nav-templates", state.view === "templates"],
    ["nav-association", state.view === "association"],
    ["nav-gdpr", state.view === "gdpr"],
    ["nav-settings", state.view === "settings"],
  ];
  for (const [button, current] of nav) {
    $(button).toggleAttribute("aria-current", current);
    if (current) $(button).setAttribute("aria-current", "page");
  }
}

// Every view is a <section class="view">; exactly one shows at a time.
function showView(name) {
  for (const view of document.querySelectorAll(".view")) view.hidden = view.id !== `view-${name}`;
  $("main").scrollTop = 0;
}

function fillTemplates(list) {
  state.templates = list;
  for (const select of [$("template"), $("meeting-template")]) {
    const chosen = select.value;
    select.replaceChildren(
      ...list.map((item) => {
        const option = el("option", "", item.namn);
        option.value = item.id;
        option.disabled = Boolean(item.trasig);
        return option;
      }),
    );
    if (list.some((item) => item.id === chosen)) select.value = chosen;
  }
}

// --- New meeting and recording ---------------------------------------------------

// The tray icon and Ctrl+Alt+M (tray.py) act through the same buttons as the window.
window.trayAction = async (action, meetingId) => {
  if (action === "open") return openMeeting(meetingId);
  if (action === "hotkey") action = state.recording ? "pause" : "start";
  if (action === "start") {
    if (state.recording) return;
    showRecordView();
    const result = await startRecording();
    return Boolean(result.fel); // tray.py shows the window so the error is seen
  }
  const button = { pause: "pause", sensitive: "sensitive", stop: "stop" }[action];
  if (button && state.recording) $(button).click();
};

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
  showView("record");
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
  const present = [...$("record-present").querySelectorAll(":checked")].map((box) => box.value);
  let result;
  try {
    result = await api().start_recording(mode, $("template").value, count, present, $("agenda").value);
  } finally {
    button.disabled = false;
  }
  if (result.fel) {
    show("record-error", result.fel);
    return result;
  }
  showRecording(result);
  return result;
}

function showRecording(current) {
  state.recording = current.aktiv;
  state.recordingId = current.aktiv ? current.mote : null;
  if (!current.aktiv) {
    clearInterval(state.timers.record);
    showRecordView();
    return;
  }
  state.view = "record";
  showView("record");
  $("record-setup").hidden = true;
  $("recording").hidden = false;
  updateRecording(current);
  if (!state.timers.record) {
    state.timers.record = setInterval(async () => updateRecording(await api().recording_state()), 250);
  }
  markCurrent();
}

function updateRecording(current) {
  if (!current.aktiv) {
    // The app stopped by itself (full disk); a press on Stoppa is handled in stopRecording.
    if (state.recording && current.stoppad && !current.avslutar) recordingEnded(current);
    return;
  }
  const box = $("recording");
  box.toggleAttribute("data-paused", current.pausad);
  $("recording-label").textContent = current.pausad ? "Pausad" : "Spelar in";
  $("timer").textContent = clock(current.sekunder);
  const pause = $("pause");
  pause.querySelector("span").textContent = current.pausad ? "Fortsätt" : "Paus";
  pause.querySelector("use").setAttribute("href", current.pausad ? "#i-play" : "#i-pause");
  $("sensitive").disabled = current.pausad;
  drawLevels(current.nivaer, current.pausad);
  let text = "";
  if (current.mikrofon_tyst) {
    text = "Mikrofonen är helt tyst. Kontrollera att den inte är avstängd på headsetet eller i Windows.";
  } else if (current.enhetsbyten) {
    text = "Ljudenheten byttes. Inspelningen fortsätter från den nya enheten.";
  }
  const note = $("switch-note");
  note.classList.toggle("error", Boolean(current.mikrofon_tyst));
  if (note.textContent !== text) note.textContent = text; // read aloud once, not 4 times a second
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
  try {
    const result = await api().stop();
    // Still being saved after an automatic stop: updateRecording takes over when it is done.
    if (!result.avslutar) await recordingEnded(result);
  } finally {
    $("stop").disabled = false;
  }
}

async function recordingEnded(result) {
  if (!state.recording) return;
  state.recordingId = null; // from now on it may be offered Försök igen
  clearInterval(state.timers.record);
  state.timers.record = 0;
  state.recording = false;
  $("levels").replaceChildren();
  $("agenda").value = "";
  drawRecordAttendance();
  const id = result.sparat;
  if (id && result.stoppad) state.stopNote = { id, text: result.stoppad };
  await refreshList();
  if (result.fel) {
    showRecordView();
    show("record-error", result.fel);
  } else if (id) {
    const editors = [...document.querySelectorAll(".doc-edit, #view-template-edit")];
    if (result.stoppad && editors.some((editor) => editor.checkVisibility())) {
      flash(result.stoppad); // stay: opening the meeting would throw away unsaved text
    } else {
      await openMeeting(id);
    }
    if (result.bearbetning.mote === id) followProcessing(id);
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
      state.workError = work.fel ? { id: work.mote, text: work.fel } : null;
      await refreshList();
      if (state.view === work.mote) await openMeeting(work.mote, true);
      flash(work.fel ? "Bearbetningen stannade." : "Dokumenten är klara.");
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
  $("processing-slow").hidden = !work.utan_grafikkort || Boolean(work.fel);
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
  showView("meeting");
  $("meeting-title").textContent = `Styrelsemöte ${longDate(meeting.datum)}`;
  drawMeta(meeting);
  if (state.stopNote?.id === id) show("stop-note", state.stopNote.text);
  else hide("stop-note");
  renderDoc($("summary"), meeting.sammanfattning, "Sammanfattningen skrivs när mötet har bearbetats.");
  renderDoc($("notes"), meeting.anteckningar, meeting.klar
    ? "Anteckningarna är raderade. Sammanfattningen finns kvar."
    : "Anteckningarna skrivs när mötet har bearbetats.");
  drawSpeakers(meeting);
  drawTranscript(meeting);
  $("template-row").hidden = !meeting.har_transkript;
  drawMeetingAttendance(meeting);
  $("meeting-template").value = meeting.mall;
  stopEditing();
  state.picked = new Set();
  drawPicked();
  if (!keepTab) selectTab($("tab-summary"));
  else updateExport();
  hide("export-note");
  const busy = state.processingId === id;
  const stopped = stoppedProcessing(meeting);
  $("processing").hidden = !busy && !stopped;
  if (!busy && stopped) {
    // A failed step, or work cut off when the app closed: both continue with Försök igen.
    // The exact reason is only known until the app closes.
    const text = state.workError?.id === id ? state.workError.text : failedStep(meeting)
      ? `Ett steg misslyckades.${meeting.ljud_finns ? " Ljudet finns kvar." : ""}`
      : "Bearbetningen blev inte klar, till exempel för att appen stängdes. Ljudet finns kvar.";
    drawProcessing({ mote: id, klar: true, fel: text, text: "" });
  }
  $("processing-steps").textContent = STEPS.map((s) => `${STEP_NAMES[s]}: ${meeting.steg[s]}`).join(" · ");
  markCurrent();
}

function failedStep(meeting) {
  return STEPS.some((step) => meeting.steg[step] === "misslyckades");
}

function stoppedProcessing(meeting) {
  if (meeting.id === state.processingId || meeting.id === state.recordingId) return false;
  if (state.workError?.id === meeting.id) return true; // also when old documents are still there
  if (meeting.klar) return false;
  return failedStep(meeting) || meeting.ljud_finns;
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
  $("transcript-hint").hidden = !meeting.transkript.length;
  if (!meeting.transkript.length) {
    list.append(el("li", "doc-empty", meeting.klar
      ? "Transkriptet är raderat efter 15 dagar."
      : "Transkriptet skrivs när mötet bearbetas."));
    return;
  }
  const lines = meeting.transkript.map((line, index) => {
    const item = el("li");
    item.dataset.index = index;
    const pick = el("button", "icon-button pick");
    pick.type = "button";
    pick.setAttribute("aria-label", `Välj repliken ${line.tid} för radering`);
    pick.append(icon("i-trash"));
    pick.addEventListener("click", (event) => pickLine(index, event.shiftKey));
    const named = line.namn && line.namn !== line.talare;
    item.append(
      el("span", "time", line.tid),
      el("span", named || line.talare === "Du" ? "who" : "who unnamed", line.namn || line.talare),
      el("span", "text", line.text),
      pick,
    );
    return item;
  });
  list.append(...lines);
  drawPicked();
}

// --- Corrections: documents and transcript lines -------------------------------------

const DOC_KIND = { summary: "sammanfattning", notes: "anteckningar" };

// A confirmation that blocks the page; resolves true only for the named action.
function confirmAction(title, text, action) {
  const dialog = $("confirm");
  $("confirm-title").textContent = title;
  $("confirm-text").textContent = text;
  $("confirm-ok").textContent = action;
  dialog.returnValue = "";
  dialog.showModal();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => {
      resolve(dialog.returnValue === "ok");
      dialog.returnValue = "";
    }, { once: true });
  });
}

async function editsMayGo() {
  if (!state.meeting?.redigerad?.length) return true;
  return confirmAction(
    "Skriva om dokumenten?",
    "Du har rättat dokumenten för hand. Dina ändringar försvinner när dokumenten skrivs om.",
    "Skriv om ändå",
  );
}

function bindEditing() {
  for (const button of document.querySelectorAll(".edit-doc")) {
    button.addEventListener("click", () => startEditing(button.dataset.doc));
  }
  for (const doc of Object.keys(DOC_KIND)) {
    const form = $(`${doc}-edit`);
    form.querySelector(".cancel-edit").addEventListener("click", stopEditing);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = form.querySelector("textarea").value;
      const result = await api().save_document(state.meeting.id, DOC_KIND[doc], text);
      if (result.fel) return flash(result.fel);
      await openMeeting(state.meeting.id, true);
      flash("Sparat. Exporten tar med dina ändringar.");
    });
  }
  $("delete-cancel").addEventListener("click", () => {
    state.picked.clear();
    drawPicked();
  });
  $("delete-lines").addEventListener("click", deletePicked);
}

async function startEditing(doc) {
  const result = await api().editable(state.meeting.id, DOC_KIND[doc]);
  if (result.fel) return flash(result.fel);
  const form = $(`${doc}-edit`);
  const textarea = form.querySelector("textarea");
  textarea.value = result.text;
  form.hidden = false;
  $(doc).hidden = true;
  form.previousElementSibling.previousElementSibling.hidden = true; // the Redigera row
  $("export-trigger").hidden = true; // export what is saved, not half an edit
  textarea.setSelectionRange(0, 0);
  textarea.focus({ preventScroll: true });
  textarea.scrollTop = 0;
}

function stopEditing() {
  for (const doc of Object.keys(DOC_KIND)) {
    $(`${doc}-edit`).hidden = true;
    $(doc).hidden = false;
    $(`${doc}-edit`).previousElementSibling.previousElementSibling.hidden = false;
  }
  if (state.meeting) updateExport();
}

function pickLine(index, range) {
  const picked = state.picked;
  if (range && state.lastPicked !== undefined) {
    const [from, to] = [state.lastPicked, index].sort((a, b) => a - b);
    for (let i = from; i <= to; i++) picked.add(i);
  } else if (picked.has(index)) {
    picked.delete(index);
  } else {
    picked.add(index);
  }
  state.lastPicked = index;
  drawPicked();
}

function drawPicked() {
  const picked = state.picked || new Set();
  for (const item of $("transcript").querySelectorAll("li[data-index]")) {
    const on = picked.has(Number(item.dataset.index));
    item.toggleAttribute("data-picked", on);
    item.querySelector(".pick").setAttribute("aria-pressed", String(on));
  }
  $("delete-bar").hidden = !picked.size;
  $("delete-count").textContent = picked.size === 1 ? "1 replik vald" : `${picked.size} repliker valda`;
}

async function deletePicked() {
  const count = state.picked.size;
  const sure = await confirmAction(
    count === 1 ? "Radera repliken?" : `Radera ${count} repliker?`,
    "De tas bort för alltid ur transkriptet och ur anteckningarnas transkript. Det går inte att ångra. Står något av det i punkterna rättar du det med Redigera.",
    "Radera",
  );
  if (!sure) return;
  const lines = [...state.picked].map((index) => ({ index, text: state.meeting.transkript[index].text }));
  const result = await api().delete_lines(state.meeting.id, lines);
  if (result.fel) return flash(result.fel);
  state.picked = new Set();
  await openMeeting(state.meeting.id, true);
  flash(result.antal === 1 ? "Repliken är raderad." : `${result.antal} repliker är raderade.`);
}

// --- GDPR ---------------------------------------------------------------------------

const CHECKLIST = {
  gdpr_beslut: "Styrelsen har beslutat att använda inspelning.",
  gdpr_informerade: "Medlemmarna har fått informationen.",
};

async function loadGdpr() {
  state.gdpr = await api().gdpr();
  drawGdpr();
}

function drawGdpr() {
  const { texter, checklista } = state.gdpr;
  for (const [key, text] of Object.entries(texter)) $(`gdpr-${key}`).textContent = text;
  for (const box of document.querySelectorAll("[data-checklist]")) {
    box.replaceChildren(...Object.entries(CHECKLIST).map(([key, text]) => {
      const label = el("label");
      const check = el("input");
      check.type = "checkbox";
      check.checked = checklista[key];
      check.addEventListener("change", async () => {
        const result = await api().tick_gdpr(key, check.checked);
        if (result.fel) return flash(result.fel);
        state.gdpr.checklista = result;
        drawGdpr();
      });
      label.append(check, text);
      return label;
    }));
  }
  // Shown until both are ticked; recording still works (George, 2026-12-21).
  $("gdpr-reminder").hidden = Object.values(checklista).every(Boolean);
}

function bindGdpr() {
  $("nav-gdpr").addEventListener("click", showGdpr);
  $("gdpr-reminder-open").addEventListener("click", showGdpr);
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.addEventListener("click", () => copyText(state.gdpr.texter[button.dataset.copy]));
  }
  document.querySelector(".copy-consent").addEventListener("click", () => copyText(state.gdpr.texter.samtycke));
  $("delete-meeting").addEventListener("click", deleteMeeting);
}

async function showGdpr() {
  state.view = "gdpr";
  showView("gdpr");
  markCurrent();
  await loadGdpr();
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    flash("Kopierat.");
  } catch {
    flash("Det gick inte att kopiera. Klicka i fönstret och försök igen.");
  }
}

async function deleteMeeting() {
  const sure = await confirmAction(
    "Radera mötet?",
    "Allt om mötet tas bort direkt: ljud, transkript, anteckningar och sammanfattning. Det går inte att ångra. Filer du har exporterat raderas inte.",
    "Radera mötet",
  );
  if (!sure) return;
  const result = await api().delete_meeting(state.meeting.id);
  if (result.fel) return flash(result.fel);
  state.meeting = null;
  await refreshList();
  showRecordView();
  flash("Mötet är raderat.");
}

// --- First start and Inställningar -----------------------------------------------------
// The guide and Inställningar show the same tier choice and the same download box.

const TIER_TEXT = {
  latt: "Fungerar på alla datorer, även med 8\u00a0GB minne. Språket blir enklare, och ett långt möte kan ta flera timmar att bearbeta.",
  mellan: "Bättre svenska och färre missade beslut. Behöver 16\u00a0GB minne eller ett grafikkort med 6\u00a0GB.",
  stark: "Bäst på att höra vad som sägs. Behöver ett grafikkort med minst 10\u00a0GB.",
};

function bindSetup() {
  $("nav-settings").addEventListener("click", showSettings);
  $("models-notice-open").addEventListener("click", showSettings);
  $("unused-delete").addEventListener("click", deleteUnusedModels);
  $("update-check").addEventListener("click", checkUpdate);
  $("update-open").addEventListener("click", () => api().open_update_page());
  $("guide-again").addEventListener("click", () => showGuide(0));
  $("guide-back").addEventListener("click", () => showGuide(state.guideStep - 1));
  $("guide-next").addEventListener("click", () => {
    const last = document.querySelectorAll(".guide-step").length - 1;
    if (state.guideStep === last) finishGuide();
    else showGuide(state.guideStep + 1);
  });
  $("guide-skip").addEventListener("click", finishGuide);
}

async function loadSetup() {
  drawSetup(await api().setup());
}

function drawSetup(setup) {
  state.setup = setup;
  const { ram_gb, grafikkort, grafikminne_gb } = setup.dator;
  const card = grafikkort ? `grafikkortet ${grafikkort} (${grafikminne_gb}\u00a0GB)` : "inget eget grafikkort";
  for (const text of document.querySelectorAll("[data-computer]")) {
    text.textContent = `Din dator har ${ram_gb}\u00a0GB minne och ${card}.`;
  }
  for (const box of document.querySelectorAll("[data-tiers]")) drawTiers(box, setup);
  $("settings-version").textContent = setup.version;
  $("settings-folder").textContent = setup.mapp;
  $("models-notice").hidden = chosenTier().finns;
  $("unused").hidden = !setup.oanvant_gb || setup.nedladdning.pagar;
  $("unused-text").textContent = `Modeller från andra nivåer tar ${gigabytes(setup.oanvant_gb)} på disken.`;
  drawDownload(setup.nedladdning);
  if (setup.nedladdning.pagar) followDownload();
}

function chosenTier() {
  return state.setup.nivaer.find((tier) => tier.vald);
}

function drawTiers(box, setup) {
  const legend = box.querySelector("legend");
  box.replaceChildren(legend, ...setup.nivaer.map((tier) => {
    const label = el("label");
    const radio = el("input");
    radio.type = "radio";
    radio.name = `tier-${box.dataset.tiers}`;
    radio.value = tier.id;
    radio.checked = tier.vald;
    radio.disabled = setup.nedladdning.pagar;
    radio.addEventListener("change", async () => {
      const result = await api().choose_tier(tier.id);
      if (result.fel) {
        flash(result.fel);
        return loadSetup();
      }
      drawSetup(result);
      box.querySelector(":checked").focus(); // drawn again, so arrow keys keep working
    });
    const name = el("span", "tier-name", tier.namn);
    if (tier.foreslagen) name.append(el("span", "tier-fit", "Passar din dator"));
    label.append(radio, name, el("span", "tier-size", tier.finns ? "Nedladdad" : gigabytes(tier.kvar_gb)));
    label.append(el("span", "tier-text", TIER_TEXT[tier.id]));
    return label;
  }));
}

function gigabytes(value) {
  return `${value.toLocaleString("sv-SE", { minimumFractionDigits: 1 })}\u00a0GB`;
}

function drawDownload(download) {
  const tier = chosenTier();
  for (const place of document.querySelectorAll("[data-download]")) {
    let box = place.firstElementChild;
    if (!box) {
      // Built once and then updated, so the button keeps focus while the bar moves.
      box = el("div", "download");
      const bar = el("progress");
      bar.max = 100;
      bar.setAttribute("aria-label", "Nedladdning");
      const error = el("p", "error");
      error.setAttribute("role", "alert");
      const button = el("button");
      button.type = "button";
      button.addEventListener("click", toggleDownload);
      box.append(el("p"), bar, error, button);
      place.append(box);
    }
    const [text, bar, error, button] = box.children;
    bar.hidden = !download.pagar;
    bar.value = download.procent;
    error.hidden = !download.fel;
    if (error.textContent !== (download.fel || "")) error.textContent = download.fel || "";
    button.hidden = tier.finns && !download.pagar;
    button.className = download.pagar ? "secondary" : "primary";
    button.textContent = download.pagar ? "Avbryt" : "Ladda ner";
    if (download.pagar && download.procent === 100) text.textContent = "Kontrollerar filerna …";
    else if (download.pagar) text.textContent = `Laddar ner: ${gigabytes(download.klart_gb)} av ${gigabytes(download.totalt_gb)}`;
    else if (tier.finns) text.textContent = `Allt för nivån ${tier.namn} är nedladdat.`;
    else text.textContent = `Nivån ${tier.namn} behöver ${gigabytes(tier.kvar_gb)}. Avbryter du fortsätter nedladdningen där den slutade nästa gång.`;
  }
}

async function checkUpdate() {
  if (state.checkingUpdate) return; // not disabled: that would drop keyboard focus
  state.checkingUpdate = true;
  $("update-open").hidden = true;
  $("update-text").textContent = "Frågar GitHub …";
  const result = await api().check_update();
  state.checkingUpdate = false;
  $("update-open").hidden = !result.ny;
  if (result.fel) $("update-text").textContent = result.fel;
  else if (result.ny) $("update-text").textContent = `Version ${result.ny} finns. Ladda ner installationsfilen från GitHub och kör den. Möten, listor och modeller finns kvar.`;
  else $("update-text").textContent = "Du har den senaste versionen.";
}

async function deleteUnusedModels() {
  const tier = chosenTier();
  const sure = await confirmAction(
    "Radera modeller som inte används?",
    `Det frigör ${gigabytes(state.setup.oanvant_gb)}. Modellerna för nivån ${tier.namn} och alla möten finns kvar. Byter du nivå senare behöver modellerna laddas ner igen.`,
    "Radera modellerna",
  );
  if (!sure) return;
  const result = await api().delete_unused_models();
  if (result.fel) {
    flash(result.fel);
    return loadSetup();
  }
  drawSetup(result);
  $("nav-settings").focus(); // the button is gone, so focus needs a new home
  flash("Modellerna är raderade.");
}

async function toggleDownload() {
  if (state.setup.nedladdning.pagar) {
    await api().cancel_download();
    return;
  }
  await api().download_models();
  await loadSetup();
}

function followDownload() {
  if (state.timers.download) return;
  state.timers.download = setInterval(async () => {
    const download = await api().download_state();
    state.setup.nedladdning = download;
    if (download.pagar) return drawDownload(download);
    clearInterval(state.timers.download);
    state.timers.download = 0;
    await loadSetup();
    if (chosenTier().finns) flash("Modellerna är nedladdade.");
  }, 500);
}

async function showSettings() {
  state.view = "settings";
  showView("settings");
  markCurrent();
  await loadSetup();
}

function showGuide(index) {
  const steps = [...document.querySelectorAll(".guide-step")];
  state.view = "guide";
  state.guideStep = index;
  steps.forEach((step, i) => { step.hidden = i !== index; });
  $("guide-count").textContent = `Steg ${index + 1} av ${steps.length}`;
  $("guide-title").textContent = steps[index].dataset.title;
  $("guide-back").hidden = index === 0;
  $("guide-next").textContent = index === steps.length - 1 ? "Klar" : "Nästa";
  $("guide-skip").hidden = index === steps.length - 1;
  showView("guide");
  markCurrent();
  $("guide-title").focus(); // a screen reader reads the new step
}

async function finishGuide() {
  await api().finish_guide();
  await loadSetup();
  showRecordView();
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

// --- The association and attendance -------------------------------------------------

// Pill checkboxes, one per person; roles only where they are known.
function checkList(container, people, checked, onChange) {
  container.replaceChildren(...people.map((person) => {
    const label = el("label");
    const box = el("input");
    box.type = "checkbox";
    box.value = person.namn;
    box.checked = checked.includes(person.namn);
    if (onChange) box.addEventListener("change", onChange);
    label.append(box, person.namn);
    if (person.roll) label.append(el("span", "role", person.roll));
    return label;
  }));
}

function drawRecordAttendance() {
  const board = state.association?.styrelse || [];
  checkList($("record-present"), board, []);
  $("record-present-empty").hidden = board.length > 0;
}

function drawMeetingAttendance(meeting) {
  const names = [...new Set([...meeting.forslag, ...meeting.narvaro])];
  const box = $("meeting-attendance");
  box.hidden = !names.length || !meeting.har_transkript;
  checkList($("meeting-present"), names.map((namn) => ({ namn })), meeting.narvaro, async () => {
    const present = [...$("meeting-present").querySelectorAll(":checked")].map((b) => b.value);
    const result = await api().set_attendance(meeting.id, present);
    if (result.fel) return flash(result.fel);
    meeting.narvaro = present;
    $("rewrite").hidden = false;
  });
}

function bindAssociation() {
  $("nav-association").addEventListener("click", showAssociation);
  $("a-add").addEventListener("click", () => {
    $("a-board").append(boardRow({ namn: "", roll: "" }));
    $("a-board").lastElementChild.querySelector("input").focus();
  });
  $("association-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = {
      organisation: $("a-name").value,
      kontakt: $("a-contact").value,
      styrelse: [...$("a-board").children].map((row) => {
        const [namn, roll] = row.querySelectorAll("input");
        return { namn: namn.value, roll: roll.value };
      }),
      ordlista: $("a-glossary").value,
    };
    const result = await api().save_association(data);
    if (result.fel) return show("association-error", result.fel);
    hide("association-error");
    state.association = result;
    drawAssociation();
    drawRecordAttendance();
    await loadGdpr(); // the texts carry the name and the contact
    flash("Sparat.");
  });
}

async function showAssociation() {
  state.view = "association";
  showView("association");
  hide("association-error");
  markCurrent();
  state.association = await api().association();
  drawAssociation();
}

function drawAssociation() {
  const data = state.association;
  $("a-name").value = data.organisation;
  $("a-contact").value = data.kontakt;
  $("a-glossary").value = data.ordlista;
  $("a-board").replaceChildren(...data.styrelse.map(boardRow));
  if (!data.styrelse.length) $("a-board").append(boardRow({ namn: "", roll: "" }));
}

function boardRow(member) {
  const row = el("li");
  const name = el("input");
  name.type = "text";
  name.value = member.namn;
  name.placeholder = "Namn";
  name.maxLength = 80;
  name.setAttribute("aria-label", "Namn");
  const role = el("input");
  role.type = "text";
  role.value = member.roll;
  role.placeholder = "Roll, till exempel kassör";
  role.maxLength = 80;
  role.setAttribute("aria-label", "Roll");
  const remove = el("button", "icon-button");
  remove.type = "button";
  remove.setAttribute("aria-label", member.namn ? `Ta bort ${member.namn}` : "Ta bort raden");
  remove.append(icon("i-trash"));
  remove.addEventListener("click", () => {
    const next = row.nextElementSibling || row.previousElementSibling;
    row.remove();
    (next?.querySelector("input") || $("a-add")).focus();
  });
  row.append(name, role, remove);
  return row;
}

// --- Templates --------------------------------------------------------------------

const FIELD_HELP = {
  organisation: "Föreningens namn",
  datum: "Mötets datum",
  deltagare: "Vilka som var med",
  franvarande: "Vilka i styrelsen som inte var med",
  langd: "Hur länge mötet höll på",
  punkter: "Alla punkter (§) med diskussion, beslut och att göra. Bara i anteckningarna",
  transkript: "Allt som sades, med tid och talare. Bara i anteckningarna",
  i_korthet: "Några meningar om hela mötet",
  beslut: "Alla beslut som en lista",
  att_gora: "Alla uppgifter som tabellrader: Vem | Vad | Senast",
  oppna_fragor: "Frågor som inte blev klara",
  nasta_mote: "När och var nästa möte är",
};

function bindTemplates() {
  $("nav-templates").addEventListener("click", showTemplates);
  $("import-template").addEventListener("click", async () => {
    const result = await api().import_template();
    if (result.avbrutet) return;
    if (result.fel) return show("templates-error", result.fel);
    await showTemplates();
    flash("Mallen är importerad.");
  });
  $("template-form").addEventListener("submit", saveTemplate);
  $("t-back").addEventListener("click", showTemplates);
  $("t-copy").addEventListener("click", async () => {
    const result = await api().copy_template(state.editing);
    if (result.fel) return show("template-error", result.fel);
    await refreshList();
    editTemplate(result.id);
  });
  $("rewrite-template").addEventListener("click", async () => {
    if (!(await editsMayGo())) return;
    const result = await api().rewrite(state.meeting.id, $("meeting-template").value);
    if (result.fel) return flash(result.fel);
    $("processing").hidden = false;
    followProcessing(state.meeting.id);
  });
}

async function showTemplates() {
  state.view = "templates";
  showView("templates");
  hide("templates-error");
  markCurrent();
  await refreshList();
  const list = $("template-list");
  list.replaceChildren(...state.templates.map(templateRow));
}

function templateRow(item) {
  const row = el("li");
  const name = el("span", "template-name", item.namn);
  if (!item.egen) name.append(el("span", "badge", "Standard"));
  if (item.trasig) name.append(el("span", "badge broken", "Går inte att läsa"));
  const actions = el("div", "template-actions");
  const button = (text, action) => {
    const b = el("button", "secondary small", text);
    b.type = "button";
    b.addEventListener("click", action);
    return b;
  };
  const normal = () => {
    const buttons = [];
    if (!item.trasig) {
      buttons.push(
        button(item.egen ? "Redigera" : "Visa", () => editTemplate(item.id)),
        button("Kopiera", async () => {
          const result = await api().copy_template(item.id);
          if (result.fel) return show("templates-error", result.fel);
          editTemplate(result.id);
        }),
        button("Exportera", async () => {
          const result = await api().export_template(item.id);
          if (result.fel) show("templates-error", result.fel);
          else if (result.fil) flash(`Sparade ${result.fil}.`);
        }),
      );
    }
    if (item.egen) buttons.push(button("Radera", confirm));
    actions.replaceChildren(...buttons);
  };
  // Deleting asks first, in the row itself, instead of a dialog over everything.
  const confirm = () => {
    const yes = button("Radera", async () => {
      const result = await api().delete_template(item.id);
      if (result.fel) return show("templates-error", result.fel);
      await showTemplates();
      flash(`${item.namn} är raderad.`);
    });
    yes.classList.replace("secondary", "danger");
    actions.replaceChildren(el("span", "confirm-text", "Radera mallen?"), yes, button("Avbryt", normal));
    yes.focus();
  };
  normal();
  row.append(name, actions);
  return row;
}

async function editTemplate(id) {
  const data = await api().template(id);
  if (data.fel) return show("templates-error", data.fel);
  state.editing = id;
  state.view = "templates";
  showView("template-edit");
  hide("template-error");
  $("edit-title").textContent = data.egen ? "Redigera mall" : data.namn;
  $("edit-readonly").hidden = data.egen;
  $("t-name").value = data.namn;
  $("t-notes-text").value = data.anteckningar.text;
  $("t-notes-instr").value = data.anteckningar.instruktioner;
  $("t-summary-text").value = data.sammanfattning.text;
  $("t-summary-instr").value = data.sammanfattning.instruktioner;
  for (const field of $("template-form").querySelectorAll("input, textarea")) field.readOnly = !data.egen;
  $("t-save").hidden = !data.egen;
  $("t-fields").replaceChildren(...data.falt.flatMap((name) => [
    el("dt", "", `{${name}}`),
    el("dd", "", FIELD_HELP[name] || ""),
  ]));
  $("t-name").focus();
}

async function saveTemplate(event) {
  event.preventDefault();
  const data = {
    namn: $("t-name").value,
    anteckningar: { text: $("t-notes-text").value, instruktioner: $("t-notes-instr").value },
    sammanfattning: { text: $("t-summary-text").value, instruktioner: $("t-summary-instr").value },
  };
  const result = await api().save_template(state.editing, data);
  if (result.fel) return show("template-error", result.fel);
  hide("template-error");
  await refreshList();
  flash("Mallen är sparad. Den används för nya möten och när du skriver om dokumenten.");
}

// --- Small helpers -------------------------------------------------------------------

function icon(id) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", `#${id}`);
  svg.append(use);
  return svg;
}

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
