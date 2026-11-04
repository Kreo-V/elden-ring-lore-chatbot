import assert from "node:assert/strict";
import test from "node:test";
import { ConversationHistory, createConversationId, getRequestHistory, STORAGE_KEY } from "../frontend/conversation-history.mjs";

test("conversation IDs work on HTTP where randomUUID is unavailable", () => {
  const httpCrypto = { getRandomValues: (bytes) => crypto.getRandomValues(bytes) };
  const ids = Array.from({ length: 100 }, () => createConversationId(httpCrypto));
  assert.equal(new Set(ids).size, ids.length);
  assert.ok(ids.every((id) => /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(id)));
});

const memoryStorage = () => {
  const items = new Map();
  return { getItem: (key) => items.get(key) ?? null, setItem: (key, value) => items.set(key, value) };
};
const turn = (subject) => [
  { role: "user", content: `Who is ${subject}?` },
  { role: "assistant", content: `${subject} is in the archive.`, sources: [{ document: "lore.pdf", page: 4 }] },
];

test("custom names survive new messages and reload without changing the active conversation", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  turn("Ranni").forEach((message) => history.append(message));
  const firstId = history.activeId;
  history.create();
  const activeId = history.activeId;
  assert.equal(history.rename(firstId, "  Ranni's quest  "), true);
  assert.equal(history.activeId, activeId);
  history.select(firstId);
  turn("Marika").forEach((message) => history.append(message));
  const restored = new ConversationHistory(storage);
  assert.equal(restored.active.title, "Ranni's quest");
  assert.equal(restored.active.messages.length, 4);
  assert.equal(restored.rename(firstId, "  "), false);
  assert.equal(restored.rename(firstId, "x".repeat(71)), false);
  assert.equal(restored.rename("missing", "Name"), false);
  assert.equal(restored.active.title, "Ranni's quest");
});

test("new chat preserves a named empty conversation", () => {
  const history = new ConversationHistory(memoryStorage());
  const namedId = history.activeId;
  history.rename(namedId, "My lore notes");
  history.create();
  assert.notEqual(history.activeId, namedId);
  assert.equal(history.conversations.find(({ id }) => id === namedId).title, "My lore notes");
});

test("character behavior persists per chat and preserves the author of older replies", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  history.setPersona("ranni");
  history.append({ ...turn("Marika")[0], persona: "ranni" });
  history.append({ ...turn("Marika")[1], persona: "ranni" });
  const ranniId = history.activeId;
  history.setPersona("melina");
  const restored = new ConversationHistory(storage);
  assert.equal(restored.active.persona, "melina");
  assert.equal(restored.active.messages[1].persona, "ranni");
  restored.create();
  assert.equal(restored.active.persona, "archive");
  restored.select(ranniId);
  assert.equal(restored.active.persona, "melina");
  assert.equal(restored.setPersona("unknown"), false);
});

test("deleting an inactive conversation preserves the active chat and persists the removal", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  turn("Ranni").forEach((message) => history.append(message));
  const oldId = history.activeId;
  history.create();
  turn("Marika").forEach((message) => history.append(message));
  const activeId = history.activeId;
  assert.equal(history.deleteConversation(oldId), true);
  const restored = new ConversationHistory(storage);
  assert.equal(restored.activeId, activeId);
  assert.equal(restored.active.title, "Who is Marika?");
  assert.equal(restored.conversations.length, 1);
  assert.equal(restored.deleteConversation("missing"), false);
});

test("conversations, sources and active selection survive a fresh page instance", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  const firstId = history.activeId;
  turn("Ranni").forEach((message) => history.append(message));
  history.create();
  const secondId = history.activeId;
  turn("Marika").forEach((message) => history.append(message));
  history.select(firstId);

  const restored = new ConversationHistory(storage);
  assert.equal(restored.activeId, firstId);
  assert.equal(restored.conversations.length, 2);
  assert.equal(restored.active.title, "Who is Ranni?");
  assert.deepEqual(restored.active.messages[1].sources, [{ document: "lore.pdf", page: 4 }]);
  assert.deepEqual(getRequestHistory(restored.active.messages, "Who is her mother?"),
    turn("Ranni").map(({ role, content }) => ({ role, content })));
  restored.select(secondId);
  assert.equal(restored.active.title, "Who is Marika?");
});

test("new chat has no context and deletion persists without removing other conversations", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  turn("Ranni").forEach((message) => history.append(message));
  const firstId = history.activeId;
  history.create();
  assert.deepEqual(getRequestHistory(history.active.messages, "Who is Marika?"), []);
  history.create();
  assert.equal(history.conversations.length, 2);
  turn("Marika").forEach((message) => history.append(message));
  history.deleteActive();
  const restored = new ConversationHistory(storage);
  assert.equal(restored.activeId, firstId);
  assert.equal(restored.conversations.length, 1);
  restored.deleteActive();
  assert.deepEqual(new ConversationHistory(storage).active.messages, []);
});

test("failed and interrupted turns are displayed but excluded from model context", () => {
  const storage = memoryStorage();
  const history = new ConversationHistory(storage);
  const messages = [
    ...turn("Ranni"),
    { role: "user", content: "Failed question" },
    { role: "assistant", content: "Try again", error: true, retryQuestion: "Failed question" },
    { role: "user", content: "Interrupted question" },
  ];
  messages.forEach((message) => history.append(message));
  const restored = new ConversationHistory(storage);
  assert.equal(restored.active.messages[3].retryQuestion, "Failed question");
  assert.deepEqual(getRequestHistory(restored.active.messages, "Who is her mother?"),
    turn("Ranni").map(({ role, content }) => ({ role, content })));
});

test("context stays within six messages and the request byte limit with Unicode", () => {
  const messages = ["Ranni", "Marika", "Radagon", "Rennala"].flatMap(turn);
  const history = getRequestHistory(messages, "Who is she?");
  assert.equal(history.length, 6);
  assert.equal(history[0].content, "Who is Marika?");
  const question = "界".repeat(2000);
  const largeMessages = messages.map((message) => ({ ...message, content: "界".repeat(4000) }));
  const bounded = getRequestHistory(largeMessages, question);
  assert.ok(new TextEncoder().encode(JSON.stringify({ question, chat_history: bounded })).length <= 8000);
  assert.equal(bounded.length % 2, 0);
  const truncated = getRequestHistory([{ role: "user", content: "x".repeat(3000) }, turn("Ranni")[1]], "More?");
  assert.equal(truncated[0].content.length, 2000);
});

test("corrupt or blocked browser storage does not prevent chatting", () => {
  const corrupt = memoryStorage();
  corrupt.setItem(STORAGE_KEY, "{invalid json");
  const notices = [];
  const history = new ConversationHistory(corrupt, (notice) => notices.push(notice));
  assert.deepEqual(history.active.messages, []);
  assert.match(notices[0], /could not be loaded/);

  const blocked = new ConversationHistory({
    getItem() { throw new Error("Storage blocked"); },
    setItem() { throw new Error("Storage full"); },
  }, (notice) => notices.push(notice));
  blocked.append(turn("Ranni")[0]);
  assert.equal(blocked.active.messages.length, 1);
  assert.match(notices.at(-1), /could not be saved/);
});
