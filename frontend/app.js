import { ConversationHistory, getRequestHistory } from "./conversation-history.mjs?v=20261104-14";
import { chatErrorCopy } from "./chat-errors.mjs?v=20261104-1";
import { CharacterAudio, voicePreview } from "./character-audio.mjs?v=20261104-17";
import { setupBackgroundMusic } from "./background-music.mjs?v=20261104-11";
import { setupAbout } from "./about.mjs?v=20261104-12";

(() => {
  "use strict";
  setupBackgroundMusic(document, window);

  const form = document.querySelector("#chat-form");
  const questionInput = document.querySelector("#question");
  const sendButton = document.querySelector("#send-button");
  const chatHistory = document.querySelector("#chat-history");
  const emptyState = document.querySelector("#empty-state");
  const deleteDialog = document.querySelector("#delete-dialog");
  const renameDialog = document.querySelector("#rename-dialog");
  const renameInput = document.querySelector("#conversation-name-input");
  let renameTarget = null;
  const deleteConversationName = document.querySelector("#delete-conversation-name");
  let deletionTarget = null;
  const newChatButton = document.querySelector("#new-chat");
  const conversationList = document.querySelector("#conversation-list");
  const conversationTitle = document.querySelector("#conversation-title");
  const conversationCount = document.querySelector("#conversation-count");
  const characterSelect = document.querySelector("#character-select");
  const characterAvatar = document.querySelector("#character-avatar");
  const avatars = { ranni: "/assets/avatars/ranni.png", melina: "/assets/avatars/melina.png", tarnished: "/assets/avatars/tarnished.png" };
  const characterDescription = document.querySelector("#character-description");
  const characters = {
    archive: { name: "Lore archive", description: "Neutral, clear explanations from the lore archives." },
    ranni: { name: "Ranni", description: "Reserved, wry, and gently archaic. Character roleplay; answers still use the lore archives." },
    melina: { name: "Melina", description: "Gentle, reflective, and quietly resolute. Character roleplay; answers still use the lore archives." },
  };
  const sidebar = document.querySelector("#history-sidebar");
  const sidebarToggle = document.querySelector("#sidebar-toggle");
  const sidebarClose = document.querySelector("#sidebar-close");
  const sidebarBackdrop = document.querySelector("#sidebar-backdrop");
  const workspace = document.querySelector(".workspace");
  const appShell = document.querySelector(".app-shell");
  let desktopSidebarOpen = true;
  try { desktopSidebarOpen = window.localStorage.getItem("elden-ring-sidebar-open") !== "false"; } catch {}
  const mobileLayout = window.matchMedia("(max-width: 760px)");
  const ambientBackground = document.querySelector("#ambient-background");
  const motionButton = document.querySelector("#background-motion");
  const motionLabel = document.querySelector("#background-motion-label");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const historyNotice = document.querySelector("#history-notice");
  const indicator = document.querySelector("#answering-indicator");
  const statusPill = document.querySelector("#archive-status");
  const statusText = document.querySelector("#archive-status-text");
  const template = document.querySelector("#message-template");
  const suggestions = document.querySelectorAll(".suggestion-chip");
  const characterAudio = new CharacterAudio();
  fetch("/api/voices").then((response) => response.json()).then((info) => characterAudio.configure(info)).catch(() => {});
  const autoVoice = document.querySelector("#auto-voice");
  try { autoVoice.checked = window.localStorage.getItem("character-auto-voice") === "true"; } catch {}
  autoVoice.addEventListener("change", () => {
    if (!autoVoice.checked) characterAudio.stop();
    try { window.localStorage.setItem("character-auto-voice", String(autoVoice.checked)); } catch {}
  });
  window.addEventListener("pagehide", () => characterAudio.stop());

  let pending = false;
  let readinessTimer = null;
  const setBackgroundPaused = (paused) => {
    ambientBackground.dataset.paused = String(paused);
    motionButton.setAttribute("aria-pressed", String(paused));
    motionLabel.textContent = paused ? "Resume background" : "Pause background";
    motionButton.querySelector(".motion-icon").textContent = paused ? "▷" : "Ⅱ";
  };
  try {
    const saved = window.localStorage.getItem("elden-ring-background-paused");
    setBackgroundPaused(saved === null ? reducedMotion.matches : saved === "true");
  } catch { setBackgroundPaused(reducedMotion.matches); }
  reducedMotion.addEventListener("change", () => setBackgroundPaused(reducedMotion.matches));
  motionButton.addEventListener("click", () => {
    const paused = ambientBackground.dataset.paused !== "true";
    setBackgroundPaused(paused);
    try { window.localStorage.setItem("elden-ring-background-paused", String(paused)); }
    catch { /* Background controls also work when browser storage is unavailable. */ }
  });
  const history = new ConversationHistory({
    getItem: (key) => window.localStorage.getItem(key),
    setItem: (key, value) => window.localStorage.setItem(key, value),
  }, (notice) => {
    historyNotice.textContent = notice || "Saved in this browser. Pick up where you left off.";
    historyNotice.dataset.warning = notice ? "true" : "false";
  });

  const setSidebarOpen = (open, restoreFocus = false, remember = true) => {
    sidebar.dataset.open = String(open);
    appShell.dataset.sidebarOpen = String(open);
    sidebar.inert = !open;
    workspace.inert = open;
    sidebarBackdrop.dataset.open = String(open);
    sidebarBackdrop.inert = !open;
    sidebarBackdrop.setAttribute("aria-hidden", String(!open));
    sidebarToggle.setAttribute("aria-expanded", String(open));
    sidebarToggle.setAttribute("aria-label", open ? "Hide sidebar" : "Show sidebar");
    if (!mobileLayout.matches && remember) {
      desktopSidebarOpen = open;
      try { window.localStorage.setItem("elden-ring-sidebar-open", String(open)); } catch {}
    }
    if (open) sidebarClose.focus();
    else if (!open && (restoreFocus || sidebar.contains(document.activeElement))) sidebarToggle.focus();
  };
  const closeSidebar = () => setSidebarOpen(false);

  sidebarToggle.addEventListener("click", () => setSidebarOpen(sidebar.dataset.open !== "true"));
  sidebarClose.addEventListener("click", () => setSidebarOpen(false, true));
  sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false, true));
  mobileLayout.addEventListener("change", () => setSidebarOpen(mobileLayout.matches ? false : desktopSidebarOpen, false, false));
  document.addEventListener("keydown", (event) => {
    if (deleteDialog.open || renameDialog.open || sidebar.dataset.open !== "true") return;
    if (event.key === "Escape") setSidebarOpen(false, true);
    if (event.key === "Tab") {
      const buttons = [...sidebar.querySelectorAll("button:not(:disabled), input:not(:disabled), select:not(:disabled)")];
      const first = buttons[0];
      const last = buttons[buttons.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });
  setSidebarOpen(mobileLayout.matches ? false : desktopSidebarOpen, false, false);

  const setArchiveStatus = (status, label) => {
    statusPill.dataset.status = status;
    statusText.textContent = label;
  };

  const checkReadiness = async () => {
    setArchiveStatus("checking", "Waking the archive");
    try {
      const response = await fetch("/ready", { headers: { Accept: "application/json" } });
      if (response.ok) {
        setArchiveStatus("ready", "Archive ready");
        if (readinessTimer) window.clearTimeout(readinessTimer);
        return;
      }
      const payload = await response.json().catch(() => ({}));
      if (payload.status === "failed") {
        setArchiveStatus("error", "Archive unavailable");
        return;
      }
      readinessTimer = window.setTimeout(checkReadiness, 2500);
    } catch {
      setArchiveStatus("error", "Archive unavailable");
      readinessTimer = window.setTimeout(checkReadiness, 5000);
    }
  };

  const scrollToLatest = () => {
    chatHistory.scrollTo({ top: chatHistory.scrollHeight, behavior: "smooth" });
  };

  const addMessage = (role, text, options = {}) => {
    emptyState.hidden = true;
    workspace.dataset.chatActive = "true";
    const message = template.content.firstElementChild.cloneNode(true);
    message.dataset.role = role;
    const meta = message.querySelector(".message-meta");
    const identity = role === "user" ? "tarnished" : options.persona;
    const avatar = document.createElement(avatars[identity] ? "img" : "span");
    avatar.className = "message-avatar";
    if (avatars[identity]) {
      avatar.src = avatars[identity];
      avatar.alt = "";
      avatar.width = 36;
      avatar.height = 36;
      avatar.decoding = "async";
    } else {
      avatar.textContent = "✧";
      avatar.setAttribute("aria-hidden", "true");
    }
    const name = document.createElement("span");
    name.textContent = role === "user" ? "Tarnished · You" : (characters[options.persona] || characters.archive).name;
    meta.append(avatar, name);
    message.querySelector(".message-body").textContent = text;

    const actions = message.querySelector(".message-actions");
    if (options.error) {
      message.classList.add("error-message");
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "retry-button";
      retry.textContent = "Try this question again";
      retry.addEventListener("click", () => submitQuestion(options.retryQuestion));
      actions.append(retry);
    } else if (Array.isArray(options.sources) && options.sources.length > 0) {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = `Retrieved sources (${options.sources.length})`;
      const list = document.createElement("ul");
      list.className = "source-list";
      options.sources.forEach((source) => {
        const item = document.createElement("li");
        const page = Number.isInteger(source.page) ? ` · PDF page ${source.page}` : " · page unavailable";
        item.textContent = `${source.document}${page}`;
        list.append(item);
      });
      details.append(summary, list);
      actions.append(details);
    }

    if (role === "assistant" && !options.error && ["ranni", "melina"].includes(options.persona)) {
      const voice = document.createElement("div");
      voice.className = "character-audio";
      const listen = document.createElement("button");
      listen.type = "button";
      listen.className = "voice-listen";
      const label = voicePreview(text, characterAudio.maxCharacters).preview
        ? `Listen to preview as ${characters[options.persona].name}` : `Listen as ${characters[options.persona].name}`;
      listen.textContent = label;
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.hidden = true;
      audio.preload = "none";
      audio.setAttribute("aria-label", `${characters[options.persona].name} character voice`);
      const notice = document.createElement("span");
      notice.className = "voice-notice";
      notice.setAttribute("role", "status");
      let state = "idle";
      listen.addEventListener("click", () => {
        if (["loading", "playing"].includes(state)) { characterAudio.stop(); return; }
        void characterAudio.play(text, options.persona, audio, (next, detail = "") => {
          state = next;
          listen.textContent = next === "loading" ? "Cancel voice generation" : next === "playing" ? "Stop voice" : label;
          notice.textContent = detail || (next === "loading" ? "Generating character audio locally. The first clip can take longer…" : "");
        });
      });
      voice.append(listen, audio, notice);
      actions.append(voice);
    }
    chatHistory.append(message);
    scrollToLatest();
    return message;
  };

  const renderConversationChoices = () => {
    conversationList.replaceChildren();
    conversationTitle.textContent = history.active.title;
    characterSelect.value = history.active.persona;
    characterAvatar.hidden = !avatars[history.active.persona];
    if (avatars[history.active.persona]) characterAvatar.src = avatars[history.active.persona];
    else characterAvatar.removeAttribute("src");
    characterDescription.textContent = characters[history.active.persona].description;
    conversationCount.textContent = String(history.conversations.length);
    [...history.conversations].sort((a, b) => b.updatedAt - a.updatedAt).forEach((conversation) => {
      const row = document.createElement("div");
      row.className = "conversation-row";
      row.dataset.active = String(conversation.id === history.activeId);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "conversation-item";
      button.disabled = pending;
      button.title = conversation.title;
      if (conversation.id === history.activeId) button.setAttribute("aria-current", "page");
      const icon = document.createElement("span");
      icon.className = "conversation-icon";
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = "◷";
      const info = document.createElement("span");
      info.className = "conversation-info";
      const title = document.createElement("span");
      title.className = "conversation-name";
      title.textContent = conversation.title;
      const date = document.createElement("span");
      date.className = "conversation-date";
      const updated = new Date(conversation.updatedAt);
      const day = updated.toDateString() === new Date().toDateString() ? "Today"
        : updated.toLocaleDateString(undefined, { month: "short", day: "numeric" });
      date.textContent = conversation.messages.length ? `${day} · ${conversation.messages.length} messages` : "A new story awaits";
      info.append(title, date);
      button.append(icon, info);
      button.addEventListener("click", () => {
        if (pending || !history.select(conversation.id)) return;
        renderConversation();
        closeSidebar();
        questionInput.value = "";
        questionInput.style.height = "auto";
        questionInput.focus({ preventScroll: true });
      });
      const rename = document.createElement("button");
      rename.type = "button";
      rename.className = "conversation-rename";
      rename.dataset.conversationId = conversation.id;
      rename.disabled = pending;
      rename.setAttribute("aria-label", `Rename conversation: ${conversation.title}`);
      rename.title = "Rename conversation";
      const pencil = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      pencil.setAttribute("viewBox", "0 0 24 24");
      pencil.setAttribute("aria-hidden", "true");
      const pencilPath = document.createElementNS("http://www.w3.org/2000/svg", "path");
      pencilPath.setAttribute("d", "m16 3 5 5-12 12-6 1 1-6L16 3ZM13 6l5 5");
      pencil.append(pencilPath);
      rename.append(pencil);
      rename.addEventListener("click", () => {
        if (pending) return;
        renameTarget = conversation.id;
        renameInput.value = conversation.title;
        renameInput.setCustomValidity("");
        renameDialog.showModal();
        renameInput.select();
      });
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "conversation-delete";
      remove.disabled = pending;
      remove.setAttribute("aria-label", `Delete conversation: ${conversation.title}`);
      remove.title = "Delete conversation";
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7");
      svg.append(path);
      remove.append(svg);
      remove.addEventListener("click", () => {
        if (pending) return;
        deletionTarget = conversation.id;
        deleteConversationName.textContent = `“${conversation.title}”`;
        deleteDialog.returnValue = "cancel";
        deleteDialog.showModal();
      });
      row.append(button, rename, remove);
      conversationList.append(row);
    });
  };

  const renderConversation = () => {
    characterAudio.stop();
    chatHistory.querySelectorAll(".message").forEach((message) => message.remove());
    emptyState.hidden = history.active.messages.length > 0;
    workspace.dataset.chatActive = String(history.active.messages.length > 0);
    history.active.messages.forEach((message) => addMessage(message.role, message.content, message));
    renderConversationChoices();
  };

  const recordMessage = (role, content, options = {}) => {
    const presentation = { persona: history.active.persona, ...options };
    history.append({ role, content, ...presentation });
    const message = addMessage(role, content, presentation);
    renderConversationChoices();
    return message;
  };

  const setPending = (value) => {
    pending = value;
    indicator.hidden = !value;
    sendButton.disabled = value;
    questionInput.disabled = value;
    characterSelect.disabled = value;
    newChatButton.disabled = value;
    conversationList.querySelectorAll("button").forEach((button) => { button.disabled = value; });
  };

  const submitQuestion = async (rawQuestion) => {
    const question = rawQuestion.trim();
    if (!question) return { status: "invalid", detail: "Question must contain text." };
    if (pending) return { status: "busy", detail: "Another question is already pending." };
    characterAudio.stop();

    const chat_history = getRequestHistory(history.active.messages, question);
    recordMessage("user", question);
    questionInput.value = "";
    questionInput.style.height = "auto";
    setPending(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ question, chat_history, persona: history.active.persona }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw Object.assign(new Error("Request failed"), { status: response.status, detail: payload.detail });
      const reply = recordMessage("assistant", payload.answer, { sources: payload.sources });
      if (autoVoice.checked) reply.querySelector(".voice-listen")?.click();
      setArchiveStatus("ready", "Archive ready");
      return { status: "answered", answer: payload.answer, sources: payload.sources };
    } catch (error) {
      const message = chatErrorCopy(error.status, error.detail);
      recordMessage("assistant", message, { error: true, retryQuestion: question });
      if (error.status === 503) checkReadiness();
      return { status: "error", detail: message };
    } finally {
      setPending(false);
      questionInput.focus({ preventScroll: true });
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submitQuestion(questionInput.value);
  });

  characterSelect.addEventListener("change", () => {
    if (pending) return;
    characterAudio.stop();
    history.setPersona(characterSelect.value);
    renderConversationChoices();
  });

  questionInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  questionInput.addEventListener("input", () => {
    questionInput.style.height = "auto";
    questionInput.style.height = `${Math.min(questionInput.scrollHeight, 150)}px`;
  });

  suggestions.forEach((chip) => {
    chip.addEventListener("click", () => submitQuestion(chip.querySelector(".suggestion-question").textContent));
  });

  document.querySelector("#rename-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!renameInput.value.trim()) {
      renameInput.setCustomValidity("Enter a conversation name.");
      renameInput.reportValidity();
      return;
    }
    if (pending || !history.rename(renameTarget, renameInput.value)) return;
    renderConversationChoices();
    renameDialog.close();
  });
  renameInput.addEventListener("input", () => renameInput.setCustomValidity(""));
  document.querySelector("#rename-cancel").addEventListener("click", () => renameDialog.close());
  renameDialog.addEventListener("close", () => {
    const trigger = [...conversationList.querySelectorAll(".conversation-rename")].find((button) => button.dataset.conversationId === renameTarget);
    renameTarget = null;
    trigger?.focus({ preventScroll: true });
  });

  deleteDialog.addEventListener("close", () => {
    const target = deletionTarget;
    deletionTarget = null;
    if (deleteDialog.returnValue !== "delete" || pending || !target) return;
    const deletingActive = target === history.activeId;
    if (!history.deleteConversation(target)) return;
    if (deletingActive) {
      renderConversation();
      questionInput.value = "";
      questionInput.style.height = "auto";
    } else renderConversationChoices();
    newChatButton.focus({ preventScroll: true });
  });

  newChatButton.addEventListener("click", () => {
    if (pending) return;
    history.create();
    renderConversation();
    closeSidebar();
    questionInput.value = "";
    questionInput.style.height = "auto";
    questionInput.focus({ preventScroll: true });
  });

  const registerWebMcpTool = () => {
    const context = document.modelContext;
    if (!context?.registerTool) return;
    void Promise.resolve(context.registerTool({
      name: "ask_lore_archive",
      title: "Ask the lore archive",
      description: "Submit one Elden Ring lore question to the PDF-grounded archive and show the result in the visible chat.",
      inputSchema: {
        type: "object",
        properties: {
          question: { type: "string", minLength: 1, maxLength: 2000 },
        },
        required: ["question"],
        additionalProperties: false,
      },
      annotations: { readOnlyHint: false, untrustedContentHint: true },
      async execute(input) {
        if (!input || typeof input.question !== "string") {
          return { status: "invalid", detail: "A question string is required." };
        }
        return submitQuestion(input.question);
      },
    })).catch(() => {});
  };

  renderConversation();
  checkReadiness();
  registerWebMcpTool();
  setupAbout(document, {
    getItem: (key) => window.localStorage.getItem(key),
    setItem: (key, value) => window.localStorage.setItem(key, value),
  }, () => {
    characterAudio.stop();
    setSidebarOpen(false, false, false);
  });
})();
