/**
 * Customer name autocomplete widget backed by /api/customers/autocomplete.
 */
import { apiRequest } from "./api.js";

document.addEventListener("DOMContentLoaded", () => {
  const input = document.getElementById("customer-search-input");
  const list = document.getElementById("customer-autocomplete-list");
  if (!input || !list) return;

  let debounceTimer = null;

  const hideList = () => {
    list.hidden = true;
    list.innerHTML = "";
  };

  input.addEventListener("input", () => {
    const query = input.value.trim();
    clearTimeout(debounceTimer);
    if (query.length < 1) {
      hideList();
      return;
    }

    debounceTimer = setTimeout(async () => {
      try {
        const res = await apiRequest(
          `/api/customers/autocomplete?q=${encodeURIComponent(query)}`,
          { silent: true }
        );
        const suggestions = res?.data?.suggestions || [];
        list.innerHTML = "";
        if (!suggestions.length) {
          hideList();
          return;
        }
        suggestions.forEach((item) => {
          const li = document.createElement("li");
          li.className = "autocomplete-item";
          li.setAttribute("role", "option");
          li.textContent = item.company ? `${item.name} (${item.company})` : item.name;
          li.addEventListener("click", () => {
            input.value = item.name;
            hideList();
            input.form?.submit();
          });
          list.appendChild(li);
        });
        list.hidden = false;
      } catch (_err) {
        hideList();
      }
    }, 200);
  });

  document.addEventListener("click", (event) => {
    if (!input.contains(event.target) && !list.contains(event.target)) {
      hideList();
    }
  });
});
