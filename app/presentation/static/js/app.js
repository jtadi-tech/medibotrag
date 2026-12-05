(() => {
  const collapsedKey = "medibot.sidebarCollapsed";
  const csrfCookieName = "medibot_csrf";

  const readCsrfToken = () => {
    const pattern = new RegExp(`(?:^|; )${csrfCookieName}=([^;]*)`);
    const match = document.cookie.match(pattern);
    return match ? decodeURIComponent(match[1]) : "";
  };

  const refreshIcons = () => {
    if (window.lucide) {
      window.lucide.createIcons();
    }
  };

  const shell = () => document.getElementById("app-shell");

  const transcript = () => document.getElementById("transcript");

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

  const scrollTranscript = () => {
    const el = transcript();
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  };

  const cloneTemplate = (id) => {
    const tpl = document.getElementById(id);
    if (!tpl || !(tpl instanceof HTMLTemplateElement)) {
      return null;
    }
    return tpl.content.firstElementChild?.cloneNode(true) ?? null;
  };

  const stageOutgoing = (form, text) => {
    const panel = transcript();
    if (!panel) {
      return false;
    }

    panel.querySelector(".empty-state")?.remove();
    document.getElementById("medibot-pending")?.remove();

    const userRow = cloneTemplate("tpl-outgoing-user");
    if (userRow) {
      const body = userRow.querySelector(".message-content");
      if (body) {
        body.textContent = text;
      }
      panel.appendChild(userRow);
    }

    const pending = cloneTemplate("tpl-pending-assistant");
    if (!pending) {
      return false;
    }
    panel.appendChild(pending);
    refreshIcons();
    pending.scrollIntoView({ block: "nearest", behavior: "smooth" });
    scrollTranscript();
    return true;
  };

  let composerInFlight = false;

  const setComposerBusy = (form, busy) => {
    form.classList.toggle("is-busy", busy);
    const button = form.querySelector("button[type='submit']");
    if (button) {
      button.disabled = busy;
    }
    const textarea = form.querySelector("textarea");
    if (textarea) {
      textarea.disabled = busy;
    }
  };

  window.MediBot = {
    async submitComposer(form) {
      if (composerInFlight) {
        return;
      }
      const textarea = form.querySelector("textarea");
      if (!textarea) {
        return;
      }
      const text = textarea.value.trim();
      if (!text) {
        return;
      }

      composerInFlight = true;
      setComposerBusy(form, true);
      textarea.value = "";
      grow(textarea);

      if (!stageOutgoing(form, text)) {
        composerInFlight = false;
        setComposerBusy(form, false);
        return;
      }
      try {
        const response = await fetch("/htmx/messages", {
          method: "POST",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded",
            "X-CSRF-Token": readCsrfToken(),
          },
          body: new URLSearchParams({ message: text }),
        });
        const pending = document.getElementById("medibot-pending");
        if (response.status === 401) {
          window.location.href = "/login";
          return;
        }
        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }
        const html = await response.text();
        if (!html.trim()) {
          pending?.remove();
          return;
        }
        if (pending) {
          pending.outerHTML = html;
        }
        refreshIcons();
        scrollTranscript();
      } catch {
        const pending = document.getElementById("medibot-pending");
        if (pending) {
          pending.classList.remove("message-pending");
          pending.removeAttribute("aria-busy");
          const status = pending.querySelector(".pending-status");
          if (status) {
            status.textContent =
              "MediBot could not complete that request. Try sending again.";
          }
        }
      } finally {
        composerInFlight = false;
        setComposerBusy(form, false);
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

  document.body.addEventListener("htmx:configRequest", (event) => {
    const token = readCsrfToken();
    if (token) {
      event.detail.headers["X-CSRF-Token"] = token;
    }
  });

  document.body.addEventListener("htmx:afterSwap", () => {
    refreshIcons();
    document.querySelectorAll("[data-autogrow]").forEach(grow);
    toggleMobileSidebar(false);
  });

  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.hasAttribute("data-chat-composer")) {
      return;
    }
    event.preventDefault();
    window.MediBot.submitComposer(form);
  });
})();