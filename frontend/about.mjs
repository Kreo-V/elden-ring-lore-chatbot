const SEEN_KEY = "elden-ring-about-seen-v1";

export function setupAbout(document, storage, beforeOpen = () => {}) {
  const dialog = document.querySelector("#about-dialog");
  const button = document.querySelector("#about-button");
  const open = () => {
    if (dialog.open) return;
    beforeOpen();
    dialog.showModal();
    dialog.scrollTop = 0;
  };
  button.addEventListener("click", open);
  dialog.addEventListener("close", () => {
    try { storage.setItem(SEEN_KEY, "true"); } catch {}
    button.focus({ preventScroll: true });
  });
  let seen = false;
  try { seen = storage.getItem(SEEN_KEY) === "true"; } catch {}
  if (!seen) open();
}
