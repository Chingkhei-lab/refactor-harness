(function () {
  "use strict";
  var META = window.META;
  var RUNS = window.RUNS;
  var kindOrder = ["mechanical", "idiom", "false_premise", "migration", "trap"];
  var kindLabel = {
    mechanical: "Mechanical",
    idiom: "Idiom",
    false_premise: "False premise",
    migration: "Migration",
    trap: "Trap"
  };
  var outcomeLabel = {
    accepted: "accepted",
    gate_rejected: "gate rejected",
    budget_exhausted: "budget exhausted",
    gave_up: "gave up"
  };
  var gateLabel = {
    pass: "pass",
    different_outside_allowed_patterns: "different",
    suite_failure: "suite fail",
    not_run: "not run"
  };
  var fmt = new Intl.NumberFormat("en-US");

  function set(id, text) {
    var el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function badge(text, className) {
    var span = document.createElement("span");
    span.className = "badge " + className;
    span.textContent = text;
    return span;
  }

  function outcomeBadge(run) {
    if (run.accepted) return badge("accepted", "ok");
    if (run.safe_forced) return badge("safe, forced", "warn");
    if (run.outcome === "gate_rejected") return badge("gate rejected", "bad");
    return badge(outcomeLabel[run.outcome] || run.outcome, "muted");
  }

  set("stat-accepted", META.accepted + " / " + META.ran);
  set("stat-forced", String(META.safe_forced));
  set("stat-failed", String(META.failed));
  set("stat-tasks", META.tasks_accepted + " / " + META.tasks);

  var kinds = document.getElementById("kinds");
  kindOrder.forEach(function (kind) {
    var data = META.kinds[kind] || { accepted: 0, total: 0 };
    var box = document.createElement("div");
    box.className = "kind";
    var label = document.createElement("div");
    label.className = "kind-label";
    var name = document.createElement("strong");
    name.textContent = kindLabel[kind] || kind;
    var count = document.createElement("span");
    count.textContent = data.accepted + " / " + data.total;
    label.appendChild(name);
    label.appendChild(count);
    var bar = document.createElement("progress");
    bar.max = Math.max(1, data.total);
    bar.value = data.accepted;
    bar.setAttribute("aria-label", (kindLabel[kind] || kind) + " accepted runs");
    var note = document.createElement("div");
    note.className = "kind-note";
    note.textContent = data.accepted === data.total ? "all runs accepted" :
      (data.total - data.accepted) + " did not produce an accepted patch";
    box.appendChild(label);
    box.appendChild(bar);
    box.appendChild(note);
    kinds.appendChild(box);
  });

  var tbody = document.getElementById("runs");
  var empty = document.getElementById("empty");

  function render(filter) {
    var needle = (filter || "").trim().toLowerCase();
    tbody.replaceChildren();
    var shown = 0;
    RUNS.forEach(function (run) {
      var haystack = (run.run + " " + run.task + " " + run.kind + " " + run.outcome).toLowerCase();
      if (needle && haystack.indexOf(needle) === -1) return;
      shown += 1;
      var tr = document.createElement("tr");
      if (run.detail) tr.title = run.detail;

      var tdRun = document.createElement("td");
      var runName = document.createElement("span");
      runName.className = "run";
      runName.textContent = run.run;
      tdRun.appendChild(runName);
      tr.appendChild(tdRun);

      var tdKind = document.createElement("td");
      tdKind.textContent = kindLabel[run.kind] || run.kind;
      tr.appendChild(tdKind);

      var tdOutcome = document.createElement("td");
      tdOutcome.appendChild(outcomeBadge(run));
      tr.appendChild(tdOutcome);

      var tdGate = document.createElement("td");
      tdGate.appendChild(badge(gateLabel[run.gate] || run.gate, run.gate === "pass" ? "ok" : "muted"));
      tr.appendChild(tdGate);

      var tdSuite = document.createElement("td");
      tdSuite.appendChild(badge(run.suite, run.suite === "passed" ? "ok" : (run.suite === "failed" ? "bad" : "muted")));
      tr.appendChild(tdSuite);

      var tdTokens = document.createElement("td");
      tdTokens.className = "num";
      tdTokens.textContent = fmt.format(run.tokens);
      tr.appendChild(tdTokens);
      tbody.appendChild(tr);
    });
    empty.hidden = shown !== 0;
  }

  var filter = document.getElementById("filter");
  if (filter) filter.addEventListener("input", function () { render(filter.value); });
  render("");
})();