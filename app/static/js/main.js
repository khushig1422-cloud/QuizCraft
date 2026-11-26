/* QuizCraft — small, dependency-free front-end helpers.
   Everything here is presentation only. Permissions and scoring
   always happen on the Flask server. */

(function () {
  "use strict";

  document.documentElement.classList.add("js");

  /* ------------------------------------------------------------------
     Header shadow after scrolling
     ------------------------------------------------------------------ */
  var header = document.getElementById("site-header");

  function updateHeader() {
    if (!header) return;
    header.classList.toggle("is-scrolled", window.scrollY > 8);
  }

  updateHeader();
  window.addEventListener("scroll", updateHeader, { passive: true });

  /* ------------------------------------------------------------------
     Mobile navigation
     ------------------------------------------------------------------ */
  var toggle = document.getElementById("nav-toggle");
  var menu = document.getElementById("nav-menu");

  function setMenu(open) {
    if (!toggle || !menu) return;
    menu.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.setAttribute(
      "aria-label",
      open ? "Close navigation menu" : "Open navigation menu"
    );
  }

  function closeMenu() {
    setMenu(false);
  }

  if (toggle && menu) {
    toggle.addEventListener("click", function () {
      setMenu(!menu.classList.contains("is-open"));
    });

    menu.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && menu.classList.contains("is-open")) {
        closeMenu();
        toggle.focus();
      }
    });

    document.addEventListener("click", function (event) {
      if (
        menu.classList.contains("is-open") &&
        !menu.contains(event.target) &&
        !toggle.contains(event.target)
      ) {
        closeMenu();
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 860) closeMenu();
    });
  }

  /* ------------------------------------------------------------------
     Reveal-on-scroll (respects prefers-reduced-motion via CSS)
     ------------------------------------------------------------------ */
  var revealItems = document.querySelectorAll(".reveal");

  if ("IntersectionObserver" in window && revealItems.length) {
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );

    revealItems.forEach(function (item, index) {
      item.style.transitionDelay = Math.min(index % 6, 5) * 60 + "ms";
      observer.observe(item);
    });
  } else {
    revealItems.forEach(function (item) {
      item.classList.add("is-visible");
    });
  }

  /* ------------------------------------------------------------------
     Progress bars that declare their value with data-progress
     ------------------------------------------------------------------ */
  document.querySelectorAll(".progress-fill[data-progress]").forEach(function (bar) {
    var value = Number(bar.dataset.progress);
    if (!Number.isNaN(value)) {
      var safe = Math.max(0, Math.min(100, value));
      bar.style.width = safe + "%";
    }
  });

  /* ------------------------------------------------------------------
     Copy-to-clipboard buttons (classroom invitation links)
     ------------------------------------------------------------------ */
  function copyText(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text);
    }

    return new Promise(function (resolve, reject) {
      var helper = document.createElement("textarea");
      helper.value = text;
      helper.setAttribute("readonly", "");
      helper.style.position = "fixed";
      helper.style.top = "-1000px";
      helper.style.opacity = "0";
      document.body.appendChild(helper);
      helper.select();

      try {
        var ok = document.execCommand("copy");
        document.body.removeChild(helper);
        if (ok) resolve();
        else reject(new Error("Copy command was rejected."));
      } catch (error) {
        document.body.removeChild(helper);
        reject(error);
      }
    });
  }

  document.querySelectorAll("[data-copy-target]").forEach(function (button) {
    var label = button.querySelector("[data-copy-label]");
    var originalLabel = label ? label.textContent : "";
    var resetTimer = null;

    button.addEventListener("click", function () {
      var target = document.querySelector(button.dataset.copyTarget);
      if (!target) return;

      var value = "value" in target ? target.value : target.textContent;
      copyText(value.trim())
        .then(function () {
          button.classList.add("is-copied");
          if (label) label.textContent = "Copied!";
          if (resetTimer) window.clearTimeout(resetTimer);
          resetTimer = window.setTimeout(function () {
            button.classList.remove("is-copied");
            if (label) label.textContent = originalLabel;
          }, 2000);
        })
        .catch(function () {
          if (label) label.textContent = "Press Ctrl+C";
          target.focus();
          if ("select" in target) target.select();
        });
    });
  });
  /* ------------------------------------------------------------------
     SkillForge answer options: keep the visual selection in sync
     ------------------------------------------------------------------ */
  document.querySelectorAll(".sf-option input[type='radio']").forEach(function (input) {
    input.addEventListener("change", function () {
      document.querySelectorAll("input[name='" + input.name + "']").forEach(function (peer) {
        var label = peer.closest(".sf-option");
        if (label) label.classList.toggle("is-selected", peer.checked);
      });
    });
  });

  /* ------------------------------------------------------------------
     SkillForge session navigation: one question at a time, progress,
     jump buttons and client-side "answer every question" guidance.
     The server still validates every answer and calculates the score.
     ------------------------------------------------------------------ */
  document.querySelectorAll("[data-sf-session]").forEach(function (form) {
    var questions = Array.prototype.slice.call(
      form.querySelectorAll(".sf-question")
    );
    if (!questions.length) return;

    var prevButton = form.querySelector("[data-sf-prev]");
    var nextButton = form.querySelector("[data-sf-next]");
    var submitButton = form.querySelector("[data-sf-submit]");
    var progressLabel = form.querySelector("[data-sf-progress-label]");
    var stepStatus = form.querySelector("[data-sf-step-status]");
    var answeredCount = form.querySelector("[data-sf-answered-count]");
    var progressFill = form.querySelector("[data-sf-progress-fill]");
    var progressBar = form.querySelector("[role='progressbar']");
    var questionList = form.querySelector("[data-sf-question-list]");
    var jumpButtons = Array.prototype.slice.call(
      form.querySelectorAll("[data-sf-jump]")
    );

    var requestedStart = Number(form.dataset.firstUnanswered);
    var current = Number.isNaN(requestedStart) ? 0 : requestedStart;
    current = Math.max(0, Math.min(questions.length - 1, current));

    function isAnswered(question) {
      return !!question.querySelector("input[type='radio']:checked");
    }

    function refresh() {
      var answered = questions.filter(isAnswered).length;
      var human = "Question " + (current + 1) + " of " + questions.length;

      if (progressLabel) progressLabel.textContent = human;
      if (stepStatus) stepStatus.textContent = human;
      if (answeredCount) {
        answeredCount.textContent =
          answered + " of " + questions.length + " answered";
      }

      var percent = ((current + 1) / questions.length) * 100;
      if (progressFill) progressFill.style.width = percent + "%";
      if (progressBar) {
        progressBar.setAttribute("aria-valuenow", String(current + 1));
      }

      questions.forEach(function (question, index) {
        question.classList.toggle("is-active", index === current);
      });

      jumpButtons.forEach(function (button, index) {
        button.classList.toggle("is-current", index === current);
        button.classList.toggle("is-answered", isAnswered(questions[index]));
        if (index === current) {
          button.setAttribute("aria-current", "step");
        } else {
          button.removeAttribute("aria-current");
        }
      });

      if (prevButton) prevButton.disabled = current === 0;
      if (nextButton) nextButton.hidden = current === questions.length - 1;
      if (submitButton) submitButton.hidden = current !== questions.length - 1;
    }

    function goTo(index, shouldScroll) {
      current = Math.max(0, Math.min(questions.length - 1, index));
      refresh();
      if (shouldScroll && questionList) {
        questionList.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }

    if (prevButton) {
      prevButton.addEventListener("click", function () {
        goTo(current - 1, true);
      });
    }

    if (nextButton) {
      nextButton.addEventListener("click", function () {
        goTo(current + 1, true);
      });
    }

    jumpButtons.forEach(function (button) {
      button.addEventListener("click", function () {
        goTo(Number(button.dataset.sfJump), true);
      });
    });

    form.addEventListener("change", function (event) {
      if (event.target && event.target.type === "radio") refresh();
    });

    form.addEventListener("submit", function (event) {
      var missing = -1;
      for (var index = 0; index < questions.length; index += 1) {
        if (!isAnswered(questions[index])) {
          missing = index;
          break;
        }
      }
      if (missing === -1) return;

      event.preventDefault();
      goTo(missing, true);

      var warning = form.querySelector("[data-sf-warning]");
      if (!warning) {
        warning = document.createElement("div");
        warning.className = "sf-session-note sf-session-warning";
        warning.setAttribute("data-sf-warning", "");
        questionList.parentNode.insertBefore(warning, questionList);
      }
      warning.textContent =
        "Please answer question " + (missing + 1) + " before submitting.";
    });

    refresh();
  });
})();
