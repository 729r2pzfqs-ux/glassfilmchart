/* "Is my tint legal" checker. Limits come from data-laws on the page. */
(function () {
  "use strict";
  var box = document.getElementById("law-check");
  if (!box) return;
  var laws = JSON.parse(box.getAttribute("data-laws"));
  var st = document.getElementById("lc-state");
  var veh = document.getElementById("lc-veh");
  var win = document.getElementById("lc-win");
  var vlt = document.getElementById("lc-vlt");
  var out = document.getElementById("lc-out");
  var txt = document.getElementById("lc-txt");
  var names = { f: "front side windows", b: "rear side windows", r: "rear window" };

  function run() {
    var s = laws[st.value];
    var v = parseFloat(vlt.value);
    if (!s || isNaN(v)) { out.textContent = "?"; return; }
    var limit = win.value === "f" ? s.f : s[win.value][veh.value];
    var where = "the " + names[win.value] + " in " + s.n;
    var ok, msg;
    if (limit === "none") {
      ok = false;
      msg = s.n + " does not allow film on the front side windows, whatever the percentage.";
    } else if (limit === "any") {
      ok = true;
      msg = "There is no darkness limit on " + where + " for this vehicle. Other conditions, such as side mirrors, can apply.";
    } else if (v >= limit) {
      ok = true;
      msg = v + "% meets the " + limit + "% minimum on " + where + ". The reading must include the factory glass.";
    } else {
      ok = false;
      msg = v + "% is darker than the " + limit + "% minimum on " + where + ".";
    }
    out.textContent = ok ? "Legal" : "Too dark";
    out.style.color = ok ? "#0B6E78" : "#A5341F";
    txt.innerHTML = msg + ' <a href="' + s.u + '">See the full ' + s.n + " rules</a>.";
  }
  [st, veh, win, vlt].forEach(function (el) {
    el.addEventListener("input", run);
    el.addEventListener("change", run);
  });
  run();
})();
