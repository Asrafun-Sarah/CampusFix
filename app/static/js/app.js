/* CampusFix shared client-side interactions */

(function () {
  "use strict";

  // Mobile navigation toggle
  const toggleBtn = document.querySelector("[data-nav-toggle]");
  const navMenu = document.querySelector("[data-nav-menu]");
  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener("click", () => {
      const open = navMenu.classList.toggle("is-open");
      toggleBtn.setAttribute("aria-expanded", String(open));
    });
  }

  // Dismissible alerts
  document.addEventListener("click", (event) => {
    const closeBtn = event.target.closest("[data-dismiss-alert]");
    if (closeBtn) {
      const alertBox = closeBtn.closest(".alert");
      if (alertBox) alertBox.remove();
    }
  });

  // Shared CSRF token helper for JSON requests
  window.CampusFix = {
    getCsrfToken() {
      const meta = document.querySelector('meta[name="csrf-token"]');
      return meta ? meta.getAttribute("content") : "";
    },
    async fetchJson(url, options = {}) {
      const headers = Object.assign(
        {
          Accept: "application/json",
          "X-CSRF-Token": this.getCsrfToken(),
        },
        options.headers || {}
      );
      const response = await fetch(url, Object.assign({}, options, { headers }));
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        const err = new Error(data.error || `Request failed (${response.status})`);
        err.status = response.status;
        err.data = data;
        throw err;
      }
      return data;
    },
    escapeHtml(value) {
      const div = document.createElement("div");
      div.textContent = value == null ? "" : String(value);
      return div.innerHTML;
    },
  };
})();
