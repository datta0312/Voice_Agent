/* English Speaking Coach — Studio UI, AI Story Generator, WPM Pace, Streaks & Progress Chart */

(() => {
  "use strict";

  const BUILTIN_STORIES = [
    {
      id: "rainy-train",
      title: "The Rainy Morning Train",
      level: "Everyday Story",
      text:
        "It started raining heavily just as Maya stepped out of her apartment building with an umbrella in one hand and her backpack in the other.\n" +
        "She walked quickly down the quiet street, dodging small puddles that reflected the soft orange glow of the streetlights.\n" +
        "When she reached the train station, the platform was already crowded with commuters shaking water off their coats and checking their watches.\n" +
        "A few minutes later, the express train glided smoothly into view, and everyone stepped forward in a calm, orderly line.\n" +
        "Maya found a seat near the window, wiped the mist from the glass, and watched the city slowly wake up through the falling rain.\n" +
        "By the time she arrived at her stop, the clouds had begun to break, leaving a cool breeze and a bright ribbon of sunlight across the sky.",
    },
    {
      id: "corner-bakery",
      title: "The Little Neighborhood Bakery",
      level: "Warm Story",
      text:
        "Every Saturday morning, the warm smell of freshly baked cinnamon rolls drifted down Maple Street long before the shops opened.\n" +
        "Inside the tiny corner bakery, Mr. Alvarez dusted flour across the wooden counter while humming an old tune from his childhood.\n" +
        "His regulars knew him by name, and he always remembered who preferred crusty sourdough bread and who loved sweet almond croissants.\n" +
        "At eight o'clock sharp, the brass bell above the door chimed as neighbors stepped inside to escape the chilly morning air.\n" +
        "Children pressed their noses against the glass display case, trying to choose between blueberry muffins and warm chocolate cookies.\n" +
        "More than just a place to buy breakfast, the little bakery had quietly become the heart of the entire neighborhood.",
    },
    {
      id: "first-day-work",
      title: "First Day at a New Job",
      level: "Workplace Story",
      text:
        "Daniel adjusted his collar outside the glass doors of the office building and took a slow, steady breath before walking inside.\n" +
        "Starting a new role always felt a little intimidating, especially when you had to remember dozens of new names and routines.\n" +
        "At the reception desk, his team lead greeted him with a warm smile and walked him through the bright open workspace.\n" +
        "During the morning stand-up meeting, Daniel listened carefully, took clear notes, and asked two thoughtful questions about the upcoming launch.\n" +
        "At lunch, a couple of coworkers invited him to join them at a nearby cafe and shared helpful tips about working on the team.\n" +
        "By five o'clock, his nervousness had faded completely, replaced by genuine excitement for the projects waiting ahead.",
    },
    {
      id: "mountain-weekend",
      title: "A Weekend Trip to the Mountains",
      level: "Travel & Nature",
      text:
        "After a busy month of deadlines, Elena and her friends packed a small cooler, loaded their hiking boots into the trunk, and drove toward the hills.\n" +
        "As the highway climbed higher, the noise of the city faded away and tall pine trees lined both sides of the winding road.\n" +
        "They arrived at their wooden cabin just before sunset, when the mountain peaks turned deep gold and violet against the evening sky.\n" +
        "Early the next morning, they followed a narrow trail past a rushing stream where cold, crystal-clear water tumbled over smooth gray stones.\n" +
        "Near the summit, they paused on a wide rocky overlook, catching their breath while hawks circled effortlessly above the valley below.\n" +
        "Sharing hot tea from a thermos in the crisp mountain air reminded them how refreshing a simple weekend outdoors could be.",
    },
    {
      id: "small-habits",
      title: "The Power of Small Daily Habits",
      level: "Personal Growth",
      text:
        "Many people believe that real improvement requires dramatic effort, long hours, and sudden bursts of motivation.\n" +
        "In reality, lasting progress almost always comes from small, repeatable habits practiced quietly every single day.\n" +
        "Reading five pages before bed, speaking aloud for ten minutes each morning, or writing a short summary after work may seem tiny on day one.\n" +
        "Yet over several weeks, those gentle routines build real momentum and make difficult skills feel surprisingly natural.\n" +
        "When you miss a day, the smartest response is not to feel discouraged, but simply to return to your rhythm the very next morning.\n" +
        "Step by step, steady consistency achieves far more than waiting for the perfect moment to begin.",
    },
    {
      id: "airport-adventure",
      title: "Lost Luggage at the Airport",
      level: "Travel Story",
      text:
        "When Rahul stepped off the long international flight, he stretched his shoulders and headed straight toward the baggage claim carousel.\n" +
        "One by one, passengers grabbed their suitcases and rolled them toward the exit until the conveyor belt was completely empty.\n" +
        "Unfortunately, his dark blue suitcase was nowhere in sight, and all of his warm jackets were packed neatly inside it.\n" +
        "Instead of panicking, he walked calmly to the airline service desk, presented his baggage tag, and explained the situation clearly.\n" +
        "The helpful agent tracked the bag within minutes and discovered it had stayed behind at the connecting airport by mistake.\n" +
        "She arranged free courier delivery to his hotel, and by breakfast the next morning, his suitcase arrived safely at the front desk.",
    },
    {
      id: "dinner-friends",
      title: "Cooking Dinner for Old Friends",
      level: "Everyday Story",
      text:
        "On Sunday afternoon, Priya cleared the kitchen table, turned on her favorite acoustic playlist, and laid out fresh vegetables and fragrant spices.\n" +
        "Three of her closest college friends were visiting from out of town, and she wanted to welcome them with a homemade meal.\n" +
        "She simmered a rich tomato sauce on the stove, roasted garlic bread in the oven, and tossed a crisp salad with lemon dressing.\n" +
        "Right at seven o'clock, laughter filled the hallway as her friends arrived carrying dessert and colorful flowers.\n" +
        "For the next three hours, they traded stories about work, travel, and funny memories from their university days.\n" +
        "Even though the kitchen was messy afterward, the warm evening together was worth every single minute of preparation.",
    },
    {
      id: "pronunciation-workout",
      title: "The Pronunciation Workout",
      level: "Pronunciation Challenge",
      text:
        "On Thursday afternoon, three thoughtful colleagues walked through the busy neighborhood library to review their quarterly schedule.\n" +
        "Although the weather was thoroughly unpredictable, they were determined to finish every detail of their presentation before Friday morning.\n" +
        "Victoria carefully verified the visual charts, while Robert practiced reading complex technical vocabulary aloud with steady rhythm and clarity.\n" +
        "Whenever a tricky phrase felt uncomfortable, they slowed down, articulated each consonant cleanly, and repeated the sentence smoothly.\n" +
        "They realized that clear communication depends less on speaking quickly and more on pausing naturally between important ideas.\n" +
        "By the end of the rehearsal, their voices sounded confident, relaxed, and genuinely engaging to anyone listening.",
    },
  ];

  const GENERATED_STORAGE_KEY = "coach_ai_stories_v1";
  const TARGET_SAMPLE_RATE = 16000;
  const FREE_MAX_SEC = 30;
  const READ_MAX_SEC = 120;

  let activeTab = "free";
  let currentGrammar = null;
  let toastTimer = null;
  let currentAudioUrl = null;
  let selectedDifficulty = "medium";
  let generatedStories = loadSavedGeneratedStories();
  let lastTrendData = [];
  const activeSeries = { pronunciation: true, accuracy: true, fluency: true };

  const $ = (id) => document.getElementById(id);

  function loadSavedGeneratedStories() {
    try {
      const raw = localStorage.getItem(GENERATED_STORAGE_KEY);
      const parsed = raw ? JSON.parse(raw) : [];
      return Array.isArray(parsed) ? parsed.slice(0, 15) : [];
    } catch {
      return [];
    }
  }

  function saveGeneratedStories() {
    try {
      localStorage.setItem(GENERATED_STORAGE_KEY, JSON.stringify(generatedStories.slice(0, 15)));
    } catch {
      // Ignore quota errors
    }
  }

  // ======================== Theme & Tabs ========================
  function initTheme() {
    const saved = localStorage.getItem("coach_theme") || "dark";
    applyTheme(saved);
    $("themeToggle").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next);
      localStorage.setItem("coach_theme", next);
    });
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    $("themeIconSun").classList.toggle("hidden", theme === "light");
    $("themeIconMoon").classList.toggle("hidden", theme === "dark");
  }

  function switchTab(target) {
    if (target === activeTab) return;
    activeTab = target;
    document.querySelectorAll(".nav-tab").forEach((b) => {
      const isAct = b.dataset.tab === target;
      b.classList.toggle("active", isAct);
      b.setAttribute("aria-selected", String(isAct));
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `tab-${target}`);
    });
    if (target === "history") {
      loadHistoryAndMistakes();
    }
  }

  function initTabs() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    $("topStreakPill").addEventListener("click", () => switchTab("history"));
  }

  // ======================== Microphone Device Selector ========================
  async function refreshMicDevices() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const inputs = devices.filter((d) => d.kind === "audioinput");
      const select = $("micSelect");
      const previous = select.value || localStorage.getItem("coach_mic_id") || "";

      select.innerHTML = `<option value="">Default Microphone</option>`;
      inputs.forEach((dev, idx) => {
        if (!dev.deviceId || dev.deviceId === "default") return;
        const opt = document.createElement("option");
        opt.value = dev.deviceId;
        opt.textContent = dev.label || `Microphone ${idx + 1}`;
        select.appendChild(opt);
      });

      if (previous && [...select.options].some((o) => o.value === previous)) {
        select.value = previous;
      }
    } catch {
      // Ignore before permission
    }
  }

  function initMicSelector() {
    const select = $("micSelect");
    select.addEventListener("change", () => {
      localStorage.setItem("coach_mic_id", select.value);
    });
    refreshMicDevices();
    if (navigator.mediaDevices && navigator.mediaDevices.addEventListener) {
      navigator.mediaDevices.addEventListener("devicechange", refreshMicDevices);
    }
  }

  // ======================== Toast & Initial Status ========================
  function showToast(msg, type = "info") {
    const el = $("toast");
    el.textContent = msg;
    el.className = `toast ${type}`;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 4500);
  }

  async function loadHealthAndTopStreak() {
    try {
      const [healthRes, mistakesRes] = await Promise.all([
        fetch("/api/health"),
        fetch("/api/mistakes"),
      ]);
      const health = await healthRes.json();
      const alertBox = $("setupAlert");
      if (!health.speech_configured) {
        alertBox.textContent =
          "Speech scoring is not configured yet. Please add SPEECH_KEY and SPEECH_REGION in your .env file and restart the server.";
        alertBox.classList.remove("hidden");
      } else {
        alertBox.classList.add("hidden");
      }

      if (mistakesRes.ok) {
        const mistakes = await mistakesRes.json();
        updateTopStreakBadge(mistakes.streak);
      }
    } catch {
      showToast("Could not connect to the local server.", "error");
    }
  }

  function updateTopStreakBadge(streak) {
    const days = streak?.current_streak ?? 0;
    $("topStreakText").textContent = `${days}d streak`;
  }

  // ======================== High-Clarity WAV Recorder ========================
  class WavRecorder {
    constructor({ canvasId, timerId, stateId, progressId, micBadgeId, maxSec, onComplete }) {
      this.canvas = $(canvasId);
      this.timerEl = $(timerId);
      this.stateEl = $(stateId);
      this.progressEl = $(progressId);
      this.micBadgeEl = $(micBadgeId);
      this.maxSec = maxSec;
      this.onComplete = onComplete;

      this.isRecording = false;
      this.stopping = false;
      this.stream = null;
      this.audioCtx = null;
      this.sourceNode = null;
      this.processorNode = null;
      this.silentGain = null;
      this.analyser = null;
      this.chunks = [];
      this.inputSampleRate = TARGET_SAMPLE_RATE;
      this.startTime = 0;
      this.rafId = null;
      this.timerInterval = null;
      this.peakSeen = 0;

      this.drawIdleBars();
    }

    drawIdleBars() {
      const ctx = this.canvas.getContext("2d");
      const { width, height } = this.canvas;
      ctx.clearRect(0, 0, width, height);
      const bars = 46;
      const gap = 5;
      const barW = (width - gap * (bars + 1)) / bars;
      ctx.fillStyle = "rgba(148, 163, 184, 0.24)";
      for (let i = 0; i < bars; i++) {
        const x = gap + i * (barW + gap);
        const h = 6 + Math.sin(i * 0.45) * 3;
        const y = (height - h) / 2;
        roundRect(ctx, x, y, barW, h, 3);
      }
    }

    formatTime(sec) {
      const s = Math.max(0, Math.floor(sec));
      const mm = String(Math.floor(s / 60)).padStart(2, "0");
      const ss = String(s % 60).padStart(2, "0");
      return `${mm}:${ss}`;
    }

    async start() {
      if (this.isRecording || this.stopping) return;
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showToast("Microphone recording requires Chrome or Edge on localhost.", "error");
        return;
      }

      const selectedMicId = $("micSelect").value;
      const audioConstraints = {
        channelCount: { ideal: 1 },
        sampleRate: { ideal: TARGET_SAMPLE_RATE },
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      };
      if (selectedMicId) {
        audioConstraints.deviceId = { exact: selectedMicId };
      }

      try {
        this.stream = await navigator.mediaDevices.getUserMedia({ audio: audioConstraints });
      } catch (err) {
        if (selectedMicId) {
          this.stream = await navigator.mediaDevices.getUserMedia({
            audio: {
              channelCount: { ideal: 1 },
              echoCancellation: true,
              noiseSuppression: true,
              autoGainControl: true,
            },
          });
        } else {
          throw err;
        }
      }

      refreshMicDevices();

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      try {
        this.audioCtx = new AudioCtx({ sampleRate: TARGET_SAMPLE_RATE });
      } catch {
        this.audioCtx = new AudioCtx();
      }
      if (this.audioCtx.state === "suspended") {
        await this.audioCtx.resume();
      }

      this.inputSampleRate = this.audioCtx.sampleRate;
      this.sourceNode = this.audioCtx.createMediaStreamSource(this.stream);
      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.78;

      this.processorNode = this.audioCtx.createScriptProcessor(2048, 1, 1);
      this.silentGain = this.audioCtx.createGain();
      this.silentGain.gain.value = 0;

      this.chunks = [];
      this.peakSeen = 0;

      this.processorNode.onaudioprocess = (event) => {
        if (!this.isRecording) return;
        const input = event.inputBuffer.getChannelData(0);
        const copy = new Float32Array(input.length);
        let localPeak = 0;
        for (let i = 0; i < input.length; i++) {
          const v = input[i];
          copy[i] = v;
          const a = Math.abs(v);
          if (a > localPeak) localPeak = a;
        }
        if (localPeak > this.peakSeen) this.peakSeen = localPeak;
        this.chunks.push(copy);
      };

      this.sourceNode.connect(this.analyser);
      this.analyser.connect(this.processorNode);
      this.processorNode.connect(this.silentGain);
      this.silentGain.connect(this.audioCtx.destination);

      this.isRecording = true;
      this.stopping = false;
      this.startTime = performance.now();
      this.stateEl.textContent = "Listening — speak clearly";
      this.stateEl.classList.add("live");
      this.micBadgeEl.textContent = "Listening...";
      this.micBadgeEl.className = "mic-level-badge";

      this.timerInterval = setInterval(() => {
        const elapsed = (performance.now() - this.startTime) / 1000;
        const clamped = Math.min(elapsed, this.maxSec);
        this.timerEl.textContent = `${this.formatTime(clamped)} / ${this.formatTime(this.maxSec)}`;
        this.progressEl.style.width = `${Math.min(100, (clamped / this.maxSec) * 100)}%`;
        if (elapsed >= this.maxSec) {
          this.stop();
        }
      }, 100);

      this.renderLiveBars();
    }

    renderLiveBars() {
      if (!this.isRecording || !this.analyser) return;
      const ctx = this.canvas.getContext("2d");
      const { width, height } = this.canvas;
      const freqData = new Uint8Array(this.analyser.frequencyBinCount);
      const timeData = new Uint8Array(this.analyser.frequencyBinCount);
      this.analyser.getByteFrequencyData(freqData);
      this.analyser.getByteTimeDomainData(timeData);

      let sumSq = 0;
      for (let i = 0; i < timeData.length; i++) {
        const norm = (timeData[i] - 128) / 128;
        sumSq += norm * norm;
      }
      const rms = Math.sqrt(sumSq / timeData.length);
      if (rms > 0.018) {
        this.micBadgeEl.textContent = "Clear voice detected";
        this.micBadgeEl.className = "mic-level-badge good";
      } else {
        this.micBadgeEl.textContent = "Speak closer / louder";
        this.micBadgeEl.className = "mic-level-badge low";
      }

      ctx.clearRect(0, 0, width, height);
      const bars = 46;
      const gap = 5;
      const barW = (width - gap * (bars + 1)) / bars;
      const grad = ctx.createLinearGradient(0, 0, width, 0);
      grad.addColorStop(0, "#6366f1");
      grad.addColorStop(0.5, "#22d3ee");
      grad.addColorStop(1, "#a855f7");
      ctx.fillStyle = grad;

      for (let i = 0; i < bars; i++) {
        const bin = Math.min(freqData.length - 1, Math.floor((i / bars) * (freqData.length * 0.65)));
        const mag = freqData[bin] / 255;
        const barH = Math.max(8, mag * (height - 18));
        const x = gap + i * (barW + gap);
        const y = (height - barH) / 2;
        roundRect(ctx, x, y, barW, barH, 4);
      }

      this.rafId = requestAnimationFrame(() => this.renderLiveBars());
    }

    stop() {
      if (!this.isRecording || this.stopping) return;
      this.stopping = true;
      this.stateEl.textContent = "Finishing capture...";
      setTimeout(() => this._finalizeStop(), 250);
    }

    _finalizeStop() {
      this.isRecording = false;
      this.stopping = false;

      clearInterval(this.timerInterval);
      cancelAnimationFrame(this.rafId);

      if (this.processorNode) {
        this.processorNode.onaudioprocess = null;
        this.processorNode.disconnect();
      }
      if (this.silentGain) this.silentGain.disconnect();
      if (this.analyser) this.analyser.disconnect();
      if (this.sourceNode) this.sourceNode.disconnect();
      if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
      if (this.audioCtx && this.audioCtx.state !== "closed") {
        this.audioCtx.close().catch(() => {});
      }

      this.stateEl.textContent = "Preparing audio...";
      this.stateEl.classList.remove("live");
      this.micBadgeEl.textContent = "Processing...";
      this.micBadgeEl.className = "mic-level-badge";
      this.drawIdleBars();

      const captured = this.chunks;
      const peak = this.peakSeen;
      this.chunks = [];

      if (peak < 0.004) {
        showToast(
          "Your microphone captured almost no sound. Try selecting a different microphone in the top bar.",
          "error"
        );
        this.resetUI("Ready to record");
        this.onComplete(null);
        return;
      }

      const wavBlob = encodeCleanMono16kWav(captured, this.inputSampleRate);
      this.onComplete(wavBlob);
    }

    resetUI(label) {
      this.timerEl.textContent = `00:00 / ${this.formatTime(this.maxSec)}`;
      this.progressEl.style.width = "0%";
      this.stateEl.textContent = label;
      this.stateEl.classList.remove("live");
      this.micBadgeEl.textContent = "Mic ready";
      this.micBadgeEl.className = "mic-level-badge";
      this.drawIdleBars();
    }
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
    ctx.fill();
  }

  function mergeBuffers(chunks) {
    let total = 0;
    for (const c of chunks) total += c.length;
    const merged = new Float32Array(total);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    return merged;
  }

  function removeDcAndNormalize(samples) {
    if (!samples.length) return samples;
    let sum = 0;
    for (let i = 0; i < samples.length; i++) sum += samples[i];
    const mean = sum / samples.length;

    let peak = 0;
    const out = new Float32Array(samples.length);
    for (let i = 0; i < samples.length; i++) {
      const v = samples[i] - mean;
      out[i] = v;
      const a = Math.abs(v);
      if (a > peak) peak = a;
    }

    if (peak > 0.005 && peak < 0.72) {
      const gain = Math.min(6.0, 0.75 / peak);
      for (let i = 0; i < out.length; i++) {
        out[i] = Math.max(-0.98, Math.min(0.98, out[i] * gain));
      }
    }
    return out;
  }

  function downsampleBuffer(samples, inputRate, targetRate) {
    if (inputRate === targetRate) return samples;
    const ratio = inputRate / targetRate;
    const newLength = Math.max(1, Math.round(samples.length / ratio));
    const result = new Float32Array(newLength);
    let offsetResult = 0;
    let offsetBuffer = 0;
    while (offsetResult < result.length) {
      const nextOffsetBuffer = Math.min(samples.length, Math.round((offsetResult + 1) * ratio));
      let accum = 0;
      let count = 0;
      for (let i = offsetBuffer; i < nextOffsetBuffer; i++) {
        accum += samples[i];
        count++;
      }
      result[offsetResult] = count > 0 ? accum / count : 0;
      offsetResult++;
      offsetBuffer = nextOffsetBuffer;
    }
    return result;
  }

  function encodeCleanMono16kWav(chunks, inputSampleRate) {
    const merged = mergeBuffers(chunks);
    const downsampled = downsampleBuffer(merged, inputSampleRate, TARGET_SAMPLE_RATE);
    const cleaned = removeDcAndNormalize(downsampled);
    const dataLength = cleaned.length * 2;
    const buffer = new ArrayBuffer(44 + dataLength);
    const view = new DataView(buffer);

    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
    };

    writeStr(0, "RIFF");
    view.setUint32(4, 36 + dataLength, true);
    writeStr(8, "WAVE");
    writeStr(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, TARGET_SAMPLE_RATE, true);
    view.setUint32(28, TARGET_SAMPLE_RATE * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, "data");
    view.setUint32(40, dataLength, true);

    let offset = 44;
    for (let i = 0; i < cleaned.length; i++, offset += 2) {
      const s = Math.max(-1, Math.min(1, cleaned[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    }

    return new Blob([buffer], { type: "audio/wav" });
  }

  // ======================== Speech Playback ========================
  async function playTTS(text, buttonEl = null) {
    const cleaned = (text || "").trim();
    if (!cleaned) return;

    const voice = $("voiceSelect").value;
    if (buttonEl) {
      buttonEl.disabled = true;
      buttonEl.classList.add("playing");
    }

    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleaned, voice }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Speech playback failed." }));
        throw new Error(err.detail || "Speech playback failed.");
      }

      const blob = await res.blob();
      if (currentAudioUrl) URL.revokeObjectURL(currentAudioUrl);
      currentAudioUrl = URL.createObjectURL(blob);

      const audio = $("ttsAudio");
      audio.src = currentAudioUrl;
      await audio.play();
    } catch (err) {
      showToast(err.message || "Could not play speech.", "error");
    } finally {
      if (buttonEl) {
        buttonEl.disabled = false;
        buttonEl.classList.remove("playing");
      }
    }
  }

  // ======================== Shared Visual Helpers ========================
  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function scoreColor(val) {
    if (val >= 80) return "#10b981";
    if (val >= 60) return "#f59e0b";
    return "#f43f5e";
  }

  function scoreBand(val) {
    if (val >= 85) return "Excellent";
    if (val >= 70) return "Good";
    if (val >= 60) return "Fair";
    return "Needs Practice";
  }

  function renderGauges(container, items) {
    const radius = 43;
    const circumference = 2 * Math.PI * radius;

    container.innerHTML = items
      .map(({ label, value }) => {
        const num = typeof value === "number" ? Math.round(value) : 0;
        const clamped = Math.max(0, Math.min(100, num));
        const offset = circumference - (clamped / 100) * circumference;
        const color = scoreColor(clamped);
        return `
          <div class="gauge-item">
            <svg class="gauge-svg" viewBox="0 0 112 112">
              <circle class="gauge-bg" cx="56" cy="56" r="${radius}"></circle>
              <circle class="gauge-arc" cx="56" cy="56" r="${radius}"
                stroke="${color}"
                stroke-dasharray="${circumference}"
                stroke-dashoffset="${offset}">
              </circle>
              <text class="gauge-val" x="56" y="63" text-anchor="middle">${clamped}</text>
            </svg>
            <span class="gauge-label">${escapeHtml(label)}</span>
            <span class="gauge-sub" style="color:${color}">${scoreBand(clamped)}</span>
          </div>
        `;
      })
      .join("");
  }

  function renderPaceWidget(container, pace) {
    if (!pace || pace.wpm == null) {
      container.classList.add("hidden");
      return;
    }
    container.classList.remove("hidden");
    // Map WPM [60 .. 210] to [4% .. 96%] on the speedometer bar
    const pct = Math.max(4, Math.min(96, ((pace.wpm - 60) / (210 - 60)) * 100));
    container.innerHTML = `
      <div class="pace-info">
        <div class="pace-top-row">
          <span class="pace-wpm-num">${escapeHtml(pace.wpm)} WPM</span>
          <span class="pace-badge ${escapeHtml(pace.status || "neutral")}">${escapeHtml(pace.label)}</span>
        </div>
        <p class="pace-tip">${escapeHtml(pace.tip || "")}</p>
      </div>
      <div class="pace-meter">
        <div class="pace-bar-track">
          <div class="pace-pin" style="left: ${pct.toFixed(1)}%"></div>
        </div>
        <div class="pace-scale">
          <span>Too Slow</span>
          <span class="ideal-zone">Ideal (115–155 WPM)</span>
          <span>Too Fast</span>
        </div>
      </div>
    `;
  }

  function renderWordChips(container, words) {
    if (!words || !words.length) {
      container.innerHTML = `<span class="muted small-text">No individual word scores returned.</span>`;
      return;
    }
    container.innerHTML = "";
    words.forEach((w) => {
      const score = Math.round(Number(w.accuracy_score || 0));
      const cls = score < 60 ? "low" : score < 80 ? "mid" : "good";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `word-chip ${cls}`;
      btn.title = `Clarity: ${score}/100 — Click to hear "${w.word}"`;
      btn.innerHTML = `<span>${escapeHtml(w.word)}</span><span class="w-score">${score}</span>`;
      btn.addEventListener("click", () => playTTS(w.word, btn));
      container.appendChild(btn);
    });
  }

  function setRecordButtonState(btn, labelEl, isRecording, idleText) {
    btn.classList.toggle("recording", isRecording);
    labelEl.textContent = isRecording ? "Stop & Analyze" : idleText;
  }

  // ======================== Free Speaking Flow ========================
  let freeRecorder = null;

  function initFreeSpeaking() {
    document.querySelectorAll("#tab-free .prompt-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#tab-free .prompt-chip").forEach((c) => c.classList.remove("selected"));
        chip.classList.add("selected");
        const box = $("activePromptBox");
        box.textContent = `Prompt: ${chip.dataset.prompt}`;
        box.classList.remove("hidden");
      });
    });

    freeRecorder = new WavRecorder({
      canvasId: "freeWaveform",
      timerId: "freeTimer",
      stateId: "freeRecState",
      progressId: "freeProgressBar",
      micBadgeId: "freeMicBadge",
      maxSec: FREE_MAX_SEC,
      onComplete: (blob) => {
        if (!blob) {
          setRecordButtonState($("freeRecordBtn"), $("freeRecordLabel"), false, "Start Speaking");
          return;
        }
        submitFreeSpeaking(blob);
      },
    });

    const recBtn = $("freeRecordBtn");
    const recLabel = $("freeRecordLabel");

    recBtn.addEventListener("click", async () => {
      if (freeRecorder.isRecording) {
        freeRecorder.stop();
        setRecordButtonState(recBtn, recLabel, false, "Start Speaking");
      } else {
        try {
          await freeRecorder.start();
          setRecordButtonState(recBtn, recLabel, true, "Start Speaking");
        } catch {
          showToast("Microphone access was blocked or unavailable. Check browser mic permissions.", "error");
        }
      }
    });

    $("freeFileInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      submitFreeSpeaking(file, file.name);
      e.target.value = "";
    });

    $("playCorrectedBtn").addEventListener("click", () => {
      if (currentGrammar?.corrected) playTTS(currentGrammar.corrected, $("playCorrectedBtn"));
    });
    $("playNaturalBtn").addEventListener("click", () => {
      if (currentGrammar?.more_natural) playTTS(currentGrammar.more_natural, $("playNaturalBtn"));
    });
  }

  async function submitFreeSpeaking(audioBlob, filename = "free_speaking.wav") {
    const recBtn = $("freeRecordBtn");
    const recLabel = $("freeRecordLabel");
    setRecordButtonState(recBtn, recLabel, false, "Start Speaking");
    recBtn.disabled = true;
    $("freeLoading").classList.remove("hidden");

    try {
      const formData = new FormData();
      formData.append("audio", audioBlob, filename);

      const res = await fetch("/api/free-speaking", {
        method: "POST",
        body: formData,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Could not analyze recording.");
      }

      renderFreeSpeakingResult(data);
      loadHealthAndTopStreak();
      showToast("Analysis complete! Saved to your practice history.", "success");
    } catch (err) {
      showToast(err.message || "Error analyzing speech.", "error");
    } finally {
      recBtn.disabled = false;
      $("freeLoading").classList.add("hidden");
      freeRecorder.resetUI("Click Start Speaking and talk clearly");
    }
  }

  function renderFreeSpeakingResult(data) {
    $("freeResults").classList.remove("hidden");
    $("freeDurationBadge").textContent = `${data.duration_sec ?? 0}s recording`;

    renderGauges($("freeGauges"), [
      { label: "Pronunciation", value: data.scores.pronunciation },
      { label: "Accuracy", value: data.scores.accuracy },
      { label: "Fluency", value: data.scores.fluency },
    ]);
    renderPaceWidget($("freePaceWidget"), data.pace);

    $("freeTranscript").textContent = `"${data.transcript}"`;
    renderWordChips($("freeWordsList"), data.words);

    const lowWords = data.low_score_words || [];
    const lowBox = $("freeLowWordsBox");
    if (lowWords.length > 0) {
      lowBox.classList.remove("hidden");
      renderWordChips($("freeLowWordsChips"), lowWords);
    } else {
      lowBox.classList.add("hidden");
    }

    currentGrammar = data.grammar;
    const errBanner = $("grammarErrorBanner");
    const content = $("grammarContent");

    if (data.grammar) {
      errBanner.classList.add("hidden");
      content.classList.remove("hidden");

      $("grammarReason").textContent = data.grammar.reason;
      $("grammarCorrected").textContent = data.grammar.corrected;
      $("grammarNatural").textContent = data.grammar.more_natural;
    } else {
      content.classList.add("hidden");
      errBanner.classList.remove("hidden");
      errBanner.textContent =
        data.grammar_error ||
        "Coaching tips are currently unavailable. Your transcript and pronunciation scores are shown above.";
    }

    $("freeResults").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // ======================== Read Aloud + AI Story Generator ========================
  let readRecorder = null;

  function getAllStories() {
    return [
      ...generatedStories,
      ...BUILTIN_STORIES,
      { id: "custom", title: "Custom Paragraph (Paste Your Own)", level: "Custom", text: "" },
    ];
  }

  function populateStoryDropdown(selectedId = null) {
    const storySelect = $("storySelect");
    const current = selectedId || storySelect.value || BUILTIN_STORIES[0].id;

    let html = "";
    if (generatedStories.length > 0) {
      html += `<optgroup label="AI Generated Stories">`;
      html += generatedStories
        .map(
          (s) =>
            `<option value="${escapeHtml(s.id)}">${escapeHtml(s.title)} (${escapeHtml(s.level)})</option>`
        )
        .join("");
      html += `</optgroup>`;
    }

    html += `<optgroup label="Built-in Stories">`;
    html += BUILTIN_STORIES.map(
      (s) =>
        `<option value="${escapeHtml(s.id)}">${escapeHtml(s.title)} (${escapeHtml(s.level)})</option>`
    ).join("");
    html += `</optgroup>`;

    html += `<optgroup label="Custom"><option value="custom">Custom Paragraph (Paste Your Own)</option></optgroup>`;

    storySelect.innerHTML = html;
    if ([...storySelect.options].some((o) => o.value === current)) {
      storySelect.value = current;
    } else {
      storySelect.value = BUILTIN_STORIES[0].id;
    }
  }

  function initReadAloud() {
    const storySelect = $("storySelect");
    const textarea = $("referenceText");

    const updatePassageMeta = () => {
      const words = (textarea.value.trim().match(/\S+/g) || []).length;
      const estSec = Math.max(10, Math.round((words / 135) * 60));
      $("refWordCount").textContent = `${words} word${words === 1 ? "" : "s"}`;
      $("storyReadTime").textContent =
        words > 0 ? `Estimated reading time: ~${estSec} sec` : "Select or generate a story, or paste your own text";
    };

    const applyStory = (storyId) => {
      const story = getAllStories().find((s) => s.id === storyId) || BUILTIN_STORIES[0];
      $("storyTitleDisplay").textContent = story.title;
      $("storyLevelBadge").textContent = story.level;
      textarea.value = story.text;
      updatePassageMeta();
      if (story.id === "custom") {
        textarea.focus();
      }
    };

    populateStoryDropdown(BUILTIN_STORIES[0].id);
    applyStory(BUILTIN_STORIES[0].id);

    storySelect.addEventListener("change", () => applyStory(storySelect.value));
    textarea.addEventListener("input", () => {
      const selected = getAllStories().find((s) => s.id === storySelect.value);
      if (selected && selected.id !== "custom" && textarea.value.trim() !== selected.text.trim()) {
        storySelect.value = "custom";
        $("storyTitleDisplay").textContent = "Custom Paragraph";
        $("storyLevelBadge").textContent = "Custom";
      }
      updatePassageMeta();
    });

    // Difficulty buttons
    document.querySelectorAll(".diff-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".diff-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        selectedDifficulty = btn.dataset.difficulty;
      });
    });

    // Quick topic chips
    document.querySelectorAll(".mini-topic-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        $("storyTopicInput").value = chip.dataset.topic;
        $("storyTopicInput").focus();
      });
    });

    // Generate New Story action
    const handleGenerateStory = async () => {
      const topic = $("storyTopicInput").value.trim();
      if (!topic) {
        showToast("Type a topic first (for example: cricket, tech interview, or space).", "error");
        $("storyTopicInput").focus();
        return;
      }

      const btn = $("generateStoryBtn");
      const label = $("generateStoryLabel");
      btn.disabled = true;
      label.textContent = "Writing Story...";

      try {
        const res = await fetch("/api/generate-story", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ topic, difficulty: selectedDifficulty }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || "Could not generate a new story.");
        }

        const newStory = {
          id: `ai-${Date.now()}`,
          title: data.title,
          level: `${data.level} · AI`,
          text: data.text,
        };
        generatedStories.unshift(newStory);
        saveGeneratedStories();
        populateStoryDropdown(newStory.id);
        applyStory(newStory.id);
        showToast(`Created "${newStory.title}" — ready to read aloud!`, "success");
      } catch (err) {
        showToast(err.message || "Could not generate story.", "error");
      } finally {
        btn.disabled = false;
        label.textContent = "Generate a New Story";
      }
    };

    $("generateStoryBtn").addEventListener("click", handleGenerateStory);
    $("storyTopicInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        handleGenerateStory();
      }
    });

    $("listenRefBtn").addEventListener("click", () => {
      const txt = textarea.value.trim();
      if (!txt) {
        showToast("Select a story or paste a paragraph first.", "error");
        return;
      }
      playTTS(txt, $("listenRefBtn"));
    });

    readRecorder = new WavRecorder({
      canvasId: "readWaveform",
      timerId: "readTimer",
      stateId: "readRecState",
      progressId: "readProgressBar",
      micBadgeId: "readMicBadge",
      maxSec: READ_MAX_SEC,
      onComplete: (blob) => {
        if (!blob) {
          setRecordButtonState($("readRecordBtn"), $("readRecordLabel"), false, "Start Reading");
          return;
        }
        submitReadAloud(blob);
      },
    });

    const recBtn = $("readRecordBtn");
    const recLabel = $("readRecordLabel");

    recBtn.addEventListener("click", async () => {
      if (readRecorder.isRecording) {
        readRecorder.stop();
        setRecordButtonState(recBtn, recLabel, false, "Start Reading");
      } else {
        if (!textarea.value.trim()) {
          showToast("Please select a story or paste a paragraph before recording.", "error");
          return;
        }
        try {
          await readRecorder.start();
          setRecordButtonState(recBtn, recLabel, true, "Start Reading");
        } catch {
          showToast("Microphone access was blocked or unavailable. Check browser mic permissions.", "error");
        }
      }
    });

    $("readFileInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      if (!textarea.value.trim()) {
        showToast("Please select a story or paste a paragraph first.", "error");
        e.target.value = "";
        return;
      }
      submitReadAloud(file, file.name);
      e.target.value = "";
    });
  }

  async function submitReadAloud(audioBlob, filename = "read_aloud.wav") {
    const recBtn = $("readRecordBtn");
    const recLabel = $("readRecordLabel");
    setRecordButtonState(recBtn, recLabel, false, "Start Reading");
    recBtn.disabled = true;
    $("readLoading").classList.remove("hidden");

    try {
      const formData = new FormData();
      formData.append("audio", audioBlob, filename);
      formData.append("reference_text", $("referenceText").value.trim());

      const res = await fetch("/api/read-aloud", {
        method: "POST",
        body: formData,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || "Could not analyze read-aloud recording.");
      }

      renderReadAloudResult(data);
      loadHealthAndTopStreak();
      showToast("Read-aloud analysis complete!", "success");
    } catch (err) {
      showToast(err.message || "Error analyzing read-aloud audio.", "error");
    } finally {
      recBtn.disabled = false;
      $("readLoading").classList.add("hidden");
      readRecorder.resetUI("Ready to read aloud");
    }
  }

  function renderReadAloudResult(data) {
    $("readResults").classList.remove("hidden");
    $("readDurationBadge").textContent = `${data.duration_sec ?? 0}s reading`;

    renderGauges($("readGauges"), [
      { label: "Pronunciation", value: data.scores.pronunciation },
      { label: "Accuracy", value: data.scores.accuracy },
      { label: "Fluency", value: data.scores.fluency },
      { label: "Completeness", value: data.scores.completeness ?? 0 },
    ]);
    renderPaceWidget($("readPaceWidget"), data.pace);

    const diff = data.diff || {};
    renderAlignedPassage($("readAlignedPassage"), diff.aligned_tokens || []);

    renderSimpleDiffList($("listSkipped"), $("countSkipped"), diff.skipped || [], "No skipped words");
    renderSimpleDiffList($("listAdded"), $("countAdded"), diff.added || [], "No added words");
    renderSimpleDiffList($("listRepeated"), $("countRepeated"), diff.repeated || [], "No repeated words");

    const misread = diff.misread || [];
    $("countMisread").textContent = String(misread.length);
    const misEl = $("listMisread");
    if (!misread.length) {
      misEl.innerHTML = `<span class="clean-zero">No misread words</span>`;
    } else {
      misEl.innerHTML = "";
      misread.forEach((m) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "diff-badge";
        btn.style.cursor = "pointer";
        btn.title = "Click to hear expected word";
        if (m.kind === "substituted" && m.expected.toLowerCase() !== m.spoken.toLowerCase()) {
          btn.textContent = `${m.expected} → ${m.spoken}`;
        } else {
          btn.textContent = `${m.expected} (${Math.round(m.accuracy_score)})`;
        }
        btn.addEventListener("click", () => playTTS(m.expected, btn));
        misEl.appendChild(btn);
      });
    }

    renderWordChips($("readWordsList"), data.words || []);
    $("readResults").scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function renderAlignedPassage(container, tokens) {
    container.innerHTML = "";
    tokens.forEach((t) => {
      const span = document.createElement("span");
      span.className = `tok tok-${t.status}`;
      if (t.status === "correct") {
        span.textContent = t.expected;
        span.title = `Accuracy: ${Math.round(t.accuracy_score)}/100`;
      } else if (t.status === "skipped") {
        span.textContent = t.expected;
        span.title = "Skipped word";
      } else if (t.status === "added") {
        span.textContent = `+${t.spoken}`;
        span.title = "Added extra word";
      } else if (t.status === "repeated") {
        span.textContent = `×2 ${t.spoken}`;
        span.title = "Repeated word";
      } else if (t.status === "misread") {
        if (t.expected && t.spoken && t.expected.toLowerCase() !== t.spoken.toLowerCase()) {
          span.textContent = `${t.expected} (${t.spoken})`;
        } else {
          span.textContent = `${t.expected} [${Math.round(t.accuracy_score)}]`;
        }
        span.title = `Misread · Accuracy: ${Math.round(t.accuracy_score)}/100`;
      }
      container.appendChild(span);
    });
  }

  function renderSimpleDiffList(container, countEl, items, emptyText) {
    countEl.textContent = String(items.length);
    if (!items.length) {
      container.innerHTML = `<span class="clean-zero">${escapeHtml(emptyText)}</span>`;
      return;
    }
    container.innerHTML = items
      .map((w) => `<span class="diff-badge">${escapeHtml(w)}</span>`)
      .join("");
  }

  // ======================== History, Streak & Progress Trend Chart ========================
  function initHistory() {
    $("historyFilter").addEventListener("change", loadHistoryAndMistakes);
    $("refreshHistoryBtn").addEventListener("click", loadHistoryAndMistakes);
    $("clearHistoryBtn").addEventListener("click", async () => {
      if (!confirm("Delete all saved practice history?")) return;
      try {
        await fetch("/api/history", { method: "DELETE" });
        showToast("History cleared.", "success");
        loadHistoryAndMistakes();
      } catch {
        showToast("Could not clear history.", "error");
      }
    });

    document.querySelectorAll("#chartSeriesToggles .series-pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        const key = pill.dataset.series;
        activeSeries[key] = !activeSeries[key];
        pill.classList.toggle("active", activeSeries[key]);
        renderProgressChart(lastTrendData);
      });
    });

    $("closeModalBtn").addEventListener("click", closeModal);
    $("sessionModal").addEventListener("click", (e) => {
      if (e.target === $("sessionModal")) closeModal();
    });
  }

  async function loadHistoryAndMistakes() {
    const mode = $("historyFilter").value;
    const histUrl = mode ? `/api/history?mode=${encodeURIComponent(mode)}` : "/api/history";

    try {
      const [mistakesRes, historyRes] = await Promise.all([
        fetch("/api/mistakes"),
        fetch(histUrl),
      ]);
      const mistakes = await mistakesRes.json();
      const history = await historyRes.json();

      renderStreakBanner(mistakes.streak || {});
      updateTopStreakBadge(mistakes.streak);
      renderSummaryStats(mistakes.summary || {});
      lastTrendData = mistakes.progress_trend || [];
      renderProgressChart(lastTrendData);
      renderCommonMistakes(mistakes);
      renderHistoryList(history.sessions || []);
    } catch {
      showToast("Failed to load practice history.", "error");
    }
  }

  function renderStreakBanner(streak) {
    const current = streak.current_streak ?? 0;
    const best = streak.best_streak ?? 0;
    const activeDays = streak.total_active_days ?? 0;
    const practicedToday = Boolean(streak.practiced_today);

    $("streakCountNum").textContent = String(current);
    $("streakFlameRing").classList.toggle("inactive", current === 0);

    const statusPill = $("streakStatusPill");
    if (practicedToday) {
      statusPill.textContent = "Practiced today — streak active!";
      statusPill.className = "streak-status-pill done";
    } else if (current > 0) {
      statusPill.textContent = "Practice today to keep your streak!";
      statusPill.className = "streak-status-pill";
    } else {
      statusPill.textContent = "Complete 1 session to start your streak";
      statusPill.className = "streak-status-pill";
    }

    $("streakSubtext").textContent = `Best streak: ${best} day${best === 1 ? "" : "s"} · Total active days: ${activeDays}`;

    const strip = $("weekDaysStrip");
    const days = streak.last_7_days || [];
    strip.innerHTML = days
      .map(
        (d) => `
        <div class="day-pill ${d.active ? "active" : ""} ${d.is_today ? "today" : ""}" title="${escapeHtml(d.date)}: ${d.sessions} session${d.sessions === 1 ? "" : "s"}">
          <span class="day-name">${escapeHtml(d.day_label)}</span>
          <span class="day-dot">${d.active ? "✓" : ""}</span>
        </div>
      `
      )
      .join("");
  }

  function renderSummaryStats(s) {
    const cards = [
      { label: "Total Sessions", value: s.total_sessions ?? 0 },
      { label: "Avg Pronunciation", value: s.avg_pronunciation != null ? `${s.avg_pronunciation}` : "—" },
      { label: "Avg Fluency", value: s.avg_fluency != null ? `${s.avg_fluency}` : "—" },
      { label: "Avg Pace", value: s.avg_wpm != null ? `${s.avg_wpm} WPM` : "—" },
      { label: "Words to Practice", value: s.unique_weak_words ?? 0 },
    ];
    $("summaryStats").innerHTML = cards
      .map(
        (c) => `
        <div class="stat-card">
          <div class="stat-label">${escapeHtml(c.label)}</div>
          <div class="stat-value">${escapeHtml(c.value)}</div>
        </div>
      `
      )
      .join("");
  }

  function buildSmoothPath(points) {
    if (!points.length) return "";
    if (points.length === 1) return `M ${points[0].x} ${points[0].y}`;
    let d = `M ${points[0].x.toFixed(1)} ${points[0].y.toFixed(1)}`;
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[i];
      const p1 = points[i + 1];
      const midX = ((p0.x + p1.x) / 2).toFixed(1);
      d += ` C ${midX} ${p0.y.toFixed(1)}, ${midX} ${p1.y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
    }
    return d;
  }

  function renderProgressChart(trend) {
    const wrap = $("progressChartWrap");
    if (!trend || trend.length === 0) {
      wrap.innerHTML = `<div class="empty-state">Complete your first practice session to see your Pronunciation, Accuracy, and Fluency progress chart here.</div>`;
      return;
    }

    const W = 900;
    const H = 250;
    const padL = 42;
    const padR = 22;
    const padT = 18;
    const padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const xFor = (i) =>
      trend.length === 1
        ? padL + plotW / 2
        : padL + (i / (trend.length - 1)) * plotW;
    const yFor = (val) => {
      const v = Math.max(0, Math.min(100, Number(val ?? 0)));
      return padT + plotH - (v / 100) * plotH;
    };

    const seriesMeta = [
      { key: "pronunciation", label: "Pronunciation", color: "#818cf8" },
      { key: "accuracy", label: "Accuracy", color: "#22d3ee" },
      { key: "fluency", label: "Fluency", color: "#10b981" },
    ];

    let gridSvg = "";
    [0, 25, 50, 75, 100].forEach((tick) => {
      const y = yFor(tick);
      gridSvg += `<line class="chart-grid-line" x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}"></line>`;
      gridSvg += `<text class="chart-axis-text" x="${padL - 10}" y="${y + 4}" text-anchor="end">${tick}</text>`;
    });

    // Subtle 60 threshold line
    const y60 = yFor(60);
    gridSvg += `<line class="chart-ref-line" x1="${padL}" y1="${y60}" x2="${W - padR}" y2="${y60}"></line>`;

    // X-axis session labels (up to 7 evenly spaced labels)
    let xLabelsSvg = "";
    const step = Math.max(1, Math.ceil(trend.length / 7));
    trend.forEach((pt, i) => {
      if (i % step === 0 || i === trend.length - 1) {
        const dt = new Date(pt.created_at);
        const lbl = dt.toLocaleDateString(undefined, { month: "short", day: "numeric" });
        xLabelsSvg += `<text class="chart-axis-text" x="${xFor(i)}" y="${H - 10}" text-anchor="middle">${escapeHtml(lbl)}</text>`;
      }
    });

    let pathsSvg = "";
    let dotsSvg = "";

    seriesMeta.forEach((s) => {
      if (!activeSeries[s.key]) return;
      const pts = trend.map((item, i) => ({
        x: xFor(i),
        y: yFor(item[s.key]),
        val: item[s.key],
        idx: i,
      }));
      const linePath = buildSmoothPath(pts);

      if (s.key === "pronunciation" && pts.length > 1) {
        const areaPath = `${linePath} L ${pts[pts.length - 1].x.toFixed(1)} ${(padT + plotH).toFixed(1)} L ${pts[0].x.toFixed(1)} ${(padT + plotH).toFixed(1)} Z`;
        pathsSvg += `<path d="${areaPath}" fill="url(#pronAreaGrad)"></path>`;
      }

      if (pts.length > 1) {
        pathsSvg += `<path d="${linePath}" fill="none" stroke="${s.color}" stroke-width="3" stroke-linecap="round"></path>`;
      }

      pts.forEach((p) => {
        dotsSvg += `<circle class="chart-point" data-idx="${p.idx}" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="5" fill="${s.color}" stroke="#0e1529" stroke-width="2"></circle>`;
      });
    });

    wrap.innerHTML = `
      <svg class="trend-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
        <defs>
          <linearGradient id="pronAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#818cf8" stop-opacity="0.28"></stop>
            <stop offset="100%" stop-color="#818cf8" stop-opacity="0.0"></stop>
          </linearGradient>
        </defs>
        ${gridSvg}
        ${xLabelsSvg}
        ${pathsSvg}
        ${dotsSvg}
      </svg>
      <div id="chartTooltip" class="chart-tooltip hidden"></div>
    `;

    const tooltip = $("chartTooltip");
    wrap.querySelectorAll(".chart-point").forEach((circle) => {
      circle.addEventListener("mouseenter", (e) => {
        const idx = Number(circle.dataset.idx);
        const item = trend[idx];
        if (!item) return;
        const dateStr = new Date(item.created_at).toLocaleString(undefined, {
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        });
        const modeText = item.mode === "free_speaking" ? "Free Speaking" : "Read Aloud";
        tooltip.innerHTML = `
          <div class="tt-date">${escapeHtml(dateStr)} · ${escapeHtml(modeText)}</div>
          <div class="tt-row"><span>Pronunciation</span><strong>${Math.round(item.pronunciation ?? 0)}</strong></div>
          <div class="tt-row"><span>Accuracy</span><strong>${Math.round(item.accuracy ?? 0)}</strong></div>
          <div class="tt-row"><span>Fluency</span><strong>${Math.round(item.fluency ?? 0)}</strong></div>
          ${item.wpm ? `<div class="tt-row"><span>Pace</span><strong>${item.wpm} WPM</strong></div>` : ""}
        `;
        const wrapRect = wrap.getBoundingClientRect();
        const ptRect = e.target.getBoundingClientRect();
        tooltip.style.left = `${ptRect.left - wrapRect.left + ptRect.width / 2}px`;
        tooltip.style.top = `${ptRect.top - wrapRect.top}px`;
        tooltip.classList.remove("hidden");
      });
      circle.addEventListener("mouseleave", () => {
        tooltip.classList.add("hidden");
      });
    });
  }

  function renderCommonMistakes(data) {
    const misWords = data.mispronounced_words || [];
    const misEl = $("commonMispronounced");
    if (!misWords.length) {
      misEl.innerHTML = `<div class="empty-state">No weak words yet. Complete a speaking session to track pronunciation targets.</div>`;
    } else {
      misEl.innerHTML = "";
      misWords.slice(0, 10).forEach((item) => {
        const row = document.createElement("div");
        row.className = "mistake-row";
        row.innerHTML = `
          <div>
            <div class="mistake-word">${escapeHtml(item.word)}</div>
            <div class="mistake-meta">Flagged ${item.count}× · Avg score ${item.avg_score}/100</div>
          </div>
          <button type="button" class="tts-btn">Hear Word</button>
        `;
        const btn = row.querySelector("button");
        btn.addEventListener("click", () => playTTS(item.word, btn));
        misEl.appendChild(row);
      });
    }

    const grammarItems = data.grammar_mistakes || [];
    const grEl = $("commonGrammar");
    if (!grammarItems.length) {
      grEl.innerHTML = `<div class="empty-state">No grammar notes logged yet.</div>`;
    } else {
      grEl.innerHTML = "";
      grammarItems.slice(0, 6).forEach((g) => {
        const item = document.createElement("div");
        item.className = "grammar-mistake-item";
        item.innerHTML = `
          <div class="gm-orig">${escapeHtml(g.original)}</div>
          <div class="gm-fix">${escapeHtml(g.corrected)}</div>
          <div class="gm-reason">${escapeHtml(g.reason)}</div>
        `;
        grEl.appendChild(item);
      });
    }

    const pat = data.read_aloud_patterns || {};
    const boxes = [
      { title: "Often Skipped", items: pat.skipped || [] },
      { title: "Often Added", items: pat.added || [] },
      { title: "Often Repeated", items: pat.repeated || [] },
      { title: "Often Misread", items: pat.misread || [] },
    ];
    $("readPatternsGrid").innerHTML = boxes
      .map(
        (b) => `
        <div class="pattern-box">
          <h4>${escapeHtml(b.title)}</h4>
          <div class="diff-word-list">
            ${
              b.items.length
                ? b.items
                    .slice(0, 6)
                    .map((x) => `<span class="diff-badge">${escapeHtml(x.word)} (${x.count}×)</span>`)
                    .join("")
                : `<span class="muted small-text">None yet</span>`
            }
          </div>
        </div>
      `
      )
      .join("");
  }

  function renderHistoryList(sessions) {
    const list = $("historyList");
    if (!sessions.length) {
      list.innerHTML = `<div class="empty-state">No saved practice sessions yet. Record your first Free Speaking or Read Aloud clip!</div>`;
      return;
    }

    list.innerHTML = "";
    sessions.forEach((s) => {
      const dateStr = new Date(s.created_at).toLocaleString();
      const isFree = s.mode === "free_speaking";
      const row = document.createElement("div");
      row.className = "history-item";
      row.innerHTML = `
        <div class="history-main">
          <div class="history-top">
            <span class="mode-tag ${isFree ? "free" : "read"}">${isFree ? "Free Speaking" : "Read Aloud"}</span>
            <span class="muted small-text">${escapeHtml(dateStr)}</span>
            ${s.duration_sec ? `<span class="muted small-text">· ${s.duration_sec}s</span>` : ""}
          </div>
          <p class="history-text">${escapeHtml(s.transcript)}</p>
        </div>
        <div class="history-scores">
          <span class="score-chip" style="color:${scoreColor(s.pronunciation_score ?? 0)}">Pron ${Math.round(s.pronunciation_score ?? 0)}</span>
          <span class="score-chip">Acc ${Math.round(s.accuracy_score ?? 0)}</span>
          <span class="score-chip">Flu ${Math.round(s.fluency_score ?? 0)}</span>
          ${s.wpm ? `<span class="score-chip">${Math.round(s.wpm)} WPM</span>` : ""}
          <button type="button" class="danger-btn small-btn del-btn" title="Delete session">Delete</button>
        </div>
      `;

      row.querySelector(".del-btn").addEventListener("click", async (e) => {
        e.stopPropagation();
        await fetch(`/api/history/${s.id}`, { method: "DELETE" });
        showToast("Session deleted.", "success");
        loadHistoryAndMistakes();
      });

      row.addEventListener("click", () => openSessionModal(s));
      list.appendChild(row);
    });
  }

  function openSessionModal(s) {
    const isFree = s.mode === "free_speaking";
    $("modalModeBadge").textContent = isFree ? "Free Speaking" : "Read Aloud";
    $("modalTitle").textContent =
      new Date(s.created_at).toLocaleString() + (s.wpm ? ` · ${Math.round(s.wpm)} WPM` : "");

    const body = $("modalBody");
    body.innerHTML = "";

    const scoreLine = document.createElement("div");
    scoreLine.className = "gauges-row" + (isFree ? "" : " gauges-4");
    const gauges = [
      { label: "Pronunciation", value: s.pronunciation_score },
      { label: "Accuracy", value: s.accuracy_score },
      { label: "Fluency", value: s.fluency_score },
    ];
    if (!isFree) gauges.push({ label: "Completeness", value: s.completeness_score ?? 0 });
    renderGauges(scoreLine, gauges);
    body.appendChild(scoreLine);

    const trBox = document.createElement("div");
    trBox.innerHTML = `<div class="block-label" style="margin-bottom:6px">Transcript</div><p class="transcript-quote">${escapeHtml(s.transcript)}</p>`;
    body.appendChild(trBox);

    if (s.grammar) {
      const grBox = document.createElement("div");
      grBox.className = "grammar-block highlight-block";
      grBox.innerHTML = `
        <div class="block-head">
          <span class="block-label">Better &amp; More Natural</span>
          <button type="button" class="tts-btn tts-btn-primary">Play Better Sentence</button>
        </div>
        <p class="sentence-text">${escapeHtml(s.grammar.more_natural)}</p>
        <p class="block-text muted" style="margin-top:8px"><strong>Corrected:</strong> ${escapeHtml(s.grammar.corrected)}</p>
        <p class="block-text muted"><strong>Tip:</strong> ${escapeHtml(s.grammar.reason)}</p>
      `;
      const btn = grBox.querySelector("button");
      btn.addEventListener("click", () => playTTS(s.grammar.more_natural, btn));
      body.appendChild(grBox);
    }

    if (s.read_aloud_diff?.aligned_tokens) {
      const diffWrap = document.createElement("div");
      diffWrap.innerHTML = `<div class="block-label" style="margin-bottom:8px">Read Aloud Alignment</div><div class="aligned-passage"></div>`;
      renderAlignedPassage(diffWrap.querySelector(".aligned-passage"), s.read_aloud_diff.aligned_tokens);
      body.appendChild(diffWrap);
    }

    if (s.words?.length) {
      const wWrap = document.createElement("div");
      wWrap.innerHTML = `<div class="block-label" style="margin-bottom:8px">Word Clarity</div><div class="word-chips"></div>`;
      renderWordChips(wWrap.querySelector(".word-chips"), s.words);
      body.appendChild(wWrap);
    }

    $("sessionModal").classList.remove("hidden");
  }

  function closeModal() {
    $("sessionModal").classList.add("hidden");
  }

  // ======================== Boot ========================
  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initTabs();
    initMicSelector();
    initFreeSpeaking();
    initReadAloud();
    initHistory();
    loadHealthAndTopStreak();
  });
})();
