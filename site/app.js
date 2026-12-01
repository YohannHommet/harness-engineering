(function () {
  var root = document.documentElement;
  var saved = null;
  try { saved = localStorage.getItem("harness-theme"); } catch (error) {}
  if (!saved) {
    saved = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
  }
  root.setAttribute("data-theme", saved);

  var toggle = document.getElementById("theme");
  function syncToggle() {
    if (!toggle) return;
    var light = root.getAttribute("data-theme") === "light";
    toggle.setAttribute("aria-pressed", String(light));
    toggle.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
  }
  syncToggle();

  if (toggle) {
    toggle.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      root.setAttribute("data-theme", next);
      try { localStorage.setItem("harness-theme", next); } catch (error) {}
      syncToggle();
    });
  }

  var nav = document.getElementById("nav");
  function onScroll() {
    if (nav) nav.classList.toggle("scrolled", window.scrollY > 8);
  }
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  var sections = document.querySelectorAll("main > section, .hero");
  if ("IntersectionObserver" in window) {
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.06 });
    sections.forEach(function (element) {
      element.classList.add("reveal");
      observer.observe(element);
    });
  }

  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy") || "";
      var label = button.querySelector("span");
      var previous = label ? label.textContent : "";
      function feedback() {
        if (label) {
          label.textContent = "Copied";
          setTimeout(function () { label.textContent = previous; }, 1600);
        }
        button.classList.add("done");
        setTimeout(function () { button.classList.remove("done"); }, 1600);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(feedback).catch(function () {});
      } else {
        feedback();
      }
    });
  });
})();
