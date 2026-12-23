// The home page: build a train and see where it can go.
(function () {
  'use strict';
  var D = Site.data, LEVEL_ORDER = Site.LEVEL_ORDER, h = Site.h, worst = Site.worst, chip = Site.chip, code = Site.code, icon = Site.icon, findingsList = Site.findingsList;

  // ---- hero: the five levels ----------------------------------------------------------------
  var lv = document.getElementById('levels');
  LEVEL_ORDER.forEach(function (k) {
    lv.appendChild(h('div', { cls: 'lvl' }, chip(k), h('div', null, h('b', { text: D.levels[k].short }), h('span', { text: D.levels[k].help }))));
  });

  // ---- try a train --------------------------------------------------------------------------
  var demo = D.demo;
  var pick = { traction: 'diesel', gauging: 'GA', length: '740', service: 'freight' };
  var selSeg = null;
  var LEGENDS = { traction: 'Locomotive', gauging: 'Wagons and load', length: 'Train length', service: 'Service' };
  var builder = document.getElementById('builder');
  demo.order.forEach(function (name) {
    var two = name === 'length' || name === 'service';
    var fs = h('fieldset', null, h('legend', { text: LEGENDS[name] }));
    var opts = h('div', { cls: 'opts' + (two ? ' two' : '') });
    demo.choices[name].forEach(function (c) {
      var input = h('input', { type: 'radio', name: name, value: c.id });
      if (pick[name] === c.id) input.checked = true;
      input.addEventListener('change', function () { pick[name] = c.id; renderDemo(); });
      opts.appendChild(h('label', { cls: 'opt' }, input, icon(c.id), h('span', null, h('b', { text: c.label }), h('small', { text: c.help }))));
    });
    fs.appendChild(opts);
    builder.appendChild(fs);
  });

  var GEOM = {
    S1: { d: 'M40 150 L210 150', lx: 125, ly: 118 },
    S2: { d: 'M210 150 C 280 30, 500 30, 570 150', lx: 390, ly: 28 },
    S3: { d: 'M210 150 C 250 250, 320 262, 400 258', lx: 300, ly: 285 },
    S4: { d: 'M400 258 C 480 256, 545 240, 570 150', lx: 505, ly: 285 },
    S5: { d: 'M570 150 L720 150', lx: 650, ly: 118 }
  };
  var LINE = { A: 'var(--lA-line)', B: 'var(--lB-line)', C: 'var(--lC-line)', D: 'var(--lD-line)', E: 'var(--lE-line)' };
  var NS = 'http://www.w3.org/2000/svg';
  function s(tag, attrs, text) { var el = document.createElementNS(NS, tag); for (var k in attrs) el.setAttribute(k, attrs[k]); if (text) el.textContent = text; return el; }

  function combo() { return demo.combos[[pick.traction, pick.gauging, pick.length, pick.service].join('|')]; }

  function renderDemo() {
    var c = combo();
    var map = document.getElementById('map');
    map.replaceChildren();
    var root = s('svg', { viewBox: '0 0 760 300', role: 'group', 'aria-label': 'Track map: click a track for its findings' });
    demo.segments.forEach(function (seg) {
      var g = GEOM[seg.short], level = c.tracks[seg.id].level;
      var grp = s('g', { 'class': 'seg' + (selSeg === seg.id ? ' sel' : ''), tabindex: '0', role: 'button', 'aria-label': seg.name + ': ' + D.levels[level].short });
      grp.appendChild(s('path', { 'class': 'hit', d: g.d }));
      grp.appendChild(s('path', { 'class': 'line', d: g.d, stroke: LINE[level] }));
      grp.appendChild(s('text', { x: g.lx, y: g.ly, 'text-anchor': 'middle' }, seg.name + ' · ' + level));
      grp.appendChild(s('text', { x: g.lx, y: g.ly + 15, 'text-anchor': 'middle', 'class': 'small' }, seg.facts));
      function choose() { selSeg = seg.id; renderDemo(); }
      grp.addEventListener('click', choose);
      grp.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); } });
      root.appendChild(grp);
    });
    [[40, 150, 'Harbour', 'end'], [210, 150, '', ''], [400, 258, '', ''], [570, 150, '', ''], [720, 150, 'Terminal', 'start']].forEach(function (n) {
      root.appendChild(s('circle', { cx: n[0], cy: n[1], r: n[2] ? 9 : 6, 'class': 'node' }));
      if (n[2]) root.appendChild(s('text', { x: n[3] === 'end' ? n[0] : n[0], y: n[1] + 30, 'text-anchor': 'middle' }, n[2]));
    });
    map.appendChild(root);

    // the routes
    var routes = document.getElementById('routes');
    routes.replaceChildren();
    var best = null;
    demo.routes.forEach(function (r) {
      var levels = r.segments.map(function (id) { return c.tracks[id].level; });
      var level = worst(levels);
      var km = r.segments.reduce(function (a, id) { return a + demo.segments.filter(function (x) { return x.id === id; })[0].km; }, 0);
      var issues = [];
      r.segments.forEach(function (id) {
        c.tracks[id].findings.forEach(function (f) { if (f.level !== 'A') issues.push(f); });
      });
      if (!best || LEVEL_ORDER.indexOf(level) < LEVEL_ORDER.indexOf(best.level)) best = { route: r, level: level };
      var summary = level === 'A' ? 'Every rule passes or does not concern this train.'
        : issues.length === 1 ? issues[0].text : issues.length + ' findings, the worst: ' + issues.filter(function (f) { return f.level === level; })[0].text;
      routes.appendChild(h('div', { cls: 'route ' + level }, h('h4', null, chip(level), r.name + ' · ' + km + ' km'), h('p', { cls: 'muted', text: D.levels[level].short + '. ' + summary })));
    });

    // what ViaFerra would do next
    var nudge = document.getElementById('nudge');
    nudge.replaceChildren();
    var tip = null;
    if (best.level === 'E') tip = 'Neither route takes this train to the terminal. ViaFerra proposes a handover: a diesel locomotive for the last tracks, a bi-mode locomotive, or a transloading terminal on the way.';
    else if (best.level === 'D') tip = 'The train is too large for the shortest route. ViaFerra compares the detour with an exceptional transport request, and prepares the request pack.';
    else if (best.level === 'C') tip = 'The train is too long for the mountain line. ViaFerra shows the detour, a shorter train, or the special permission to ask for.';
    else if (best.level === 'B' && best.route.id !== 'short') tip = 'The shortest route does not fit, and the detour lacks a gauging profile in RINF. ViaFerra says which data is missing, so you know whom to ask.';
    if (tip) nudge.appendChild(h('p', { cls: 'nudge' }, h('span', null, h('strong', { text: 'Next step in ViaFerra: ' }), tip + ' ', h('a', { href: 'https://app.viaferra.eu', rel: 'noopener', text: 'Try it on the real network' }))));

    renderSegDetail(c);
  }

  function renderSegDetail(c) {
    var box = document.getElementById('seg-detail');
    box.replaceChildren();
    var seg = demo.segments.filter(function (x) { return x.id === selSeg; })[0];
    if (!seg) {
      box.appendChild(h('p', { cls: 'muted', text: 'Click a track on the map to see each rule\u2019s finding for it.' }));
      box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' },
        code('Train profile', 'what the planner writes for this train', c.profile),
        code('SHACL shapes', 'compiled by TripleTrail for this train', c.shapes),
        code('How the shapes were made', 'SPARQL to TripleTrail, once per rule', D.compileQuery, true))));
      return;
    }
    var t = c.tracks[seg.id];
    box.appendChild(h('h3', null, chip(t.level), seg.name, h('span', { cls: 'muted', style: 'font-weight:400;font-size:.95rem', text: D.levels[t.level].short })));
    box.appendChild(findingsList(t.findings));
    box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' },
      code('Track', 'RINF data, made up', seg.turtle),
      code('Train profile', 'what the planner writes for this train', c.profile),
      code('SHACL shapes', 'compiled by TripleTrail for this train, one node shape per rule', c.shapes, true),
      code('SHACL report', 'TripleTrail\u2019s validator on the five tracks', c.report, true),
      code('How the shapes were made', 'SPARQL to TripleTrail, once per rule', D.compileQuery, true))));
  }

  renderDemo();
})();
