// SalesPilot AI — Vanilla JavaScript Core Interactions (ES6+, zero Node.js!)
(function () {
  // Restore persisted theme immediately
  const savedTheme = localStorage.getItem("sp_theme") || "light";
  if (savedTheme === "dark") document.documentElement.setAttribute("data-theme", "dark");

  window.spToast = function (message, type = "info") {
    let wrap = document.getElementById("sp-toast-wrap");
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.id = "sp-toast-wrap";
      wrap.className = "sp-toast-wrap";
      document.body.appendChild(wrap);
    }
    const el = document.createElement("div");
    el.className = `sp-toast ${type}`;
    el.textContent = message;
    wrap.appendChild(el);
    setTimeout(() => el.remove(), 4200);
  };

  window.spGetCsrf = function () {
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? match[1] : "";
  };

  window.spToggleSidebar = function () {
    const sb = document.getElementById("sp-sidebar");
    if (!sb) return;
    if (window.innerWidth <= 780) {
      sb.classList.toggle("open-mobile");
    } else {
      sb.classList.toggle("collapsed");
      localStorage.setItem("sp_sidebar_collapsed", sb.classList.contains("collapsed") ? "1" : "0");
    }
  };

  window.spToggleTheme = function () {
    const cur = document.documentElement.getAttribute("data-theme");
    const next = cur === "dark" ? "light" : "dark";
    if (next === "dark") document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    localStorage.setItem("sp_theme", next);
  };

  window.spToggleGroup = function (el) {
    el.closest(".sp-nav-group")?.classList.toggle("closed");
  };

  window.spOpenModal = function (id) {
    document.getElementById(id)?.classList.add("open");
  };
  window.spCloseModal = function (id) {
    document.getElementById(id)?.classList.remove("open");
  };

  document.addEventListener("DOMContentLoaded", () => {
    const sb = document.getElementById("sp-sidebar");
    if (sb && localStorage.getItem("sp_sidebar_collapsed") === "1" && window.innerWidth > 780) {
      sb.classList.add("collapsed");
    }
  });
})();
