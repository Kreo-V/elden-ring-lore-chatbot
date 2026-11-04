import test from "node:test";
import assert from "node:assert/strict";
import { CharacterAudio, voicePreview } from "../frontend/character-audio.mjs";

test("previews speak at most two sentences and preserve shorter replies", () => {
  assert.deepEqual(voicePreview("Welcome, Tarnished."), { text: "Welcome, Tarnished.", preview: false });
  assert.deepEqual(voicePreview("Welcome, Tarnished. " + "More lore follows. ".repeat(20)), { text: "Welcome, Tarnished. More lore follows.", preview: true });
  assert.deepEqual(voicePreview("One. Two. Three."), { text: "One. Two.", preview: true });
  const longSentence = voicePreview("The archives contain many forgotten stories ".repeat(10));
  assert.ok(longSentence.text.length <= 160);
  assert.ok(longSentence.text.endsWith("…"));
  assert.ok(!longSentence.text.includes("stor…"));
});

test("playback sends the preview to save conversion work", async () => {
  let body;
  const player = new CharacterAudio(async (_, options) => {
    body = JSON.parse(options.body);
    return { ok: true, blob: async () => new Blob(["wave"]) };
  }, { createObjectURL: () => "blob:preview", revokeObjectURL() {} });
  await player.play("Welcome, Tarnished. " + "More lore follows. ".repeat(20), "ranni", audio(), () => {});
  assert.equal(body.text, "Welcome, Tarnished. More lore follows.");
});

const audio = () => ({ hidden: true, src: "", play: async () => {}, pause() {}, removeAttribute() {}, load() {} });
test("playback uses the message's character model and releases audio on stop", async () => {
  let body, revoked;
  const player = new CharacterAudio(async (_, options) => {
    body = JSON.parse(options.body);
    return { ok: true, blob: async () => new Blob(["wave"]) };
  }, { createObjectURL: () => "blob:clip", revokeObjectURL: (url) => { revoked = url; } });
  const states = [];
  const output = audio();
  await player.play("Tarnished.", "melina", output, (state) => states.push(state));
  assert.deepEqual(body, { text: "Tarnished.", persona: "melina" });
  assert.equal(output.src, "blob:clip");
  assert.equal(output.hidden, false);
  player.stop();
  assert.equal(revoked, "blob:clip");
  assert.equal(output.hidden, true);
  assert.deepEqual(states, ["loading", "playing", "idle"]);
});
test("conversion errors are visible and never fall back to a generic voice", async () => {
  const states = [];
  const player = new CharacterAudio(async () => ({ ok: false, json: async () => ({ detail: "Voice engine offline" }) }));
  await player.play("Hello", "ranni", audio(), (...state) => states.push(state));
  assert.deepEqual(states.at(-1), ["error", "Voice engine offline"]);
});
test("canceling a pending conversion prevents late audio playback", async () => {
  let resolve;
  const pending = new Promise((done) => { resolve = done; });
  const player = new CharacterAudio(() => pending);
  let played = false;
  const output = { ...audio(), play: async () => { played = true; } };
  const request = player.play("Hello", "ranni", output, () => {});
  player.stop();
  resolve({ ok: true, blob: async () => new Blob(["wave"]) });
  await request;
  assert.equal(played, false);
});
