/**
 * Authenticated Socket.IO client for real-time notifications and bell badge updates.
 */
import { apiRequest } from "./api.js";
import { showToast } from "./toast.js";

function updateBellCount(count) {
  const badge = document.getElementById("notification-bell-count");
  if (!badge) return;
  if (count > 0) {
    badge.textContent = count > 99 ? "99+" : String(count);
    badge.hidden = false;
  } else {
    badge.textContent = "0";
    badge.hidden = true;
  }
}

document.addEventListener("DOMContentLoaded", async () => {
  const badge = document.getElementById("notification-bell-count");
  if (!badge) return;

  let currentUnread = 0;
  try {
    const res = await apiRequest("/api/v1/notifications?per_page=1", { silent: true });
    currentUnread = res?.meta?.unread_count || 0;
    updateBellCount(currentUnread);
  } catch (_err) {
    // Ignore if unauthenticated or offline
  }

  if (typeof window.io === "function") {
    const socket = window.io({ transports: ["websocket", "polling"] });
    socket.on("notification", (payload) => {
      currentUnread += 1;
      updateBellCount(currentUnread);
      showToast(payload.message || "New alert", "info", payload.title || "Notification");
    });
  }
});
