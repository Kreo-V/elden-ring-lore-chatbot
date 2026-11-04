export function voicePreview(text, limit = 160) {
  const clean = text.replace(/\s+/g, " ").trim();
  if (Array.from(clean).length <= limit) return { text: clean, preview: false };
  const first = typeof Intl.Segmenter === "function"
    ? [...new Intl.Segmenter("en", { granularity: "sentence" }).segment(clean)][0].segment.trim()
    : clean.split(/(?<=[.!?])\s+/, 1)[0];
  if (Array.from(first).length <= limit) return { text: first, preview: true };
  let cut = Array.from(first).slice(0, limit - 1).join("");
  if (cut.includes(" ")) cut = cut.slice(0, cut.lastIndexOf(" "));
  return { text: cut.replace(/[ ,;:–—-]+$/, "") + "…", preview: true };
}

export class CharacterAudio {
  constructor(request = (...args) => fetch(...args), urls = URL) {
    this.request = request;
    this.urls = urls;
    this.current = null;
    this.maxCharacters = 160;
    this.maxSeconds = 4;
  }

  configure(info) {
    if (Number.isInteger(info.max_text_characters) && info.max_text_characters > 0) this.maxCharacters = info.max_text_characters;
    if (Number.isFinite(info.max_audio_seconds)) this.maxSeconds = info.max_audio_seconds;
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
    const spoken = voicePreview(text, this.maxCharacters);
    const note = [spoken.preview ? "Reading a first-sentence preview." : "", this.maxSeconds > 0 ? `Audio gently fades after ${this.maxSeconds} seconds at most.` : ""].filter(Boolean).join(" ");
    status("loading", note || undefined);
    try {
      const response = await this.request("/api/voice", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: spoken.text, persona }), signal: current.abort.signal,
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
      audio.onended = () => { if (this.current === current) status("ready", note); };
      audio.onerror = () => { if (this.current === current) status("error", "This browser could not play the voice clip."); };
      try { await audio.play(); status("playing", note || undefined); }
      catch { status("ready", "Press play on the audio player to listen."); }
    } catch (error) {
      if (this.current === current && error.name !== "AbortError") status("error", error.message);
    }
  }
}
