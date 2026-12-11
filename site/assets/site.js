/* kembar. landing page behaviour */
(function () {
  "use strict";

  /* ---------- early-access forms ---------- */

  var params = new URLSearchParams(location.search);
  var source = params.get("utm_source");
  var ref = source
    ? "utm:" + source
    : document.referrer
      ? "ref:" + new URL(document.referrer).hostname
      : "direct";

  document.querySelectorAll("form.waitlist").forEach(function (form) {
    var tag = form.querySelector('input[name="tag"]');
    var base = tag ? tag.value.split("-").slice(0, 2).join("-") : "site";
    if (tag) tag.value = (ref.indexOf("direct") === 0 ? base : base + "-" + ref).slice(0, 100);

    form.addEventListener("submit", function (event) {
      var input = form.querySelector('input[type="email"]');
      var status = form.nextElementSibling && form.nextElementSibling.classList.contains("status")
        ? form.nextElementSibling
        : null;

      var connect = form.getAttribute("data-connect");
      if (!connect || connect.indexOf("YOUR-") === 0) {
        event.preventDefault();
        if (status) {
          status.dataset.state = "error";
          status.textContent = form.dataset.errorId || "The early access list is not configured yet.";
        }
        return;
      }
      if (!input.checkValidity()) {
        event.preventDefault();
        if (status) {
          status.dataset.state = "error";
          status.textContent = input.value
            ? (form.dataset.errorBad || "That does not look like an email address.")
            : (form.dataset.errorEmpty || "Type your email address first.");
        }
        input.focus();
        return;
      }
      if (status) {
        status.dataset.state = "";
        status.textContent = form.dataset.sending || "Opening the confirmation page…";
      }
      form.querySelector("button").disabled = true;
    });
  });

  /* ---------- hero player ---------- */

  var video = document.getElementById("hero-video");
  var toggle = document.querySelector(".player-toggle");
  var rail = document.getElementById("rail-track");
  var fill = document.querySelector(".rail-fill");
  var head = document.querySelector(".rail-head");
  var nowLabel = document.getElementById("rail-now");
  var endLabel = document.getElementById("rail-end");
  var playerFig = video ? video.closest(".player-fig") : null;

  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function two(n) { return (n < 10 ? "0" : "") + Math.floor(n); }
  function stamp(s) { return two(s / 60) + ":" + two(s % 60); }

  function paintToggle() {
    if (!toggle || !video) return;
    var paused = video.paused;
    toggle.dataset.playing = paused ? "false" : "true";
    toggle.setAttribute("aria-label", paused
      ? (toggle.dataset.labelPlay || "Play the video")
      : (toggle.dataset.labelPause || "Pause the video"));
  }

  function paintRail() {
    if (!rail || !video || !video.duration || !isFinite(video.duration)) return;
    var p = (video.currentTime / video.duration) * 100;
    if (playerFig) playerFig.style.setProperty("--p", p + "%");
    if (fill) fill.style.width = p + "%";
    if (head) head.style.left = p + "%";
    rail.setAttribute("aria-valuenow", video.currentTime.toFixed(1));
    if (nowLabel) nowLabel.textContent = stamp(video.currentTime);
    if (endLabel) endLabel.textContent = stamp(video.duration);
  }

  if (video && toggle) {
    var enabled = !reduce && video.offsetParent !== null;
    var autoPaused = false;

    toggle.addEventListener("click", function () {
      if (video.paused) {
        var p = video.play();
        if (p && p.catch) p.catch(function () {});
      } else {
        video.pause();
      }
    });

    video.addEventListener("play", paintToggle);
    video.addEventListener("pause", paintToggle);
    video.addEventListener("timeupdate", paintRail);
    video.addEventListener("loadedmetadata", function () {
      if (rail) rail.setAttribute("aria-valuemax", video.duration.toFixed(1));
      paintRail();
    });

    if (enabled) {
      var started = video.play();
      if (started && started.catch) started.catch(function () { paintToggle(); });
    }
    paintToggle();

    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting && !video.paused) {
            autoPaused = true;
            video.pause();
          } else if (entry.isIntersecting && autoPaused) {
            autoPaused = false;
            var p = video.play();
            if (p && p.catch) p.catch(function () {});
          }
        });
      }, { threshold: 0.25 }).observe(video);
    }

    if (rail) {
      function seekAt(clientX) {
        var box = rail.getBoundingClientRect();
        var ratio = Math.min(1, Math.max(0, (clientX - box.left) / box.width));
        if (video.duration) video.currentTime = ratio * video.duration;
        paintRail();
      }

      rail.addEventListener("pointerdown", function (event) {
        rail.setPointerCapture(event.pointerId);
        seekAt(event.clientX);
        rail.dataset.drag = "1";
      });
      rail.addEventListener("pointermove", function (event) {
        if (rail.dataset.drag === "1") seekAt(event.clientX);
      });
      rail.addEventListener("pointerup", function () { rail.dataset.drag = ""; });
      rail.addEventListener("pointercancel", function () { rail.dataset.drag = ""; });

      rail.addEventListener("keydown", function (event) {
        var step = event.shiftKey ? 2 : 0.5;
        if (event.key === "ArrowLeft") { video.currentTime = Math.max(0, video.currentTime - step); event.preventDefault(); }
        else if (event.key === "ArrowRight") { video.currentTime = Math.min(video.duration || 0, video.currentTime + step); event.preventDefault(); }
        else if (event.key === "Home") { video.currentTime = 0; event.preventDefault(); }
        else if (event.key === "End" && video.duration) { video.currentTime = video.duration - 0.05; event.preventDefault(); }
        else if (event.key === " ") {
          event.preventDefault();
          toggle.click();
        }
        paintRail();
      });
    }
  }

  /* ---------- before / after compare ---------- */

  var compare = document.querySelector(".compare");
  var range = compare ? compare.querySelector('input[type="range"]') : null;
  if (compare && range) {
    var setX = function () { compare.style.setProperty("--x", range.value + "%"); };
    range.addEventListener("input", setX);
    range.addEventListener("change", setX);
    setX();
  }

  /* ---------- reveals and small motion ---------- */

  var wantsLessMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var canReveal = !wantsLessMotion && "IntersectionObserver" in window;

  if (canReveal) {
    // Each group is one composition: selector, motion kind, first delay, sibling step.
    var groups = [
      { sel: ".hero h1, .hero .lede, .hero-actions, .hero-status", step: 90 },
      { sel: ".player-fig", kind: "develop", delay: 300 },
      { sel: ".shelf-side .strip", kind: "develop", step: 110, delay: 420 },
      { sel: ".shelf-side .figcap", delay: 640 },
      { sel: ".facts li", step: 70, delay: 680 },
      { sel: ".proof-head h2, .proof-head p", step: 80 },
      { sel: ".proof-fig", kind: "develop", delay: 120 },
      { sel: ".section > h2, .section > .section-lede, .diff h2, .faq h2", step: 80 },
      { sel: ".steps li", step: 90 },
      { sel: ".out", kind: "develop", step: 100 },
      { sel: ".why li", step: 70 },
      { sel: ".diff .panel", delay: 120 },
      { sel: ".faq details", step: 45 },
      { sel: ".band h2, .band .section-lede", step: 80 },
      { sel: ".band .waitlist", delay: 160 },
      { sel: ".band .assure li", step: 70, delay: 160 },
      { sel: ".band .fine", delay: 320 },
      { sel: ".foot-inner > *", step: 70 }
    ];

    var targets = [];
    groups.forEach(function (group) {
      document.querySelectorAll(group.sel).forEach(function (node, i) {
        if (node.hasAttribute("data-reveal")) return;
        node.setAttribute("data-reveal", group.kind || "rise");
        var delay = (group.delay || 0) + i * (group.step || 0);
        if (delay) node.style.setProperty("--d", Math.min(delay, 900) + "ms");
        targets.push(node);
      });
    });

    var revealer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-in");
        revealer.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -2% 0px" });

    requestAnimationFrame(function () {
      targets.forEach(function (node) { revealer.observe(node); });
    });
  }
})();
