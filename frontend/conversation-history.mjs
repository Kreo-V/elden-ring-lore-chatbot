export const STORAGE_KEY = "elden-ring-lore-conversations-v1";

export const createConversationId = (cryptoProvider = globalThis.crypto) => {
  if (typeof cryptoProvider.randomUUID === "function") return cryptoProvider.randomUUID();
  // getRandomValues also works on a public HTTP origin during initial deployment.
  const bytes = cryptoProvider.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
};

const normalizeMessage = (message) => {
  if (!message || !["user", "assistant"].includes(message.role) || typeof message.content !== "string") {
    throw new Error("Invalid saved message");
  }
  return {
    persona: ["ranni", "melina"].includes(message.persona) ? message.persona : "archive",
    role: message.role,
    content: message.content,
    error: message.error === true,
    retryQuestion: typeof message.retryQuestion === "string" ? message.retryQuestion : "",
    sources: Array.isArray(message.sources) ? message.sources.filter(
      (source) => source && typeof source.document === "string" &&
        (source.page == null || Number.isInteger(source.page)),
    ).map(({ document, page }) => ({ document, page: page ?? null })) : [],
  };
};

export class ConversationHistory {
  constructor(storage, onStatus = () => {}) {
    this.storage = storage;
    this.onStatus = onStatus;
    this.conversations = [];
    this.activeId = null;
    try {
      const raw = storage.getItem(STORAGE_KEY);
      if (raw) {
        const saved = JSON.parse(raw);
        if (saved.version !== 1 || !Array.isArray(saved.conversations)) throw new Error("Invalid saved history");
        this.conversations = saved.conversations.map((conversation) => {
          if (!conversation || typeof conversation.id !== "string" || typeof conversation.title !== "string" ||
              !Number.isFinite(conversation.updatedAt) || !Array.isArray(conversation.messages)) {
            throw new Error("Invalid saved conversation");
          }
          return { ...conversation, persona: ["ranni", "melina"].includes(conversation.persona) ? conversation.persona : "archive", messages: conversation.messages.map(normalizeMessage) };
        });
        if (new Set(this.conversations.map(({ id }) => id)).size !== this.conversations.length) {
          throw new Error("Duplicate saved conversation");
        }
        this.activeId = this.conversations.some(({ id }) => id === saved.activeId)
          ? saved.activeId : this.conversations[0]?.id ?? null;
      }
    } catch {
      this.conversations = [];
      this.activeId = null;
      onStatus("Saved history could not be loaded. This chat will stay in this tab until saving is available.");
    }
    if (!this.active) this.create(false);
  }

  get active() {
    return this.conversations.find(({ id }) => id === this.activeId);
  }

  save() {
    try {
      this.storage.setItem(STORAGE_KEY, JSON.stringify({
        version: 1, activeId: this.activeId, conversations: this.conversations,
      }));
      this.onStatus("");
      return true;
    } catch {
      this.onStatus("History could not be saved. Keep this tab open to retain these messages.");
      return false;
    }
  }

  create(persist = true) {
    // Reuse an empty chat instead of filling the selector with blank entries.
    let conversation = this.conversations.find(({ messages, customTitle }) => messages.length === 0 && !customTitle);
    if (!conversation) {
      conversation = { id: createConversationId(), title: "New conversation", persona: "archive", updatedAt: Date.now(), messages: [] };
      this.conversations.unshift(conversation);
    }
    this.activeId = conversation.id;
    if (persist) this.save();
    return conversation;
  }

  select(id) {
    if (!this.conversations.some((conversation) => conversation.id === id)) return false;
    this.activeId = id;
    this.save();
    return true;
  }

  append(message) {
    const conversation = this.active;
    conversation.messages.push(normalizeMessage(message));
    if (!conversation.customTitle) conversation.title = conversation.messages.find(({ role }) => role === "user")?.content.slice(0, 70) || "New conversation";
    conversation.updatedAt = Date.now();
    this.save();
  }

  rename(id, title) {
    const conversation = this.conversations.find((item) => item.id === id);
    if (!conversation || typeof title !== "string" || !title.trim() || title.trim().length > 70) return false;
    conversation.title = title.trim();
    conversation.customTitle = true;
    this.save();
    return true;
  }

  setPersona(persona) {
    if (!["archive", "ranni", "melina"].includes(persona)) return false;
    this.active.persona = persona;
    this.save();
    return true;
  }

  deleteActive() {
    return this.deleteConversation(this.activeId);
  }

  deleteConversation(id) {
    if (!this.conversations.some((conversation) => conversation.id === id)) return false;
    this.conversations = this.conversations.filter((conversation) => conversation.id !== id);
    if (this.activeId === id) this.activeId = this.conversations[0]?.id ?? null;
    if (!this.active) this.create(false);
    this.save();
    return true;
  }
}

export const getRequestHistory = (messages, question) => {
  const completed = [];
  let user = null;
  for (const message of messages) {
    if (message.role === "user") {
      user = message;
    } else {
      if (user && !message.error) {
        completed.push(user, message);
      }
      user = null;
    }
  }
  const history = completed.slice(-6).map(({ role, content }) => ({
    role, content: Array.from(content).slice(0, 2000).join(""),
  }));
  // Stay within the server's existing 8 KiB request limit, including Unicode.
  const encoder = new TextEncoder();
  while (history.length && encoder.encode(JSON.stringify({ question, chat_history: history })).length > 8000) {
    history.splice(0, 2);
  }
  return history;
};
