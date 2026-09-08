(() => {
  "use strict";

  const form = document.querySelector("#chat-form");
  const questionInput = document.querySelector("#question");
  const sendButton = document.querySelector("#send-button");
  const chatHistory = document.querySelector("#chat-history");
  const emptyState = document.querySelector("#empty-state");
  const clearButton = document.querySelector("#clear-chat");
  const indicator = document.querySelector("#answering-indicator");
  const statusPill = document.querySelector("#archive-status");
  const statusText = document.querySelector("#archive-status-text");
  const template = document.querySelector("#message-template");
  const suggestions = document.querySelectorAll(".suggestion-chip");

  let pending = false;
  let retryQuestion = "";
  let readinessTimer = null;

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
    const message = template.content.firstElementChild.cloneNode(true);
    message.dataset.role = role;
    message.querySelector(".message-meta").textContent = role === "user" ? "You" : "Lore archive";
    message.querySelector(".message-body").textContent = text;

    const actions = message.querySelector(".message-actions");
    if (options.error) {
      message.classList.add("error-message");
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "retry-button";
      retry.textContent = "Try this question again";
      retry.addEventListener("click", () => submitQuestion(retryQuestion));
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

    chatHistory.append(message);
    scrollToLatest();
  };

  const errorCopy = (status) => {
    if (status === 429) return "The archive is receiving too many questions. Wait a moment, then try again.";
    if (status === 503) return "The lore index is still waking or could not be prepared. Please try again shortly.";
    if (status === 504) return "The answer took too long to arrive. Please try again.";
    if (status === 422) return "That question could not be sent. Keep it under 2,000 characters and include some text.";
    return "The archive could not answer just now. Please try again.";
  };

  const setPending = (value) => {
    pending = value;
    indicator.hidden = !value;
    sendButton.disabled = value;
    questionInput.disabled = value;
  };

  const submitQuestion = async (rawQuestion) => {
    const question = rawQuestion.trim();
    if (!question) return { status: "invalid", detail: "Question must contain text." };
    if (pending) return { status: "busy", detail: "Another question is already pending." };

    retryQuestion = question;
    addMessage("user", question);
    questionInput.value = "";
    questionInput.style.height = "auto";
    setPending(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ question }),
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw Object.assign(new Error(payload.detail || "Request failed"), { status: response.status });
      addMessage("assistant", payload.answer, { sources: payload.sources });
      setArchiveStatus("ready", "Archive ready");
      return { status: "answered", answer: payload.answer, sources: payload.sources };
    } catch (error) {
      addMessage("assistant", errorCopy(error.status), { error: true });
      if (error.status === 503) checkReadiness();
      return { status: "error", detail: errorCopy(error.status) };
    } finally {
      setPending(false);
      questionInput.focus();
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    submitQuestion(questionInput.value);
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
    chip.addEventListener("click", () => submitQuestion(chip.textContent));
  });

  clearButton.addEventListener("click", () => {
    chatHistory.querySelectorAll(".message").forEach((message) => message.remove());
    emptyState.hidden = false;
    retryQuestion = "";
    questionInput.focus();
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

  checkReadiness();
  registerWebMcpTool();
})();
