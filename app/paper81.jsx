// Cutroom paper graphics. Run from After Effects: File > Scripts > Run Script File.
// Builds one transparent main comp and one editable comp per graphic.
(function () {
  var DATA = /*PAPER*/null;
  if (!DATA) { alert("Run the script that Cutroom generated for your video."); return; }

  // ---------- CLIENT LOOK ----------
  var L0 = DATA.look, NAVY = L0.paper, DARK = L0.dark, CYAN = L0.accent, CREAM = L0.text, EDGE = L0.edge;
  var FONT_BIG = L0.fontBig, FONT_SMALL = L0.fontSmall;

  // ---------- COMP ----------
  // Graphics are drawn at 2160 x 3840, then scaled to the video.
  var W = 2160, H = 3840, FPS = DATA.fps, TOTAL = DATA.duration, FIT = DATA.w / W;
  var TOP = {lower: 1950, middle: 1400, upper: 420}[L0.position];
  var STEP = L0.stepped, TORN = L0.edges === "torn";

  var ICONS = {
    scales: [{v: [[24,7],[24,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[14,41],[34,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[9,13],[39,13]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[12,13],[6,28],[18,28]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true},{v: [[36,13],[30,28],[42,28]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true}],
    watch: [{v: [[24,11],[40,27],[24,43],[8,27]],i: [[-8.8368,0],[0,-8.8368],[8.8368,0],[0,8.8368]],o: [[8.8368,0],[0,8.8368],[-8.8368,0],[0,-8.8368]],c: true},{v: [[24,18],[24,27],[30,31]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: false},{v: [[18,5],[30,5]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    gavel: [{v: [[22,6],[32,16],[22,26],[12,16]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[27,21],[41,35]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[8,42],[30,42]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    book: [{v: [[24,12],[6,9],[6,38],[24,41],[42,38],[42,9]],i: [[5,-4],[6,-1],[0,0],[-5,-4],[-6,-1],[0,0]],o: [[-5,-4],[0,0],[6,-1],[5,-4],[0,0],[-6,-1]],c: true},{v: [[24,12],[24,41]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    list: [{v: [[11,5],[31,5],[38,12],[38,43],[11,43]],i: [[0,0],[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[18,19],[31,19]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[18,27],[31,27]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[18,35],[26,35]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    hands: [{v: [[15,7],[22,14],[15,21],[8,14]],i: [[-3.8661000000000003,0],[0,-3.8661000000000003],[3.8661000000000003,0],[0,3.8661000000000003]],o: [[3.8661000000000003,0],[0,3.8661000000000003],[-3.8661000000000003,0],[0,-3.8661000000000003]],c: true},{v: [[33,7],[40,14],[33,21],[26,14]],i: [[-3.8661000000000003,0],[0,-3.8661000000000003],[3.8661000000000003,0],[0,3.8661000000000003]],o: [[3.8661000000000003,0],[0,3.8661000000000003],[-3.8661000000000003,0],[0,-3.8661000000000003]],c: true},{v: [[3,40],[15,26],[24,31],[33,26],[45,40]],i: [[0,0],[-7,0],[-2,-3],[-4,0],[0,-9]],o: [[0,-9],[4,0],[2,-3],[7,0],[0,0]],c: false}],
    shield: [{v: [[24,5],[40,11],[40,23],[24,44],[8,23],[8,11]],i: [[0,0],[0,0],[0,0],[9,-4],[0,10],[0,0]],o: [[0,0],[0,0],[0,10],[-9,-4],[0,0],[0,0]],c: true},{v: [[16,24],[22,30],[32,18]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: false}],
    person: [{v: [[24,5],[33,14],[24,23],[15,14]],i: [[-4.9707,0],[0,-4.9707],[4.9707,0],[0,4.9707]],o: [[4.9707,0],[0,4.9707],[-4.9707,0],[0,-4.9707]],c: true},{v: [[7,43],[24,27],[41,43]],i: [[0,0],[-10,0],[0,-11]],o: [[0,-11],[10,0],[0,0]],c: false}],
    court: [{v: [[5,18],[24,6],[43,18]],i: [[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0]],c: true},{v: [[11,18],[11,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[20,18],[20,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[28,18],[28,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[37,18],[37,37]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false},{v: [[5,42],[43,42]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}],
    bag: [{v: [[5,15],[43,15],[43,40],[5,40]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: true},{v: [[17,15],[17,8],[31,8],[31,15]],i: [[0,0],[0,0],[0,0],[0,0]],o: [[0,0],[0,0],[0,0],[0,0]],c: false},{v: [[5,26],[43,26]],i: [[0,0],[0,0]],o: [[0,0],[0,0]],c: false}]
  };

  function slip(at, x, y, w, h, r, big, size, small, icon, layout) {
    return {k: "slip", at: at, x: x, y: y, w: w, h: h, r: r, big: big, size: size, small: small, icon: icon, layout: layout};
  }
  function bound(v, a, b) { return Math.max(a, Math.min(b, v)); }
  // Places the planned pieces. Times are seconds after the graphic starts.
  function arrange(G) {
    var out = [], i, e, n = {line: 0, card: 0}, lines = 0, cards = 0, w;
    for (i = 0; i < G.items.length; i++) if (G.items[i].type === "line") lines++;
    for (i = 0; i < G.items.length; i++) {
      e = G.items[i];
      if (e.type === "head") out.push(slip(e.at, 130, 196, 1600, 300, -2.5, e.text, bound(e.text.length * 107, 700, 1440), "", "", "center"));
      else if (e.type === "slip") out.push(slip(e.at, 250, 510, 1360, 330, 2, e.text, 110, e.small, e.icon, "side"));
      else if (e.type === "card") {
        out.push(slip(e.at, (cards === (arabic(e.text) ? 1 : 0)) ? 130 : 945, cards ? 518 : 500, 785, 400, cards ? -2.2 : 2.2, e.text, 88, e.small, e.icon, "card"));
        cards++;
      } else if (e.type === "stamp") {
        w = bound(88 + e.text.length * 44, 420, 800);
        out.push({k: "stamp", at: e.at, x: lines ? 190 : 170, y: lines ? 765 : 40, w: w, h: 158, r: -8, big: e.text, size: 76});
      } else {
        out.push({k: "line", at: e.at, words: e.words, right: 1740, y: lines > 1 && !n.line ? 85 : 430, maxH: lines > 1 && !n.line ? 205 : 330,
          maxW: lines > 1 && !n.line ? 1250 : 1480, color: lines > 1 && !n.line ? CREAM : CYAN, big: e.text, r: -4});
        n.line++;
      }
    }
    return out;
  }

  // ---------- HELPERS ----------
  var warnings = [], missing = {};
  function warn(m) { if (!missing[m]) { missing[m] = true; warnings.push(m); } }
  function arabic(s) { return /[\u0590-\u08ff]/.test(s); }
  function rgb(h) { return [parseInt(h.substr(1, 2), 16) / 255, parseInt(h.substr(3, 2), 16) / 255, parseInt(h.substr(5, 2), 16) / 255]; }
  function tr(layer, name) { return layer.property("ADBE Transform Group").property(name); }
  function pos(l) { return tr(l, "ADBE Position"); }
  function anc(l) { return tr(l, "ADBE Anchor Point"); }
  function scl(l) { return tr(l, "ADBE Scale"); }
  function rot(l) { return tr(l, "ADBE Rotate Z"); }

  function ease(prop) {
    // fast in, soft landing. Failure here only changes the feel, never the layout.
    try {
      var i, d, n = 1, e, o, a;
      if (prop.propertyValueType === PropertyValueType.TwoD) n = 2;
      if (prop.propertyValueType === PropertyValueType.ThreeD) n = 3;
      for (i = 1; i <= prop.numKeys; i++) {
        e = []; o = [];
        for (a = 0; a < n; a++) { e.push(new KeyframeEase(0, 75)); o.push(new KeyframeEase(0, 20)); }
        prop.setTemporalEaseAtKey(i, e, o);
      }
    } catch (err) {}
  }
  function keys(prop, list, soft) {
    var i;
    for (i = 0; i < list.length; i++) prop.setValueAtTime(list[i][0], list[i][1]);
    if (soft) ease(prop);
    straight(prop);
  }
  // Straight motion paths, so nothing drifts between two equal position keys
  function straight(prop) {
    var i, z;
    if (prop.propertyValueType !== PropertyValueType.TwoD_SPATIAL && prop.propertyValueType !== PropertyValueType.ThreeD_SPATIAL) return;
    z = prop.propertyValueType === PropertyValueType.ThreeD_SPATIAL ? [0, 0, 0] : [0, 0];
    for (i = 1; i <= prop.numKeys; i++) {
      prop.setSpatialAutoBezierAtKey(i, false);
      prop.setSpatialContinuousAtKey(i, false);
      prop.setSpatialTangentsAtKey(i, z, z);
    }
  }
  function control(comp, name, x, y) {
    var c = comp.layers.addShape();
    c.name = name; c.label = 8;
    anc(c).setValue([0, 0]); pos(c).setValue([x, y]);
    return c;
  }
  function shapeLayer(comp, name) {
    var l = comp.layers.addShape();
    l.name = name;
    anc(l).setValue([0, 0]); pos(l).setValue([0, 0]);
    return l;
  }
  function newGroup(layer, name) {
    var root = layer.property("ADBE Root Vectors Group");
    root.addProperty("ADBE Vector Group").name = name;
    return root.numProperties;
  }
  function vec(layer, index) {
    return layer.property("ADBE Root Vectors Group").property(index).property("ADBE Vectors Group");
  }
  function addPath(layer, index, pts, ins, outs, closed) {
    var s = new Shape();
    s.vertices = pts; s.inTangents = ins; s.outTangents = outs; s.closed = closed;
    vec(layer, index).addProperty("ADBE Vector Shape - Group").property("ADBE Vector Shape").setValue(s);
  }
  function addFill(layer, index, color) {
    vec(layer, index).addProperty("ADBE Vector Graphic - Fill").property("ADBE Vector Fill Color").setValue(rgb(color).concat([1]));
  }
  function addStroke(layer, index, color, width) {
    var s = vec(layer, index).addProperty("ADBE Vector Graphic - Stroke");
    s.property("ADBE Vector Stroke Color").setValue(rgb(color).concat([1]));
    s.property("ADBE Vector Stroke Width").setValue(width);
    s.property("ADBE Vector Stroke Line Cap").setValue(2);
    s.property("ADBE Vector Stroke Line Join").setValue(2);
  }
  function zeros(n) { var a = [], i; for (i = 0; i < n; i++) a.push([0, 0]); return a; }
  function polygon(comp, name, pts, color) {
    var l = shapeLayer(comp, name), g = newGroup(l, name);
    addPath(l, g, pts, zeros(pts.length), zeros(pts.length), true);
    addFill(l, g, color);
    return l;
  }
  function rectangle(layer, name, x, y, w, h, radius, fill, stroke, width) {
    var g = newGroup(layer, name), r = vec(layer, g).addProperty("ADBE Vector Shape - Rect");
    r.property("ADBE Vector Rect Size").setValue([w, h]);
    r.property("ADBE Vector Rect Position").setValue([x + w / 2, y + h / 2]);
    r.property("ADBE Vector Rect Roundness").setValue(radius);
    if (fill) addFill(layer, g, fill);
    if (stroke) addStroke(layer, g, stroke, width);
  }
  // Torn outline around a rectangle, in comp coordinates
  function torn(x, y, w, h, seed) {
    if (!TORN) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]];
    var s = seed, p = [], a = 0;
    function r() { s = (s * 16807) % 2147483647; return s / 2147483647; }
    while (a < w) { p.push([x + a, y + r() * 14 + (r() > 0.85 ? 8 : 0)]); a += 14 + r() * 30; }
    a = 0; while (a < h) { p.push([x + w - r() * 7, y + a]); a += 40 + r() * 50; }
    a = w; while (a > 0) { p.push([x + a, y + h - r() * 14 - (r() > 0.85 ? 8 : 0)]); a -= 14 + r() * 30; }
    a = h; while (a > 0) { p.push([x + r() * 7, y + a]); a -= 40 + r() * 50; }
    return p;
  }
  function icon(comp, name, cx, cy, size, color, at) {
    var l = shapeLayer(comp, "Icon " + name), paths = ICONS[name], g = newGroup(l, name), k = size / 48, i, j, p, a, b, c, t;
    for (i = 0; i < paths.length; i++) {
      p = paths[i]; a = []; b = []; c = [];
      for (j = 0; j < p.v.length; j++) {
        a.push([(p.v[j][0] - 24) * k, (p.v[j][1] - 24) * k]);
        b.push([p.i[j][0] * k, p.i[j][1] * k]);
        c.push([p.o[j][0] * k, p.o[j][1] * k]);
      }
      addPath(l, g, a, b, c, p.c);
    }
    t = vec(l, g).addProperty("ADBE Vector Filter - Trim").property("ADBE Vector Trim End");
    keys(t, [[at + 0.1, 0], [at + 0.65, 100]], false);
    addStroke(l, g, color, 3 * k);
    pos(l).setValue([cx, cy]);
    return l;
  }
  // Text centred on cx, cy by its real ink. Shrinks to fit maxW and maxH, so no dot or tail is cut.
  function text(comp, name, str, font, size, color, cx, cy, maxW, maxH, fill) {
    var l = comp.layers.addText(str), src = l.property("ADBE Text Properties").property("ADBE Text Document"), d = src.value, b, s;
    l.name = name;
    d.resetCharStyle();
    d.font = font; d.fontSize = size; d.applyFill = true; d.fillColor = rgb(color);
    d.tracking = 0;
    d.applyStroke = false;
    d.justification = ParagraphJustification.CENTER_JUSTIFY;
    src.setValue(d);
    try { d = src.value; d.direction = arabic(str) ? ParagraphDirection.DIRECTION_RIGHT_TO_LEFT : ParagraphDirection.DIRECTION_LEFT_TO_RIGHT; src.setValue(d); } catch (e1) {}
    try { d = src.value; d.composerEngine = ComposerEngine.UNIVERSAL_TYPE_ENGINE; d.ligature = true; src.setValue(d); } catch (e3) {}
    try { if (src.value.font !== font || src.value.fontObject.isSubstitute) warn("Font not found: " + font + ". Install it, restart After Effects and run again."); } catch (e2) {}
    b = l.sourceRectAtTime(0, false);
    s = fill ? 100000 : 100;
    if (maxW) s = Math.min(s, 100 * maxW / b.width);
    if (maxH) s = Math.min(s, 100 * maxH / b.height);
    if (s !== 100) { d = src.value; d.fontSize = size * s / 100; src.setValue(d); b = l.sourceRectAtTime(0, false); }
    anc(l).setValue([b.left + b.width / 2, b.top + b.height / 2]);
    pos(l).setValue([cx, cy]);

    return l;
  }
  function effect(layer, matchName, values) {
    try {
      var fx = layer.property("ADBE Effect Parade").addProperty(matchName), i;
      for (i = 0; i < values.length; i++) fx.property(values[i][0]).setValue(values[i][1]);
    } catch (e) { warn("Effect skipped: " + matchName); }
  }
  // Soft shadow only, to lift bare lettering off the footage
  function lift(layer) {
    effect(layer, "ADBE Drop Shadow", [[1, rgb(DARK).concat([1])], [2, 200], [3, 180], [4, 8], [5, 45]]);
  }
  function live(layers, from, to) {
    var i;
    for (i = 0; i < layers.length; i++) { layers[i].inPoint = from; layers[i].outPoint = to; }
  }
  function attach(layers, parent) { var i; for (i = 0; i < layers.length; i++) layers[i].parent = parent; }
  function boil(prop, amount, seed) {
    try { prop.expression = "value + (Math.floor((time + " + seed + ") / 0.4) % 2 ? 1 : -1) * " + amount + ";"; } catch (e) {}
  }
  // Everything drops out of the bottom of frame at the end
  function fall(ctrl, dur, order) {
    var p = pos(ctrl), r = rot(ctrl), t = dur - 0.55 + order * 0.04, p0 = p.valueAtTime(t, true), r0 = r.valueAtTime(t, true);
    p.setValueAtTime(t, p0); p.setValueAtTime(t + 0.1, [p0[0], p0[1] + 130]); p.setValueAtTime(t + 0.38, [p0[0], p0[1] + 2700]); straight(p);
    r.setValueAtTime(t, r0); r.setValueAtTime(t + 0.38, r0 + (order % 2 ? 14 : -14));
  }

  // ---------- BUILDERS ----------
  function buildSlip(comp, e, i, seed) {
    var x = e.x, y = e.y + TOP, cx = x + e.w / 2, cy = y + e.h / 2, L = [], side = i % 2 ? 1 : -1, t = e.at, c, sh, face, edgePts, tx, tw;
    edgePts = torn(x - 9, y - 9, e.w + 18, e.h + 18, 41 + seed * 29 + i * 577);
    sh = polygon(comp, "Shadow " + (i + 1), edgePts, DARK); tr(sh, "ADBE Opacity").setValue(60);
    L.push(sh);
    L.push(polygon(comp, "Torn edge " + (i + 1), edgePts, EDGE));
    face = polygon(comp, "Paper " + (i + 1), torn(x, y, e.w, e.h, 77 + seed * 13 + i * 991), NAVY);
    effect(face, "ADBE Noise", [[1, 5]]);
    L.push(face);
    if (e.layout === "center") {
      L.push(text(comp, e.big, e.big, FONT_BIG, 200, CREAM, cx, cy, e.size, e.h - 64, true));
    } else if (e.layout === "card") {
      L.push(icon(comp, e.icon, cx, y + 96, 116, CYAN, t));
      L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, CREAM, cx, y + 222, e.w - 60, 0));
      if (e.small) L.push(text(comp, e.small, e.small, FONT_SMALL, 56, CYAN, cx, y + 326, e.w - 60, 0));
    } else {
      tx = x + e.w - 70 - e.h * 0.29;
      L.push(icon(comp, e.icon, tx, cy, e.h * 0.58, CYAN, t));
      tw = e.w - 70 - e.h * 0.58 - 100;
      tx = x + 60 + tw / 2;
      L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, CREAM, tx, e.small ? cy + 44 : cy, tw, 0));
      if (e.small) L.push(text(comp, e.small, e.small, FONT_SMALL, 58, CYAN, tx, cy - 92, tw, 0));
    }
    c = control(comp, "MOVE slip " + (i + 1), cx, cy);
    attach(L, c);
    // shadow starts far away and closes as the paper lands
    var s0 = pos(sh).value;
    keys(pos(sh), [[t, [s0[0] + 60, s0[1] + 94]], [t + 0.34, [s0[0] + 11, s0[1] + 14]]], true);
    keys(pos(c), [[t, [cx + side * 120, cy - 260]], [t + 0.34, [cx, cy]]], true);
    keys(rot(c), [[t, e.r + side * 16], [t + 0.34, e.r]], true);
    keys(scl(c), [[t, [140, 140]], [t + 0.34, [100, 100]]], true);
    boil(rot(c), 0.3, i * 0.2);
    L.push(c); live(L, t, comp.duration);
    fall(c, comp.duration, i);
  }

  function buildStamp(comp, e, i) {
    var x = e.x, y = e.y + TOP, cx = x + e.w / 2, cy = y + e.h / 2, t = e.at, L = [], sh, p, c;
    sh = shapeLayer(comp, "Stamp shadow"); rectangle(sh, "shadow", x + 8, y + 10, e.w, e.h, 26, DARK, null, 0);
    tr(sh, "ADBE Opacity").setValue(60);
    p = shapeLayer(comp, "Stamp");
    // first group added sits on top in a shape layer
    rectangle(p, "inner line", x + 15, y + 15, e.w - 30, e.h - 30, 16, null, DARK, 5);
    rectangle(p, "outer line", x + 3, y + 3, e.w - 6, e.h - 6, 24, null, DARK, 6);
    rectangle(p, "fill", x, y, e.w, e.h, 26, CYAN, null, 0);
    L.push(sh); L.push(p);
    L.push(text(comp, e.big, e.big, FONT_SMALL, e.size, DARK, cx, cy, e.w - 80, 0));
    c = control(comp, "MOVE stamp", cx, cy);
    attach(L, c);
    keys(scl(c), [[t, [250, 250]], [t + 0.07, [165, 165]], [t + 0.14, [115, 115]], [t + 0.2, [100, 100]]], false);
    keys(rot(c), [[t, e.r - 10], [t + 0.2, e.r]], false);
    L.push(c); live(L, t, comp.duration);
    fall(c, comp.duration, i);
  }

  // One word that pops in. x = centre of the word, y = baseline.
  function buildWord(comp, str, font, size, color, x, y, at, n) {
    var l, b, c;
    l = text(comp, str, str, font, size, color, 0, 0, 0, 0);
    b = l.sourceRectAtTime(0, false);
    anc(l).setValue([b.left + b.width / 2, 0]);
    pos(l).setValue([x, y]);
    lift(l);
    c = control(comp, "POP " + str, x, y - size * 0.3);
    attach([l], c);
    keys(scl(c), [[at, [50, 50]], [at + 0.2, [112, 112]], [at + 0.33, [100, 100]]], false);
    keys(rot(c), [[at, n % 2 ? 10 : -10], [at + 0.2, n % 2 ? -2 : 2], [at + 0.33, 0]], false);
    live([l, c], at, comp.duration);
    return c;
  }
  function inkOf(comp, str, size) {
    var l = text(comp, "measure", str, FONT_BIG, size, DARK, 0, 0, 0, 0), b = l.sourceRectAtTime(0, false);
    l.remove();
    return b;
  }
  // A line of words. Sized from its real ink, so any font fills the same space.
  function buildLine(comp, e, i) {
    var words = e.big.split(" "), w = [], total = 0, k, b = inkOf(comp, e.big, 200), f = Math.min(e.maxW / b.width, e.maxH / b.height), size = 200 * f, gap, x = e.right, y, c, list = [], q, rtl = arabic(e.big);
    for (k = 0; k < words.length; k++) { w.push(inkOf(comp, words[k], size).width); total += w[k]; }
    gap = Math.max((b.width * f - total) / Math.max(1, words.length - 1), 46);
    y = e.y + TOP - (b.top + b.height / 2) * f;
    for (q = 0; q < words.length; q++) {
      k = rtl ? q : words.length - 1 - q;
      list.push(buildWord(comp, words[k], FONT_BIG, size, e.color, x - w[k] / 2, y, e.words[k], k));
      x -= w[k] + gap;
    }
    c = control(comp, "MOVE line " + (i + 1), e.right, e.y + TOP);
    attach(list, c);
    rot(c).setValue(e.r);
    live([c], e.at, comp.duration);
    fall(c, comp.duration, i);
    boil(rot(c), 0.2, i * 0.2);
  }

  // SMOOTH-BEGIN (self-contained)
  // Replaces the paper motion with one soft glide per piece. Text, colours and resting places stay as they are.
  function smoothMotion(comp, layer, fps) {
    var end = comp.duration - 0.56, FADE = 0.45, i, j, l, c, p, s, r, t, rest, spin, size, word, kids, name, v;
    function get(x, n) { return x.property("ADBE Transform Group").property(n); }
    function clear(q) { while (q.numKeys) q.removeKey(1); }
    // Every move starts and lands at zero speed. out = how gently it leaves, inn = how gently it lands.
    function glide(q, list, out, inn) {
      var a, b, n = 1, e, o, z, type = q.propertyValueType, space = type === PropertyValueType.TwoD_SPATIAL || type === PropertyValueType.ThreeD_SPATIAL;
      clear(q);
      for (a = 0; a < list.length; a++) q.setValueAtTime(list[a][0], list[a][1]);
      if (type === PropertyValueType.TwoD) n = 2;
      if (type === PropertyValueType.ThreeD) n = 3;
      z = type === PropertyValueType.ThreeD_SPATIAL ? [0, 0, 0] : [0, 0];
      for (a = 1; a <= q.numKeys; a++) {
        e = []; o = [];
        for (b = 0; b < n; b++) { e.push(new KeyframeEase(0, inn)); o.push(new KeyframeEase(0, out)); }
        q.setTemporalEaseAtKey(a, e, o);
        if (space) { q.setSpatialAutoBezierAtKey(a, false); q.setSpatialContinuousAtKey(a, false); q.setSpatialTangentsAtKey(a, z, z); }
      }
    }
    comp.preserveNestedFrameRate = false; comp.frameRate = fps;
    for (i = 1; i <= comp.numLayers; i++) {
      c = comp.layer(i); name = c.name;
      word = name.indexOf("POP ") === 0;
      if (!word && !/^MOVE (slip|line|stamp)/.test(name)) continue;
      p = get(c, "ADBE Position"); s = get(c, "ADBE Scale"); r = get(c, "ADBE Rotate Z"); t = c.inPoint;
      r.expression = "";
      rest = p.valueAtTime(end, true); size = s.valueAtTime(end, true); spin = r.valueAtTime(end, true);
      clear(r); r.setValue(spin); clear(s); s.setValue(size); clear(p); p.setValue(rest);
      if (/^MOVE line/.test(name)) continue;  // its words glide in one by one
      v = word ? 70 : 150;
      glide(p, [[t, [rest[0], rest[1] + v]], [t + (word ? 0.6 : 0.8), rest]], 10, 85);
      if (!word) glide(s, [[t, [size[0] * 0.95, size[1] * 0.95]], [t + 0.8, size]], 10, 85);
      kids = [];
      for (j = 1; j <= comp.numLayers; j++) if (comp.layer(j).parent && comp.layer(j).parent.index === c.index) kids.push(comp.layer(j));
      for (j = 0; j < kids.length; j++) {
        l = kids[j]; p = get(l, "ADBE Position"); v = p.valueAtTime(end, true); clear(p); p.setValue(v);
        p = get(l, "ADBE Opacity"); v = p.valueAtTime(end, true);
        // The light edge and the shadow follow the paper, so they never show through it
        rest = /^(Torn edge|Shadow|Stamp shadow)/.test(l.name) ? 0.16 : 0;
        glide(p, [[t + rest, 0], [t + rest + (word ? 0.35 : 0.3), v]], 20, 60);
        if (l.name.indexOf("Icon ") === 0) smoothIcon(l, t, glide);
      }
    }
    // The whole graphic leaves together: one short fade, no fall and no shake
    p = get(layer, "ADBE Position"); v = p.valueAtTime(layer.inPoint, true); clear(p); p.setValue(v);
    t = Math.min(layer.outPoint, layer.startTime + comp.duration);
    p = get(layer, "ADBE Opacity"); clear(p);
    glide(p, [[t - FADE - 0.05, 100], [t - 0.05, 0]], 40, 40);
  }
  function smoothIcon(l, t, glide) {
    var g = l.property("ADBE Root Vectors Group").property(1).property("ADBE Vectors Group"), i;
    for (i = 1; i <= g.numProperties; i++) if (g.property(i).matchName === "ADBE Vector Filter - Trim") glide(g.property(i).property("ADBE Vector Trim End"), [[t + 0.25, 0], [t + 1.05, 100]], 30, 70);
  }
  // SMOOTH-END

  // ---------- RUN ----------
  app.beginUndoGroup("Cutroom paper graphics");
  var done = false, main;
  try {
    if (!app.project) app.newProject();
    var folder = app.project.items.addFolder(DATA.name), g, i, k, G, comp, e, layer, P, t0, cx, cy;
    main = app.project.items.addComp(DATA.name + " - graphics", DATA.w, DATA.h, 1, TOTAL, FPS);
    main.parentFolder = folder;
    for (g = 0; g < DATA.graphics.length; g++) {
      G = {name: DATA.graphics[g].name, start: DATA.graphics[g].start, dur: DATA.graphics[g].dur, items: arrange(DATA.graphics[g])};
      comp = app.project.items.addComp(G.name, W, H, 1, Math.round(G.dur * FPS) / FPS, FPS);
      comp.parentFolder = folder;
      for (i = 0; i < G.items.length; i++) {
        e = G.items[i];
        if (e.k === "slip") buildSlip(comp, e, i, g + 1);
        else if (e.k === "stamp") buildStamp(comp, e, i);
        else buildLine(comp, e, i);
      }
      if (STEP) { comp.frameRate = FPS / 2; comp.preserveNestedFrameRate = true; }
      layer = main.layers.add(comp);
      t0 = Math.round(G.start * FPS) / FPS;
      layer.startTime = t0;
      scl(layer).setValue([100 * FIT, 100 * FIT]);
      pos(layer).setValue([DATA.w / 2, DATA.h - H * FIT / 2]);
      cx = DATA.w / 2; cy = DATA.h - H * FIT / 2;
      // small shake when a stamp lands
      P = pos(layer);
      for (k = 0; k < G.items.length; k++) if (G.items[k].k === "stamp") {
        e = t0 + G.items[k].at + 0.2;
        keys(P, [[e - 0.04, [cx, cy]], [e, [cx + 12 * FIT, cy + 16 * FIT]], [e + 0.07, [cx - 8 * FIT, cy - 7 * FIT]], [e + 0.14, [cx, cy]]], false);
      }
      if (!STEP) smoothMotion(comp, layer, FPS);
    }
    main.openInViewer();
    done = true;
  } catch (err) {
    alert("Stopped at line " + err.line + ":\n" + err.toString() + "\n\nUse Edit > Undo and keep a copy of this message.");
  }
  app.endUndoGroup();
  if (done) alert("Done: " + DATA.graphics.length + " graphics in \"" + main.name + "\"." + (warnings.length ? "\n\nCheck:\n- " + warnings.join("\n- ") : ""));
})();
