# Mötesinspelaren (Meeting Recorder)

A free Windows app that records Swedish board meetings (calls or in-person) and writes meeting notes, a summary and to-do lists, fully offline.

- **Free and open source** (MIT). No accounts, no API keys, no servers.
- **Offline.** Audio and text never leave the computer. Internet is used only when the user downloads the models or checks for updates. One exception: Microsoft's ONNX Runtime may hand technical events (no audio or text) to Windows' own diagnostics, which Windows may forward to Microsoft depending on the computer's settings.
- **Swedish speech-to-text** with KB-Whisper (National Library of Sweden) on ONNX Runtime; summaries with a local language model on llama.cpp.
- **Runs on any PC** with 8 GB RAM. Uses any GPU (AMD, NVIDIA, Intel) through DirectML and Vulkan, falls back to CPU.
- **Privacy by design.** Audio is deleted as soon as the documents are ready; full notes and transcripts after 15 days.

## Install

Download `Moteinspelaren-<version>-installation.exe` from [Releases](https://github.com/George3235/moteinspelaren/releases) and run it. No administrator is needed. Windows SmartScreen warns because the app is not code-signed (a certificate costs money every year): choose **More info**, then **Run anyway**. The SHA-256 is on the release page. On first start a guide downloads the models (2.8 to 7.8 GB). The app and its documents are in Swedish.

## How it works

It records a call (microphone and computer sound as two synced tracks) or an in-person meeting, transcribes it with timestamps, tells who said what (sherpa-onnx speaker diarization) and writes meeting notes and a summary with a local language model (Qwen3.5-4B or Ministral-3-8B on llama.cpp). Names and dates the model did not hear are replaced with "ej angivet" (not stated). Documents are exported to Word, PDF or Markdown. The window is pywebview on WebView2 with plain HTML, CSS and JavaScript and no web server.

Measured on an AMD RX 7700 XT: a 60-minute parliament debate is transcribed in 1 min 40 s with the small model and 3 min 47 s with the large one (6 min 31 s and 27 min 39 s on the CPU alone). In the same debate 99.7 % of the lines got the right speaker. All measurements are in [README.md](README.md#mätvärden).

Status: version 0.1. It has not yet been tested on many computers or on long real meetings.

## Development

```powershell
uv sync
uv run moteinspelaren app                 # the window
uv run moteinspelaren hardware
uv run moteinspelaren models download
uv run moteinspelaren record              # P pause, K sensitive point, S stop
uv run moteinspelaren transcribe          # latest meeting -> transkript.json
uv run moteinspelaren diarize             # a speaker on every line
uv run moteinspelaren rename "Talare 2" "Anna Ek"
uv run moteinspelaren summarize           # anteckningar.md + sammanfattning.md
uv run moteinspelaren process             # every step not yet done, then deletes the audio
```

`installer\build.ps1` builds the installer with PyInstaller and Inno Setup. The full plan and the decision log are in Swedish: [PLAN.md](PLAN.md), [docs/beslut.md](docs/beslut.md).
