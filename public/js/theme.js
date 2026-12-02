/**
 * Theme manager supporting Default (OS preference), Light, and Dark modes.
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

  function syncControls(mode) {
    document.querySelectorAll("[data-theme-choice]").forEach(function (btn) {
      var isActive = btn.getAttribute("data-theme-choice") === mode;
      btn.setAttribute("aria-pressed", String(isActive));
      btn.classList.toggle("active", isActive);
    });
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
      } catch (_err) {}
    }

    syncControls(safeMode);
    window.dispatchEvent(
      new CustomEvent("crm:themechange", {
        detail: { mode: safeMode, resolved: resolved },
      })
    );
  }

  applyTheme(getSavedMode(), false);

  document.addEventListener("DOMContentLoaded", function () {
    syncControls(getSavedMode());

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
