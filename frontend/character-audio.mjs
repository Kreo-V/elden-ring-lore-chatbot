export class CharacterAudio {
  constructor(request = (...args) => fetch(...args), urls = URL) {
    this.request = request;
    this.urls = urls;
    this.current = null;
  }

  stop() {
    const current = this.current;
    this.current = null;
    if (!current) return;
    current.abort.abort();
    current.audio.pause();
    current.audio.removeAttribute("src");
    current.audio.load();
    current.audio.hidden = true;
    if (current.url) this.urls.revokeObjectURL(current.url);
    current.status("idle");
  }

  async play(text, persona, audio, status) {
    this.stop();
    const current = { audio, status, abort: new AbortController(), url: null };
    this.current = current;
    status("loading");
    try {
      const response = await this.request("/api/voice", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, persona }), signal: current.abort.signal,
      });
      if (!response.ok) {
        const payload = await response.json().catch(() => ({}));
        throw new Error(typeof payload.detail === "string" ? payload.detail : "The character voice could not be generated.");
      }
      const blob = await response.blob();
      if (this.current !== current) return;
      current.url = this.urls.createObjectURL(blob);
      audio.src = current.url;
      audio.hidden = false;
      audio.onended = () => { if (this.current === current) status("ready"); };
      audio.onerror = () => { if (this.current === current) status("error", "This browser could not play the voice clip."); };
      try { await audio.play(); status("playing"); }
      catch { status("ready", "Press play on the audio player to listen."); }
    } catch (error) {
      if (this.current === current && error.name !== "AbortError") status("error", error.message);
    }
  }
}
