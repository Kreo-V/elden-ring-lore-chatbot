import test from "node:test";
import assert from "node:assert/strict";
import { chatErrorCopy } from "../frontend/chat-errors.mjs";

test("old server rejecting history asks for restart instead of blaming question length", () => {
  const copy = chatErrorCopy(422, [{ type: "extra_forbidden", loc: ["body", "chat_history"] }]);
  assert.match(copy, /older version/);
  assert.match(copy, /start_local.bat/);
  assert.doesNotMatch(copy, /2,000/);
});

test("question validation is distinguished from invalid history", () => {
  assert.match(chatErrorCopy(422, [{ loc: ["body", "question"] }]), /2,000/);
  assert.doesNotMatch(chatErrorCopy(422, [{ loc: ["body", "chat_history", 0, "content"] }]), /2,000/);
  assert.doesNotMatch(chatErrorCopy(422, null), /2,000/);
});
