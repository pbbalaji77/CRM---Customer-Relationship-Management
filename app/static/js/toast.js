/**
 * Toast notification helper (accessible ARIA live region).
 */
export function showToast(message, type = "info", title = "") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    container.setAttribute("aria-live", "polite");
    document.body.appendChild(container);
  }

  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.setAttribute("role", "status");

  const body = document.createElement("div");
  if (title) {
    const strong = document.createElement("strong");
    strong.textContent = title;
    strong.style.display = "block";
    body.appendChild(strong);
  }
  const text = document.createElement("span");
  text.textContent = message;
  body.appendChild(text);

  const closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.textContent = "×";
  closeBtn.setAttribute("aria-label", "Close notification");
  closeBtn.style.cssText =
    "background:none;border:none;color:#fff;font-size:1.1rem;cursor:pointer;padding:0;";
  closeBtn.addEventListener("click", () => toast.remove());

  toast.appendChild(body);
  toast.appendChild(closeBtn);
  container.appendChild(toast);

  setTimeout(() => {
    if (toast.parentNode) toast.remove();
  }, 5000);
}
