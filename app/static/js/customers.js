/**
 * Customer list debounced search and undo trigger.
 */
import { apiRequest } from "./api.js";
import { showToast } from "./toast.js";

document.addEventListener("DOMContentLoaded", () => {
  const filterForm = document.getElementById("customer-filter-form");
  const searchInput = document.getElementById("customer-search-input");

  if (filterForm && searchInput) {
    let timer = null;
    searchInput.addEventListener("input", () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        filterForm.submit();
      }, 450);
    });
  }

  const undoBtn = document.getElementById("undo-action-btn");
  if (undoBtn) {
    undoBtn.addEventListener("click", async () => {
      try {
        const res = await apiRequest("/api/v1/undo", { method: "POST" });
        showToast(res.data?.message || "Last action undone.", "success", "Undo");
        window.location.reload();
      } catch (err) {
        // Error toast shown by apiRequest
      }
    });
  }
});
