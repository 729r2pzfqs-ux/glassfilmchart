/* Net VLT calculator: light transmissions multiply. */
(function () {
  "use strict";
  var glass = document.getElementById("vlt-glass");
  var film = document.getElementById("vlt-film");
  var film2 = document.getElementById("vlt-film2");
  var out = document.getElementById("vlt-out");
  var txt = document.getElementById("vlt-txt");
  var pane = document.getElementById("vlt-pane");
  var target = document.getElementById("vlt-target");
  var need = document.getElementById("vlt-need");
  if (!glass) return;

  function num(el) {
    var v = parseFloat(el.value);
    if (isNaN(v)) return null;
    return Math.max(1, Math.min(100, v));
  }
  function run() {
    var g = num(glass), f = num(film);
    var f2 = film2.value ? num(film2) : 100;
    if (g === null || f === null || f2 === null) { out.textContent = "?"; return; }
    var net = g * f * f2 / 10000;
    var shown = net < 10 ? net.toFixed(1) : Math.round(net);
    out.textContent = shown + "%";
    pane.style.setProperty("--o", (1 - Math.pow(net / 100, 1 / 2.2)).toFixed(3));
    txt.textContent = "A tint meter on this window should read about " + shown +
      "% VLT. That is the number a tint law limit is compared against, not the " +
      f + "% printed on the film box.";
    var t = num(target);
    if (t !== null) {
      if (t >= g) {
        need.textContent = "Your glass alone is already at or below " + t +
          "%, so no film can be added and stay at that limit.";
      } else {
        var f3 = Math.ceil(t / g * 100);
        need.textContent = "To stay at or above " + t + "% on " + g +
          "% glass, the film itself must be " + f3 + "% VLT or lighter.";
      }
    }
  }
  [glass, film, film2, target].forEach(function (el) {
    el.addEventListener("input", run);
  });
  run();
})();
