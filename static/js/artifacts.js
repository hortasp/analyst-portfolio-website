/* Renders chart artifacts (server-validated Chart.js configs embedded as JSON). */
(function () {
  "use strict";

  function cssVar(name, fallback) {
    var value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return value || fallback;
  }

  function palette() {
    return [
      cssVar("--color-primary", "#0f2744"), cssVar("--color-accent", "#0f6b5c"),
      "#e07a1f", "#9b4dca", "#d1435b", "#2a9d8f", "#8a6d3b", "#5c7cfa", "#6c757d", "#f4a261",
      "#264653", "#e76f51",
    ];
  }

  function withAlpha(hex, alpha) {
    var m = /^#?([0-9a-f]{6})$/i.exec(hex);
    if (!m) return hex;
    var n = parseInt(m[1], 16);
    return "rgba(" + (n >> 16 & 255) + "," + (n >> 8 & 255) + "," + (n & 255) + "," + alpha + ")";
  }

  function style(config) {
    var colors = palette();
    var circular = config.type === "pie" || config.type === "doughnut";
    config.data.datasets.forEach(function (dataset, i) {
      if (circular) {
        dataset.backgroundColor = dataset.data.map(function (_, j) { return colors[j % colors.length]; });
        dataset.borderColor = cssVar("--color-bg", "#fff");
      } else {
        var color = colors[i % colors.length];
        dataset.borderColor = color;
        dataset.backgroundColor = config.type === "line" ? withAlpha(color, 0.15) : withAlpha(color, 0.8);
        dataset.borderWidth = config.type === "line" ? 2 : 0;
        dataset.pointRadius = config.type === "line" ? 2 : undefined;
        dataset.spanGaps = true;
      }
    });
    var text = cssVar("--color-muted", "#5d6472");
    Chart.defaults.color = text;
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.borderColor = withAlpha(text.startsWith("#") ? text : "#888888", 0.15);
    return config;
  }

  function bindCollapse(root) {
    (root || document).querySelectorAll("[data-collapse-list]").forEach(function (list) {
      var toggle = list.querySelector("[data-collapse-toggle]");
      if (!toggle || toggle.dataset.boundCollapse) return;
      toggle.dataset.boundCollapse = "1";
      toggle.addEventListener("click", function () {
        var collapsed = list.getAttribute("data-collapsed") === "1";
        var next = !collapsed;
        list.setAttribute("data-collapsed", next ? "1" : "0");
        list.querySelectorAll(".is-collapsed-extra").forEach(function (el) {
          el.hidden = next;
        });
        toggle.textContent = next
          ? toggle.getAttribute("data-label-more") || toggle.textContent
          : toggle.getAttribute("data-label-less") || toggle.textContent;
      });
    });
  }

  function initCharts(root) {
    if (typeof Chart === "undefined") return;
    (root || document).querySelectorAll(".artifact-chart:not([data-ready])").forEach(function (figure) {
      var script = figure.querySelector("script[type='application/json']");
      var canvas = figure.querySelector("canvas");
      if (!script || !canvas) return;
      try {
        new Chart(canvas, style(JSON.parse(script.textContent)));
        figure.setAttribute("data-ready", "1");
      } catch (e) {
        var msg =
          (document.body && document.body.getAttribute("data-chart-error")) ||
          "Chart could not be rendered.";
        figure.insertAdjacentHTML(
          "beforeend",
          "<p class='artifact-error'></p>"
        );
        figure.querySelector(".artifact-error:last-child").textContent = msg;
      }
    });
  }

  function init(root) {
    initCharts(root);
    bindCollapse(root);
  }

  window.PortfolioArtifacts = { init: init };
  document.addEventListener("DOMContentLoaded", function () { init(document); });
  document.addEventListener("htmx:afterSwap", function (event) { init(event.target); });
})();
