# English Speaking Coach

A local Windows web app built with **Python + FastAPI**, **Azure Speech SDK** (Pronunciation Assessment & Neural Text-to-Speech), and **Anthropic Claude (`claude-haiku-5-5`) with automatic fallback** (secondary Anthropic key and/or Groq) to help English learners improve pronunciation, fluency, speaking pace, grammar, and natural phrasing.

## Features

- **Free Speaking (up to 30 seconds)**:
  - Records directly in the browser as **16 kHz, 16-bit mono PCM WAV** with live microphone selector, voice-level indicator, animated frequency equalizer bars, and automatic gain normalization.
  - Scores **Pronunciation, Accuracy, Fluency, Speaking Speed (WPM)** with a visual pace meter (*Too Slow / Slightly Slow / Ideal Pace 115–155 WPM / Slightly Fast / Too Fast*), and word-by-word clarity highlighting words **below 60**.
  - Returns simple-English grammar & naturalness JSON feedback (`is_correct`, `corrected`, `reason`, `more_natural`) while preserving meaning and ignoring punctuation/capitalization.
- **Read Aloud (up to 2 minutes) + AI Story Generator**:
  - Includes **8 built-in 6–9 line stories** in a **Select a Story** dropdown, plus a **Custom Paragraph** mode.
  - **AI Story Generator**: Type any topic (e.g., *tech interview, cricket, travel, space*) and choose **Easy / Medium / Hard** to generate a fresh 6–8 line story anytime.
  - Displays Pronunciation, Accuracy, Fluency, Completeness, WPM pace, an inline color-coded passage diff, and dedicated lists for **skipped, added, repeated, and misread** words.
- **Neural Text-to-Speech Playback**:
  - Click **Play Better Sentence**, **Listen**, **Hear Story**, or any individual word chip to hear natural `en-US` pronunciation with selectable US neural voices.
- **History, Progress Trend Chart & Daily Practice Streak**:
  - Saves every session locally in SQLite (`coach_history.db`).
  - Tracks your **Daily Practice Streak**, best streak, and **Last 7 Days** consistency strip.
  - Plots an interactive **Progress Over Time** SVG chart for Pronunciation, Accuracy, and Fluency across sessions, plus your most mispronounced words (`< 60`), grammar notes, and read-aloud tendencies.
- **Resilient Grammar & Story Fallback**:
  - Tries `ANTHROPIC_API_KEY` (`claude-haiku-5-5`) first, retries once with `ANTHROPIC_API_KEY_FALLBACK` on auth/billing/rate-limit/server errors, and falls back to `GROQ_API_KEY` if configured. If all AI providers fail, your transcript and pronunciation scores are still displayed with a clear message.
- **Privacy & Security by Default**:
  - Uploaded audio files are deleted immediately after scoring (even if an error occurs).
  - API keys live only in `.env` (excluded by `.gitignore`) and are never logged, committed, or sent to the browser.

## Prerequisites (Windows)

- **Python 3.12** (recommended for `azure-cognitiveservices-speech` wheels)
- A microphone + modern browser (Chrome or Edge) on `http://127.0.0.1:8000`

## Setup & Run on Windows (PowerShell)

1. **Clone the repository and open PowerShell in the folder:**
   ```powershell
   git clone https://github.com/datta0312/Voice_Agent.git
   cd Voice_Agent
   ```

2. **Create a Python 3.12 virtual environment and install dependencies:**
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Create `.env` from `.env.example` and add your keys:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Fill in your keys inside `.env`:
   ```env
   SPEECH_KEY=your_azure_speech_key
   SPEECH_REGION=eastasia
   ANTHROPIC_API_KEY=
   ANTHROPIC_API_KEY_FALLBACK=
   GROQ_API_KEY=your_groq_key
   ```

4. **Start the app (FastAPI serves both backend API and frontend UI):**
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```

5. **Open in your browser:**
   Navigate to **http://127.0.0.1:8000** and allow microphone access when prompted.

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Project Structure

```text
Voice_Agent/
├── app/
│   ├── main.py             # FastAPI routes, static file serving, temp audio cleanup
│   ├── config.py           # .env loader and secret redaction helpers
│   ├── speech_service.py   # Azure Pronunciation Assessment, WPM pace & Neural TTS
│   ├── grammar_service.py  # Claude claude-haiku-5-5 + fallback chain & AI story generator
│   ├── alignment.py        # Read-aloud diff engine (skipped, added, repeated, misread)
│   └── database.py         # SQLite history, streaks, progress trend & mistake analytics
├── static/
│   ├── index.html          # Studio UI (Free Speaking, Read Aloud, History & Progress)
│   ├── styles.css          # Dark/Light responsive theme, pace meter, streak & SVG chart
│   └── app.js              # 16 kHz mono WAV recorder, story generator, equalizer & UI logic
├── tests/
│   └── test_app.py         # Automated unit & integration tests
├── .env.example            # Blank environment template
├── .gitignore              # Excludes .env, .venv, SQLite DB, and temp audio
└── requirements.txt        # Python dependencies
```
