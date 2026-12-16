(function () {
  "use strict";

  function normalize(value) {
    if (!value) return null;
    value = String(value).trim();
    if (/^[0-9a-fA-F]{6}$/.test(value)) value = "#" + value;
    if (!/^#[0-9a-fA-F]{6}$/.test(value)) return null;
    return value.toLowerCase();
  }

  function bind(root) {
    if (root.dataset.colorReady) return;
    var swatch = root.querySelector("[data-color-swatch]");
    var hex = root.querySelector("[data-color-hex]");
    if (!swatch || !hex) return;
    root.dataset.colorReady = "1";

    swatch.addEventListener("input", function () {
      hex.value = swatch.value.toLowerCase();
      hex.dispatchEvent(new Event("input", { bubbles: true }));
    });

    function syncFromHex() {
      var value = normalize(hex.value);
      if (value) {
        hex.value = value;
        swatch.value = value;
      }
    }

    hex.addEventListener("input", syncFromHex);
    hex.addEventListener("change", syncFromHex);
    syncFromHex();
  }

  function init(scope) {
    (scope || document).querySelectorAll("[data-color-picker]").forEach(bind);
  }

  document.addEventListener("DOMContentLoaded", function () { init(document); });
  document.addEventListener("formset:added", function (event) { init(event.target); });
})();
