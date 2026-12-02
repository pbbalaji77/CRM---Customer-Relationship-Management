/**
 * Theme manager supporting Default (OS preference), Light, and Dark modes.
 * Loaded in <head> as an external script (CSP-safe, prevents theme flash).
 */
(function () {
  var STORAGE_KEY = "crm_theme";
  var VALID_MODES = ["default", "light", "dark"];
  var mediaQuery =
    window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)");

  function getSavedMode() {
    try {
      var saved = window.localStorage.getItem(STORAGE_KEY);
      return VALID_MODES.indexOf(saved) !== -1 ? saved : "default";
    } catch (_err) {
      return "default";
    }
  }

  function resolveTheme(mode) {
    if (mode === "light" || mode === "dark") {
      return mode;
    }
    return mediaQuery && mediaQuery.matches ? "dark" : "light";
  }

  function applyTheme(mode, persist) {
    var safeMode = VALID_MODES.indexOf(mode) !== -1 ? mode : "default";
    var resolved = resolveTheme(safeMode);
    var root = document.documentElement;

    root.setAttribute("data-theme", safeMode);
    root.setAttribute("data-resolved-theme", resolved);

    if (persist) {
      try {
        window.localStorage.setItem(STORAGE_KEY, safeMode);
      } catch (_err) {
        // Ignore storage restrictions
      }
    }

    syncControls(safeMode);
    window.dispatchEvent(
      new CustomEvent("crm:themechange", {
        detail: { mode: safeMode, resolved: resolved },
      })
    );
  }

  function syncControls(mode) {
    var select = document.getElementById("theme-mode-select");
    if (select && select.value !== mode) {
      select.value = mode;
    }

    var buttons = document.querySelectorAll("[data-theme-choice]");
    buttons.forEach(function (btn) {
      var isActive = btn.getAttribute("data-theme-choice") === mode;
      btn.setAttribute("aria-pressed", String(isActive));
      btn.classList.toggle("active", isActive);
    });
  }

  // Apply immediately before first paint
  applyTheme(getSavedMode(), false);

  document.addEventListener("DOMContentLoaded", function () {
    var current = getSavedMode();
    syncControls(current);

    var select = document.getElementById("theme-mode-select");
    if (select) {
      select.addEventListener("change", function (event) {
        applyTheme(event.target.value, true);
      });
    }

    document.querySelectorAll("[data-theme-choice]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        applyTheme(btn.getAttribute("data-theme-choice"), true);
      });
    });

    if (mediaQuery) {
      var onOsChange = function () {
        if (getSavedMode() === "default") {
          applyTheme("default", false);
        }
      };
      if (typeof mediaQuery.addEventListener === "function") {
        mediaQuery.addEventListener("change", onOsChange);
      } else if (typeof mediaQuery.addListener === "function") {
        mediaQuery.addListener(onOsChange);
      }
    }
  });
})();
