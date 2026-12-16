(function () {
  "use strict";

  function csrfToken(widget) {
    var form = widget.closest("form");
    var input = form && form.querySelector("input[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
  }

  function setMode(widget, mode) {
    var textarea = widget.querySelector("textarea");
    var preview = widget.querySelector(".md-widget__preview");
    widget.querySelectorAll(".md-widget__tab").forEach(function (tab) {
      tab.classList.toggle("is-active", tab.dataset.mode === mode);
    });
    if (mode === "write") {
      preview.hidden = true;
      textarea.hidden = false;
      return;
    }
    preview.style.minHeight = textarea.offsetHeight + "px";
    preview.innerHTML = "<p>…</p>";
    preview.hidden = false;
    textarea.hidden = true;
    var body = new URLSearchParams();
    body.append("text", textarea.value);
    fetch(widget.dataset.previewUrl, {
      method: "POST",
      headers: { "X-CSRFToken": csrfToken(widget), "Content-Type": "application/x-www-form-urlencoded" },
      body: body.toString(),
      credentials: "same-origin",
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        preview.innerHTML = data.html || "<p><em>—</em></p>";
        if (window.PortfolioArtifacts) window.PortfolioArtifacts.init(preview);
      })
      .catch(function () { preview.innerHTML = "<p>Preview failed.</p>"; });
  }

  document.addEventListener("click", function (event) {
    var tab = event.target.closest(".md-widget__tab");
    if (!tab) return;
    event.preventDefault();
    setMode(tab.closest(".md-widget"), tab.dataset.mode);
  });
})();
