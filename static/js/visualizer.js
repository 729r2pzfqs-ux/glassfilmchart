/* Tint visualiser. The scenes are plain SVG; this script only moves two
   opacity values, the film colour and the paint colour.

   Model (illustrative, not photometric):
   - Looking out, light crosses the film once. Screen brightness follows
     VLT^(1/2.2), the usual display gamma, so overlay opacity is 1 - that.
   - Looking in from outside, the cabin is lit through the tinted glass and
     seen through it again, so the film counts roughly one and a half times. */
(function () {
  "use strict";
  function opIn(v) { return 1 - Math.pow(v / 100, 1 / 2.2); }
  function opOut(v) { return 1 - Math.pow(v / 100, 1.5 / 2.2); }

  document.querySelectorAll(".viz").forEach(function (viz) {
    var bands = JSON.parse(viz.getAttribute("data-bands"));
    var range = viz.querySelector("input[type=range]");
    var badge = viz.querySelector(".viz-pct");
    var blocks = viz.querySelector(".viz-blocks");
    var rName = viz.querySelector("[data-r=name]");
    var rPriv = viz.querySelector("[data-r=privacy]");
    var rNight = viz.querySelector("[data-r=night]");

    function press(group, btn) {
      viz.querySelectorAll(group).forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
    }

    function setPct(v) {
      v = Math.max(5, Math.min(90, Math.round(v)));
      range.value = v;
      viz.style.setProperty("--op-in", opIn(v).toFixed(3));
      viz.style.setProperty("--op-out", opOut(v).toFixed(3));
      badge.textContent = v + "%";
      blocks.textContent = "blocks " + (100 - v) + "% of visible light";
      var band = bands[bands.length - 1];
      for (var i = 0; i < bands.length; i++) {
        if (v <= bands[i].max) { band = bands[i]; break; }
      }
      rName.textContent = band.name;
      rPriv.textContent = band.privacy;
      rNight.textContent = band.night;
      viz.querySelectorAll(".chip[data-pct]").forEach(function (b) {
        b.setAttribute("aria-pressed", String(+b.getAttribute("data-pct") === v));
      });
      range.setAttribute("aria-valuetext", v + " percent VLT, " + band.name);
    }

    range.addEventListener("input", function () { setPct(+range.value); });
    viz.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      if (b.hasAttribute("data-pct")) setPct(+b.getAttribute("data-pct"));
      if (b.hasAttribute("data-view")) {
        viz.setAttribute("data-view", b.getAttribute("data-view"));
        press(".viz-tabs button", b);
      }
      if (b.hasAttribute("data-film")) {
        viz.style.setProperty("--film", b.getAttribute("data-film"));
        press("[data-film]", b);
      }
      if (b.hasAttribute("data-paint")) {
        viz.style.setProperty("--paint", b.getAttribute("data-paint"));
        press("[data-paint]", b);
      }
    });
    setPct(+range.value);
  });
})();
