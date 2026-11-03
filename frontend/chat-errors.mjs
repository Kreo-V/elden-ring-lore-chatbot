export const chatErrorCopy = (status, detail) => {
  if (status === 429) return "The archive is receiving too many questions. Wait a moment, then try again.";
  if (status === 503) return "The lore index is still waking or could not be prepared. Please try again shortly.";
  if (status === 504) return "The answer took too long to arrive. Please try again.";
  if (status === 422) {
    const issues = Array.isArray(detail) ? detail : [];
    if (issues.some((issue) => issue.type === "extra_forbidden" && issue.loc?.includes("persona"))) {
      return "The local server needs an update to support character chat. Stop it with Ctrl+C, run start_local.bat again, then refresh this page and retry.";
    }
    if (issues.some((issue) => issue.type === "extra_forbidden" && issue.loc?.includes("chat_history"))) {
      return "The local server is running an older version without conversation history. Stop it with Ctrl+C, run start_local.bat again, then refresh this page and retry.";
    }
    if (issues.length && issues.every((issue) => issue.loc?.[1] === "question")) {
      return "That question could not be sent. Keep it under 2,000 characters and include some text.";
    }
    return "The server could not accept the conversation. Restart the local chatbot, refresh this page, and try again.";
  }
  return "The archive could not answer just now. Please try again.";
};
