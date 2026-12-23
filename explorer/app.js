// RINF Routing rules explorer. All content comes from data.js, built by scripts/explorer.py
// from the rules; text goes into the page with textContent only.
(function () {
  'use strict';
  var D = window.RULES_DATA;
  var LEVEL_ORDER = ['A', 'B', 'C', 'D', 'E'];
  var RESULT_WORDS = { pass: 'pass', fail: 'fail', unknown: 'unknown', not_checked: 'not checked', not_applicable: 'not applicable' };

  // ---- small helpers ----------------------------------------------------------------------
  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) for (var k in attrs) {
      if (k === 'text') el.textContent = attrs[k];
      else if (k === 'cls') el.className = attrs[k];
      else if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), attrs[k]);
      else el.setAttribute(k, attrs[k]);
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c == null || c === false) continue;
      if (Array.isArray(c)) c.forEach(function (x) { if (x) el.appendChild(typeof x === 'string' ? document.createTextNode(x) : x); });
      else el.appendChild(typeof c === 'string' ? document.createTextNode(c) : c);
    }
    return el;
  }
  // static, trusted SVG strings from this file only
  function svg(markup) { var t = document.createElement('template'); t.innerHTML = markup.trim(); return t.content.firstChild; }
  function worst(levels) { return levels.reduce(function (a, b) { return LEVEL_ORDER.indexOf(b) > LEVEL_ORDER.indexOf(a) ? b : a; }, 'A'); }
  function chip(level, na) { return h('span', { cls: 'chip ' + (na ? 'NA' : level), title: D.levels[level].short, text: level }); }

  // Turtle highlighting, token by token, as text nodes
  var TOKENS = /(<[^>\s]*>)|("(?:[^"\\]|\\.)*"(?:@[\w-]+|\^\^\S+)?)|(#[^\n]*)|(\b(?:PREFIX|a|true|false)\b|@prefix)|(-?\b\d+(?:\.\d+)?\b)|([A-Za-z][\w-]*:[\w-]*|\[\]|\burn:[^\s>]+)/g;
  function turtle(src) {
    var pre = h('pre'), last = 0, m;
    TOKENS.lastIndex = 0;
    while ((m = TOKENS.exec(src))) {
      if (m.index > last) pre.appendChild(document.createTextNode(src.slice(last, m.index)));
      var cls = m[1] ? 't-i' : m[2] ? 't-s' : m[3] ? 't-c' : m[4] ? 't-k' : m[5] ? 't-n' : 't-p';
      pre.appendChild(h('span', { cls: cls, text: m[0] }));
      last = TOKENS.lastIndex;
    }
    pre.appendChild(document.createTextNode(src.slice(last)));
    return pre;
  }
  function code(title, note, src, wide) {
    return h('div', { cls: 'code' + (wide ? ' wide' : '') }, h('h5', null, title, note ? h('span', { text: note }) : null), turtle(src));
  }
  function ruleByKey(key) { return D.rules.filter(function (r) { return r.key === key; })[0]; }

  // ---- icons --------------------------------------------------------------------------------
  var BODY = '<rect x="6" y="11" width="40" height="11" rx="2" fill="currentColor" opacity=".9"/><rect x="36" y="7" width="10" height="6" rx="1.5" fill="currentColor" opacity=".9"/><circle cx="14" cy="25" r="3" fill="currentColor"/><circle cx="22" cy="25" r="3" fill="currentColor"/><circle cx="32" cy="25" r="3" fill="currentColor"/><circle cx="40" cy="25" r="3" fill="currentColor"/>';
  var PANTO = '<path d="M22 11 L26 4 L20 1 M26 4 L32 1" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M16 1h20" stroke="#f5b700" stroke-width="1.6"/>';
  var SMOKE = '<circle cx="12" cy="6" r="2.4" fill="currentColor" opacity=".35"/><circle cx="8" cy="3" r="2" fill="currentColor" opacity=".25"/>';
  function wagon(hgt) { var y = 20 - hgt; return '<rect x="4" y="20" width="46" height="3" rx="1" fill="currentColor"/><rect x="8" y="' + y + '" width="38" height="' + hgt + '" rx="1.5" fill="currentColor" opacity=".55"/><circle cx="12" cy="26" r="2.6" fill="currentColor"/><circle cx="18" cy="26" r="2.6" fill="currentColor"/><circle cx="36" cy="26" r="2.6" fill="currentColor"/><circle cx="42" cy="26" r="2.6" fill="currentColor"/>'; }
  var ICONS = {
    diesel: BODY + SMOKE,
    ac25: BODY + PANTO,
    ac15: BODY + PANTO,
    electric: BODY + PANTO,
    bimode: BODY + PANTO + SMOKE,
    G1: wagon(8), GA: wagon(10), GB: wagon(13), GC: wagon(17), wagon: wagon(12),
    '450': '<rect x="2" y="12" width="26" height="8" rx="2" fill="currentColor" opacity=".7"/><path d="M2 25h50" stroke="currentColor" stroke-dasharray="2 3"/>',
    '740': '<rect x="2" y="12" width="50" height="8" rx="2" fill="currentColor" opacity=".7"/><path d="M2 25h50" stroke="currentColor" stroke-dasharray="2 3"/>',
    freight: wagon(12),
    passenger: '<rect x="4" y="8" width="46" height="14" rx="4" fill="currentColor" opacity=".7"/><rect x="9" y="11" width="6" height="5" rx="1" fill="var(--surface)"/><rect x="18" y="11" width="6" height="5" rx="1" fill="var(--surface)"/><rect x="27" y="11" width="6" height="5" rx="1" fill="var(--surface)"/><rect x="36" y="11" width="6" height="5" rx="1" fill="var(--surface)"/><circle cx="12" cy="25" r="2.6" fill="currentColor"/><circle cx="42" cy="25" r="2.6" fill="currentColor"/>'
  };
  function icon(name) { return svg('<svg width="54" height="30" viewBox="0 0 54 30" aria-hidden="true">' + (ICONS[name] || ICONS.wagon) + '</svg>'); }

  // ---- mode and theme -----------------------------------------------------------------------
  function setMode(mode) {
    document.body.classList.toggle('shacl', mode === 'shacl');
    document.querySelectorAll('.mode button').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.mode === mode)); });
    localStorage.setItem('mode', mode);
    var u = new URL(location.href);
    if (mode === 'shacl') u.searchParams.set('view', 'shacl'); else u.searchParams.delete('view');
    history.replaceState(null, '', u);
  }
  document.querySelectorAll('[data-mode]').forEach(function (b) { b.addEventListener('click', function () { setMode(b.dataset.mode); }); });
  setMode(new URL(location.href).searchParams.get('view') === 'shacl' ? 'shacl' : (localStorage.getItem('mode') || 'plain'));
  document.getElementById('theme').addEventListener('click', function () {
    var t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = t;
    localStorage.setItem('theme', t);
  });

  // ---- hero: the five levels ----------------------------------------------------------------
  var lv = document.getElementById('levels');
  LEVEL_ORDER.forEach(function (k) {
    lv.appendChild(h('div', { cls: 'lvl' }, chip(k), h('div', null, h('b', { text: D.levels[k].short }), h('span', { text: D.levels[k].help }))));
  });
  document.getElementById('rule-count').textContent = String(D.rules.length);
  document.getElementById('version').textContent = D.version ? 'v' + D.version : '';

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

  function findingsList(findings) {
    var ul = h('ul', { cls: 'findings' });
    findings.forEach(function (f) {
      ul.appendChild(h('li', null, chip(f.level), h('div', null,
        h('b', { text: f.label + ' ' }), h('span', { cls: 'res ' + f.result, text: RESULT_WORDS[f.result] }),
        h('p', { text: f.text }, f.site ? h('span', { cls: 'site-note', text: 'Explanation' }) : null),
        h('div', { cls: 'tech' }, h('a', { href: '#rule-' + f.rule, text: 'rule:' + f.rule + ' in the catalogue' })))));
    });
    return ul;
  }

  // ---- one rule at a time -------------------------------------------------------------------
  var mIndex = 0, mSel = null;
  var tabs = document.getElementById('matrix-tabs');
  D.matrices.forEach(function (m, i) {
    tabs.appendChild(h('button', { type: 'button', role: 'tab', 'aria-selected': String(i === 0), text: m.title, onclick: function () { mIndex = i; mSel = null; renderMatrix(); } }));
  });
  function renderMatrix() {
    var m = D.matrices[mIndex];
    tabs.querySelectorAll('button').forEach(function (b, i) { b.setAttribute('aria-selected', String(i === mIndex)); });
    document.getElementById('matrix-intro').textContent = m.intro;
    var thead = h('tr', null, h('th', { text: '' }), m.tracks.map(function (t) { return h('th', { scope: 'col', text: t.name }); }));
    var body = h('tbody');
    m.trains.forEach(function (row, ri) {
      var tr = h('tr', null, h('th', { cls: 'row', scope: 'row' }, h('span', null, icon(row.icon), row.name)));
      m.tracks.forEach(function (t, ci) {
        var f = row.tracks[t.id].findings[0], na = f.result === 'not_applicable';
        var b = h('button', { type: 'button', cls: 'cell-' + f.level + (mSel && mSel[0] === ri && mSel[1] === ci ? ' sel' : ''), 'aria-label': row.name + ' on ' + t.name + ': ' + RESULT_WORDS[f.result] },
          h('b', { text: f.level }), h('span', { text: na ? 'Compatible: rule not needed' : D.levels[f.level].short }));
        b.addEventListener('click', function () { mSel = [ri, ci]; renderMatrix(); document.getElementById('cell-detail').scrollIntoView({ behavior: 'smooth', block: 'nearest' }); });
        tr.appendChild(h('td', null, b));
      });
      body.appendChild(tr);
    });
    var box = document.getElementById('matrix');
    box.replaceChildren(h('table', null, h('thead', null, thead), body));
    renderCell(m);
  }
  function renderCell(m) {
    var box = document.getElementById('cell-detail');
    box.replaceChildren();
    var rule = ruleByKey(m.key);
    if (!mSel) {
      box.appendChild(h('p', { cls: 'muted', text: 'Click a cell to read the finding.' }));
      box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' }, code('The rule', 'rules.ttl', rule.turtle, true))));
      return;
    }
    var row = m.trains[mSel[0]], col = m.tracks[mSel[1]], t = row.tracks[col.id];
    box.appendChild(h('h3', null, chip(t.level), row.name + ' on ' + col.name));
    box.appendChild(findingsList(t.findings));
    box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' },
      code('The rule', 'rules.ttl', rule.turtle, true),
      code('Track', 'RINF data, made up', col.turtle),
      code('Train profile', 'what the planner writes', row.profile),
      code('SHACL shape', 'compiled by TripleTrail for this train', row.shapes, true),
      code('SHACL report', 'TripleTrail\u2019s validator on every track of the table', row.report, true))));
  }
  renderMatrix();

  // ---- catalogue ----------------------------------------------------------------------------
  var CLS = { E: 'Technical blocker', D: 'Technical, can be waived', C: 'Operational' };
  var clsPick = 'all';
  var filt = document.getElementById('cls-filter');
  [['all', 'All']].concat(Object.keys(CLS).map(function (k) { return [k, CLS[k]]; })).forEach(function (p) {
    filt.appendChild(h('button', { type: 'button', 'aria-selected': String(p[0] === 'all'), text: p[1], onclick: function () { clsPick = p[0]; renderCatalogue(); } }));
  });
  var q = document.getElementById('q');
  q.addEventListener('input', renderCatalogue);
  function renderCatalogue() {
    filt.querySelectorAll('button').forEach(function (b, i) { b.setAttribute('aria-selected', String(i === ['all', 'E', 'D', 'C'].indexOf(clsPick))); });
    var term = q.value.trim().toLowerCase();
    var box = document.getElementById('catalogue');
    box.replaceChildren();
    var groups = [];
    D.rules.forEach(function (r) {
      if (clsPick !== 'all' && r.level !== clsPick) return;
      if (term && (r.label + ' ' + r.key + ' ' + r.comment + ' ' + r.group).toLowerCase().indexOf(term) < 0) return;
      var g = groups.filter(function (x) { return x.name === r.group; })[0];
      if (!g) groups.push(g = { name: r.group, rules: [] });
      g.rules.push(r);
    });
    if (!groups.length) box.appendChild(h('p', { cls: 'muted', text: 'No rule matches.' }));
    groups.forEach(function (g) {
      box.appendChild(h('h3', { cls: 'group-title', text: g.name }));
      var grid = h('div', { cls: 'rules' });
      g.rules.forEach(function (r) { grid.appendChild(ruleCard(r)); });
      box.appendChild(grid);
    });
  }
  function ruleCard(r) {
    var cases = h('ul', { cls: 'cases' });
    r.cases.forEach(function (c) {
      cases.appendChild(h('li', null,
        h('span', null, h('span', { cls: 'res ' + c.expect, text: RESULT_WORDS[c.expect] }), ' ', c.why),
        h('div', { cls: 'tech' }, h('div', { cls: 'code' }, h('h5', null, 'Track and train'), turtle(c.track + '\n# train: ' + c.train)))));
    });
    return h('article', { cls: 'card rule', id: 'rule-' + r.key },
      h('header', null, h('div', null, h('h3', { text: r.label }), h('code', { cls: 'key', text: 'rule:' + r.key })), h('span', { cls: 'cls ' + r.level, text: CLS[r.level] })),
      h('p', { text: r.comment }),
      h('div', { cls: 'tags' }, h('span', { text: 'set by ' + r.scope }), r.mitigations.map(function (m) { return h('span', { text: m }); })),
      h('details', null, h('summary', { text: 'What it says, and ' + r.cases.length + ' examples' }),
        h('p', { cls: 'msg', text: r.message }),
        r.missing ? h('p', { cls: 'msg', text: r.missing }) : null,
        h('div', { cls: 'tech' }, code('rules.ttl', r.constraint, r.turtle)),
        cases));
  }
  renderCatalogue();

  // open a rule linked as #rule-key
  function openTarget() {
    var el = location.hash && document.getElementById(location.hash.slice(1));
    if (el && el.classList.contains('rule')) { var d = el.querySelector('details'); if (d) d.open = true; }
  }
  window.addEventListener('hashchange', openTarget);

  renderDemo();
  openTarget();
})();
