(() => {
  const collapsedKey = "medibot.sidebarCollapsed";

  const refreshIcons = () => {
    if (window.lucide) {
      window.lucide.createIcons();
    }
  };

  const shell = () => document.getElementById("app-shell");

  const setCollapsed = (collapsed) => {
    const root = shell();
    if (!root) {
      return;
    }
    root.classList.toggle("is-collapsed", collapsed);
    window.localStorage.setItem(collapsedKey, collapsed ? "1" : "0");
    document.querySelectorAll("[data-sidebar-toggle]").forEach((button) => {
      button.setAttribute("aria-expanded", collapsed ? "false" : "true");
    });
  };

  const toggleMobileSidebar = (open) => {
    const root = shell();
    if (!root) {
      return;
    }
    root.classList.toggle("is-sidebar-open", open);
  };

  const grow = (textarea) => {
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
  };

  window.MediBot = {
    afterSend(form) {
      const empty = document.querySelector("#transcript .empty-state");
      if (empty) {
        empty.remove();
      }
      form.reset();
      const textarea = form.querySelector("textarea");
      if (textarea) {
        grow(textarea);
      }
      refreshIcons();
      const transcript = document.getElementById("transcript");
      if (transcript) {
        transcript.scrollTop = transcript.scrollHeight;
      }
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    const root = shell();
    if (root && window.localStorage.getItem(collapsedKey) === "1") {
      setCollapsed(true);
    }
    refreshIcons();
    document.querySelectorAll("[data-autogrow]").forEach(grow);
  });

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-sidebar-toggle]");
    if (toggle) {
      if (window.matchMedia("(max-width: 860px)").matches) {
        const root = shell();
        toggleMobileSidebar(!root?.classList.contains("is-sidebar-open"));
      } else {
        const root = shell();
        setCollapsed(!root?.classList.contains("is-collapsed"));
      }
    }
    if (event.target.closest("[data-sidebar-close]")) {
      toggleMobileSidebar(false);
    }
  });

  document.addEventListener("input", (event) => {
    if (event.target.matches("[data-autogrow]")) {
      grow(event.target);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.target.matches("#message") && event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      event.target.form?.requestSubmit();
    }
  });

  document.body.addEventListener("htmx:afterSwap", () => {
    refreshIcons();
    document.querySelectorAll("[data-autogrow]").forEach(grow);
    toggleMobileSidebar(false);
  });
})();
