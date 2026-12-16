/* Site chrome: mobile nav, theme toggle, agent example chips, FAB, waiting copy. */
(function () {
  "use strict";

  function waitingCopy() {
    var el = document.getElementById("agent-waiting-copy");
    if (el) {
      try {
        var parsed = JSON.parse(el.textContent || "[]");
        if (Array.isArray(parsed) && parsed.length) return parsed;
      } catch (e) {}
    }
    return [
      "Searching the CV…",
      "Checking open data…",
      "Reading project docs…",
      "Writing an answer…",
    ];
  }

  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }

  function bindExamples(root) {
    (root || document).querySelectorAll("[data-agent-example]").forEach(function (btn) {
      if (btn.dataset.boundExample) return;
      btn.dataset.boundExample = "1";
      btn.addEventListener("click", function () {
        var panel = btn.closest(".agent-fab__panel, .agent-page, .agent-widget") || document;
        var form = panel.querySelector(".agent-form") || document.querySelector(".agent-form");
        if (!form) return;
        var field = form.querySelector("[name='question']");
        if (field) {
          field.value = btn.getAttribute("data-agent-example") || btn.textContent;
          field.focus();
        }
      });
    });
  }

  /** Touch / phone UI: Enter should insert a newline. Desktop: Enter sends, Shift+Enter newlines. */
  function agentComposerUsesNewlineOnEnter() {
    try {
      return (
        window.matchMedia("(pointer: coarse)").matches ||
        window.matchMedia("(hover: none) and (pointer: coarse)").matches
      );
    } catch (e) {
      return navigator.maxTouchPoints > 0;
    }
  }

  function bindAgentComposerSubmit() {
    document.addEventListener("keydown", function (event) {
      if (event.key !== "Enter" || event.isComposing) return;
      var field = event.target;
      if (!field || field.tagName !== "TEXTAREA" || field.name !== "question") return;
      var form = field.closest(".agent-form");
      if (!form) return;
      if (agentComposerUsesNewlineOnEnter()) return;
      if (event.shiftKey) return;
      event.preventDefault();
      if (typeof form.requestSubmit === "function") form.requestSubmit();
      else form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
  }

  function startWaitingRotation(el) {
    if (!el) return;
    var text = el.querySelector("[data-agent-waiting-text]");
    if (!text) return;
    var copy = waitingCopy();
    var i = 0;
    text.textContent = copy[0];
    el._waitingTimer = window.setInterval(function () {
      i = (i + 1) % copy.length;
      text.textContent = copy[i];
    }, 2200);
  }

  function stopWaitingRotation(el) {
    if (!el || !el._waitingTimer) return;
    window.clearInterval(el._waitingTimer);
    el._waitingTimer = null;
  }

  function bindAgentFab() {
    var root = document.querySelector("[data-agent-fab]");
    if (!root) return;
    var toggle = root.querySelector("[data-agent-fab-toggle]");
    var panel = root.querySelector(".agent-fab__panel");
    var closeBtn = root.querySelector("[data-agent-fab-close]");
    if (!toggle || !panel) return;

    function setOpen(open) {
      panel.hidden = !open;
      root.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        var field = panel.querySelector("[name='question']");
        if (field) field.focus();
      }
    }

    toggle.addEventListener("click", function () {
      setOpen(panel.hidden);
    });
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        setOpen(false);
        toggle.focus();
      });
    }
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && root.classList.contains("is-open")) {
        setOpen(false);
        toggle.focus();
      }
    });
  }

  ready(function () {
    var toggle = document.querySelector(".nav-toggle");
    var nav = document.getElementById("site-nav");
    if (toggle && nav) {
      toggle.addEventListener("click", function () {
        var open = nav.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    var themeBtn = document.querySelector(".theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        var current = document.documentElement.dataset.theme || "auto";
        var next = current === "dark" ? "light" : current === "light" ? "auto" : "dark";
        document.documentElement.dataset.theme = next;
        localStorage.setItem("theme", next);
      });
    }

    bindExamples(document);
    bindAgentComposerSubmit();
    bindAgentFab();

    document.body.addEventListener("htmx:beforeRequest", function (event) {
      var form = event.target.closest ? event.target.closest(".agent-form") : null;
      if (!form) return;
      var indicatorSel = form.getAttribute("hx-indicator") || "";
      var waiting =
        (indicatorSel && indicatorSel.indexOf("#") === 0 && document.querySelector(indicatorSel)) ||
        form.parentElement.querySelector("[data-agent-waiting]") ||
        document.querySelector("[data-agent-waiting]");
      startWaitingRotation(waiting);
    });

    function scrollChatToNewAnswer(chat) {
      if (!chat) return;
      var answers = chat.querySelectorAll("[data-agent-answer], .agent-bubble--assistant");
      var answer = answers.length ? answers[answers.length - 1] : null;
      if (!answer) {
        chat.scrollTop = chat.scrollHeight;
        return;
      }
      var chatRect = chat.getBoundingClientRect();
      var answerRect = answer.getBoundingClientRect();
      chat.scrollTop += answerRect.top - chatRect.top;
    }

    document.body.addEventListener("htmx:afterRequest", function (event) {
      var form = event.target.closest ? event.target.closest(".agent-form") : null;
      if (!form) return;
      document.querySelectorAll("[data-agent-waiting]").forEach(stopWaitingRotation);
      var field = form.querySelector("[name='question']");
      if (field && event.detail && event.detail.successful) field.value = "";
    });

    document.body.addEventListener("htmx:afterSwap", function (event) {
      bindExamples(document);
      var target = event.detail && event.detail.target;
      if (!target || !target.classList || !target.classList.contains("agent-chat")) return;
      // Wait a frame so layout (charts, markdown) settles before scrolling.
      window.requestAnimationFrame(function () {
        scrollChatToNewAnswer(target);
      });
    });
  });
})();
