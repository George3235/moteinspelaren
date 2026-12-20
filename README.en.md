# Mötesinspelaren (Meeting Recorder)

A free Windows app that records Swedish board meetings (calls or in-person) and writes meeting notes, a summary and to-do lists, fully offline.

- **Free and open source** (MIT). No accounts, no API keys, no servers.
- **Offline.** Audio and text never leave the computer. Internet is used only when the user downloads the models or checks for updates.
- **Swedish speech-to-text** with KB-Whisper (National Library of Sweden) on whisper.cpp; summaries with a local language model on llama.cpp.
- **Runs on any PC** with 8 GB RAM. Uses any GPU (AMD, NVIDIA, Intel) through Vulkan, falls back to CPU.
- **Privacy by design.** Audio is deleted as soon as the documents are ready; full notes and transcripts after 15 days.

Status: in development (phase 6 of 7, first draft of the window: `uv run moteinspelaren app`). It records a call (microphone and computer sound as two synced tracks) or an in-person meeting, transcribes it with timestamps, tells who said what (sherpa-onnx speaker diarization) and writes meeting notes and a summary with a local language model (Qwen3.5-4B or Ministral-3-8B on llama.cpp). Names and dates the model did not hear are replaced with "ej angivet" (not stated). The window is pywebview on WebView2 with plain HTML, CSS and JavaScript and no web server. The full plan, in Swedish, is in [PLAN.md](PLAN.md).

```powershell
uv sync
uv run moteinspelaren hardware
uv run moteinspelaren models download
uv run moteinspelaren record              # P pause, K sensitive point, S stop
uv run moteinspelaren transcribe          # latest meeting -> transkript.json
uv run moteinspelaren diarize             # a speaker on every line
uv run moteinspelaren rename "Talare 2" "Anna Ek"
uv run moteinspelaren summarize           # anteckningar.md + sammanfattning.md
uv run moteinspelaren process             # every step not yet done, then deletes the audio
```
