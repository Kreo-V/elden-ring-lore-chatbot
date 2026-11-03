import test from "node:test";
import assert from "node:assert/strict";
import { BackgroundMusic } from "../frontend/background-music.mjs";

const storage = (initial = null) => ({ value: initial, getItem() { return this.value; }, setItem(_, value) { this.value = value; } });
const audio = () => ({ volume: 1, muted: false, played: 0, paused: 0, async play() { this.played++; }, pause() { this.paused++; } });

test("music starts softly and loops by default", async () => {
  const output = audio();
  const music = new BackgroundMusic(output, storage());
  await music.start();
  assert.equal(output.volume, .22);
  assert.equal(output.loop, true);
  assert.equal(output.played, 1);
});
test("saved mute prevents autoplay and unmuting resumes", async () => {
  const output = audio();
  const preference = storage("true");
  const music = new BackgroundMusic(output, preference);
  await music.start();
  assert.equal(output.played, 0);
  music.setMuted(false);
  assert.equal(output.played, 1);
  assert.equal(preference.value, "false");
  music.setMuted(true);
  assert.equal(output.muted, true);
  assert.equal(preference.value, "true");
});
test("blocked autoplay can be retried after interaction without losing preference", async () => {
  const output = audio();
  output.play = async () => { throw new Error("NotAllowedError"); };
  const music = new BackgroundMusic(output, storage());
  await music.start();
  assert.equal(music.blocked, true);
  output.play = async () => {};
  await music.start();
  assert.equal(music.blocked, false);
  assert.equal(music.muted, false);
});
test("muting during a pending play request remains muted", async () => {
  let resolve;
  const output = audio();
  output.play = () => new Promise((done) => { resolve = done; });
  const music = new BackgroundMusic(output, storage());
  const pending = music.start();
  music.setMuted(true);
  resolve();
  await pending;
  assert.equal(output.muted, true);
  assert.ok(output.paused >= 1);
});
test("character narration lowers the music and restores it afterward", () => {
  const output = audio();
  const music = new BackgroundMusic(output, storage());
  music.setDucked(true);
  assert.equal(output.volume, .045);
  music.setDucked(false);
  assert.equal(output.volume, .22);
});
