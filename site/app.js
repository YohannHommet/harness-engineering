(function () {
  var root = document.documentElement;
  var toggle = document.getElementById("theme");
  var order = ["paper", "carbon"];

  function fromUrl() {
    try {
      var requested = new URLSearchParams(window.location.search).get("theme");
      if (!requested && window.location.hash) requested = window.location.hash.replace("#", "");
      if (requested && order.indexOf(requested) !== -1) return requested;
    } catch (error) {}
    return null;
  }

  function read() {
    var linked = fromUrl();
    if (linked) return linked;
    try {
      var stored = localStorage.getItem("harness-theme");
      if (stored && order.indexOf(stored) !== -1) return stored;
    } catch (error) {}
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "carbon" : "paper";
  }

  function apply(theme) {
    root.setAttribute("data-theme", theme);
    if (toggle) {
      toggle.textContent = theme === "paper" ? "carbon" : "paper";
      toggle.setAttribute("aria-pressed", String(theme === "carbon"));
      toggle.setAttribute("aria-label", theme === "paper" ? "Switch to carbon theme" : "Switch to paper theme");
    }
  }

  apply(read());

  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "paper" ? "carbon" : "paper";
      apply(next);
      try { localStorage.setItem("harness-theme", next); } catch (error) {}
    });
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy") || "";
      var previous = button.textContent;
      function feedback() {
        button.textContent = "copied";
        button.classList.add("done");
        setTimeout(function () {
          button.textContent = previous;
          button.classList.remove("done");
        }, 1600);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(feedback).catch(function () {});
      } else {
        feedback();
      }
    });
  });
})();