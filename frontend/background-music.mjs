export class BackgroundMusic {
  constructor(audio, storage, notify = () => {}) {
    this.audio = audio;
    this.storage = storage;
    this.notify = notify;
    this.muted = false;
    this.blocked = false;
    this.starting = false;
    this.ducked = false;
    try { this.muted = storage.getItem("elden-ring-music-muted") === "true"; } catch {}
    audio.loop = true;
    audio.volume = .22;
    audio.muted = this.muted;
    notify(this);
  }

  async start() {
    if (this.muted || this.starting) return;
    this.starting = true;
    try {
      await this.audio.play();
      if (this.muted) this.audio.pause();
      this.blocked = false;
    } catch {
      this.blocked = true;
    } finally {
      this.starting = false;
      this.notify(this);
    }
  }

  setMuted(value) {
    this.muted = value;
    this.audio.muted = value;
    try { this.storage.setItem("elden-ring-music-muted", String(value)); } catch {}
    if (value) this.audio.pause();
    else void this.start();
    this.notify(this);
  }

  setDucked(value) {
    this.ducked = value;
    this.audio.volume = value ? .045 : .22;
  }
}

export function setupBackgroundMusic(document, window) {
  const audio = document.querySelector("#background-music");
  const button = document.querySelector("#music-toggle");
  const label = document.querySelector("#music-label");
  const music = new BackgroundMusic(audio, {
    getItem: (key) => window.localStorage.getItem(key),
    setItem: (key, value) => window.localStorage.setItem(key, value),
  }, (state) => {
    label.textContent = state.muted ? "Unmute music" : state.blocked ? "Play music" : "Mute music";
    button.setAttribute("aria-pressed", String(state.muted));
    button.title = state.blocked && !state.muted ? "Click to start background music" : "Background music · soft volume";
    button.querySelector(".music-icon").dataset.muted = String(state.muted);
  });
  button.addEventListener("click", () => {
    if (music.blocked && !music.muted) void music.start();
    else music.setMuted(!music.muted);
  });
  const retry = (event) => {
    if (button.contains(event.target)) return;
    if (music.blocked && !music.muted) void music.start();
  };
  document.addEventListener("click", retry);
  document.addEventListener("keydown", retry);
  const duck = (event) => {
    if (event.target === audio) return;
    const speaking = [...document.querySelectorAll(".character-audio audio")].some((voice) => !voice.paused && !voice.ended);
    music.setDucked(speaking);
  };
  for (const event of ["play", "pause", "ended", "emptied", "error"]) document.addEventListener(event, duck, true);
  window.addEventListener("pagehide", () => audio.pause());
  window.addEventListener("pageshow", () => { if (!document.hidden) void music.start(); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) audio.pause();
    else void music.start();
  });
  void music.start();
  return music;
}
