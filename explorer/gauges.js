// Compare loading gauges: two outlines over each other. Every number comes from scripts/gauges.py.
(function () {
  'use strict';
  var D = Site.data, h = Site.h, NS = 'http://www.w3.org/2000/svg';
  var $ = function (id) { return document.getElementById(id); };
  var byId = Object.create(null), byLabel = Object.create(null);
  D.gauges.forEach(function (g) { byId[g.id] = g; byLabel[g.label] = g.id; });

  var q = new URL(location.href).searchParams;
  var state = {
    v: byLabel[q.get('vehicle')] || byLabel.GB,
    t: byLabel[q.get('track')] || byLabel.EBV2,
    r: D.radii.indexOf(Number(q.get('curve'))) > 0 ? Number(q.get('curve')) : 0,
    zoom: false
  };

  function s(tag, attrs, text) {
    var el = document.createElementNS(NS, tag);
    for (var k in attrs) el.setAttribute(k, attrs[k]);
    if (text != null) el.textContent = text;
    return el;
  }
  function mm(x) { return Math.abs(Math.round(x)).toLocaleString('en') + ' mm'; }
  function curve(r) { return r === 0 ? 'on straight track' : 'in a curve of ' + r + ' m'; }
  // one gauge on itself has no entry
  function pair() { return state.v === state.t ? null : D.pairs[state.v][state.t]; }
  function radii() { return D.radii.filter(function (r) { return byId[state.v].outline[r] && byId[state.t].outline[r]; }); }
  function kinematic(id) { return byId[id].method === 'kinematic'; }
  function fitsAll(p) { return Object.keys(p.by).every(function (r) { return p.by[r].fits; }); }
  // the tightest track: the least room, or the first radius where the vehicle is too high
  function worst(p) {
    return Object.keys(p.by).reduce(function (a, r) { return a === null || p.by[r].room < p.by[a].room ? r : a; }, null);
  }

  // ---- the controls ---------------------------------------------------------------------------
  function options(select) {
    var groups = {};
    D.gauges.forEach(function (g) { (groups[g.track] = groups[g.track] || []).push(g); });
    Object.keys(groups).sort(function (a, b) { return (b === '1435') - (a === '1435') || a - b; }).forEach(function (track) {
      var box = h('optgroup', { label: 'Track gauge ' + track + ' mm' });
      groups[track].sort(function (a, b) { return a.label.localeCompare(b.label, 'en', { numeric: true }); })
        .forEach(function (g) { box.appendChild(h('option', { value: g.id, text: g.label })); });
      select.appendChild(box);
    });
  }
  options($('vehicle')); options($('track'));
  $('vehicle').addEventListener('change', function () { state.v = this.value; render(); });
  $('track').addEventListener('change', function () { state.t = this.value; render(); });
  $('swap').addEventListener('click', function () { var v = state.v; state.v = state.t; state.t = v; render(); });
  D.radii.forEach(function (r) {
    $('radius').appendChild(h('button', { type: 'button', 'data-r': r, text: r === 0 ? 'Straight' : r.toLocaleString('en') + ' m', onclick: function () { state.r = r; render(); } }));
  });
  [['Whole', false], ['Tightest place', true]].forEach(function (z) {
    $('zoom').appendChild(h('button', { type: 'button', text: z[0], onclick: function () { state.zoom = z[1]; render(); } }));
  });

  // ---- the drawing ----------------------------------------------------------------------------
  // The inside of the curve is on the left. y grows downwards, so a height is drawn at -height.
  function path(g, r) {
    var rows = g.outline[r];
    var left = rows.map(function (p) { return [-p[1], -p[0]]; }), right = rows.map(function (p) { return [p[2], -p[0]]; }).reverse();
    return 'M' + left.concat(right).map(function (p) { return p.join(' '); }).join('L') + 'Z';
  }
  function draw() {
    var v = byId[state.v], t = byId[state.t], r = state.r, p = pair(), box, close = state.zoom && p;
    var top = Math.max(v.outline[r][v.outline[r].length - 1][0], t.outline[r][t.outline[r].length - 1][0]);
    if (close) {
      var f = p.by[r], out = f.side === 'outside', edge = 0;
      if (f.roof < 0 && f.room > -0.5) { edge = 0; box = [-900, -top - 300, 1800, 1500]; }
      else {
        v.outline[r].forEach(function (row, i, all) {
          var n = all[i + 1];
          if (n && row[0] <= f.at && f.at <= n[0] && n[0] > row[0]) edge = row[1] + (n[1] - row[1]) * (f.at - row[0]) / (n[0] - row[0]);
        });
        box = [(out ? edge : -edge) - 300, -f.at - 250, 600, 500];
      }
    } else {
      var half = Math.max.apply(null, v.outline[r].concat(t.outline[r]).map(function (x) { return Math.max(x[1], x[2]); })) + 750;
      box = [-half, -top - 250, 2 * half, top + 500];
    }
    var px = box[2] / 560; // a screen pixel, more or less, in mm
    var svg = s('svg', { viewBox: box.join(' '), role: 'img', 'aria-label': 'Outline of ' + v.label + ' over ' + t.label + ', ' + curve(r) });
    svg.appendChild(s('path', { d: path(v, r), 'class': 'g-out' }));
    svg.appendChild(s('path', { d: path(t, r), 'class': 'g-room' }));
    // heights, every metre (every 100 mm close up)
    var step = close ? 100 : 1000, x0 = box[0], x1 = box[0] + box[2];
    for (var y = Math.ceil(-(box[1] + box[3]) / step) * step; y <= -box[1]; y += step) {
      if (y < 0) continue;
      svg.appendChild(s('line', { x1: x0, x2: x1, y1: -y, y2: -y, 'class': y === 0 ? 'g-rail' : 'g-grid', 'stroke-width': px }));
      svg.appendChild(s('text', { x: x0 + 6 * px, y: -y - 4 * px, 'font-size': 12 * px }, y === 0 ? 'rail' : y.toLocaleString('en') + ' mm'));
    }
    svg.appendChild(s('line', { x1: 0, x2: 0, y1: box[1], y2: box[1] + box[3], 'class': 'g-axis', 'stroke-width': px, 'stroke-dasharray': [14 * px, 4 * px, 3 * px, 4 * px] }));
    svg.appendChild(s('path', { d: path(t, r), 'class': 'g-t', 'stroke-width': 3 * px }));
    svg.appendChild(s('path', { d: path(v, r), 'class': 'g-v', 'stroke-width': 2 * px, 'stroke-dasharray': [9 * px, 5 * px] }));
    if (r && !close) {
      svg.appendChild(s('text', { x: box[0] / 2, y: -top - 120, 'text-anchor': 'middle', 'font-size': 13 * px }, 'inside of the curve'));
      svg.appendChild(s('text', { x: -box[0] / 2, y: -top - 120, 'text-anchor': 'middle', 'font-size': 13 * px }, 'outside'));
    }
    $('drawing').replaceChildren(svg);
    $('legend-v').textContent = 'Vehicle: ' + v.label;
    $('legend-t').textContent = 'Track: ' + t.label;
  }

  // ---- the verdict ----------------------------------------------------------------------------
  function here(f, v, t, r) {
    var side = f.side ? ' on the ' + f.side + ' of the curve' : '', parts = [];
    if (f.roof < 0) parts.push('its roof is ' + mm(f.roof) + ' too high');
    if (f.room <= -0.5) parts.push('it sticks out ' + mm(f.room) + ' at ' + mm(f.at) + ' above the rail' + side);
    if (parts.length) return v.label + ' does not stay inside ' + t.label + ' ' + curve(r) + ': ' + parts.join(', and ') + '.';
    return v.label + ' stays inside ' + t.label + ' ' + curve(r) + '. The least room at the sides is ' + mm(f.room) + ', at ' + mm(f.at) + ' above the rail.';
  }
  function source(name, src) {
    return h('li', null, name + ': ', h('a', { href: src.url, rel: 'noopener', text: src.name }), '. ' + src.where + '.');
  }
  function verdict() {
    var v = byId[state.v], t = byId[state.t], p = pair(), box = $('verdict'), list = h('ul', { cls: 'findings' });
    box.replaceChildren(h('h2', { text: v.label + ' on ' + t.label }));
    function row(ok, title, text) {
      list.appendChild(h('li', null, h('span', { cls: 'chip ' + (ok === null ? 'NA' : ok ? 'A' : 'E'), 'aria-hidden': 'true', text: ok === null ? '?' : ok ? '✓' : '✗' }), h('div', null, h('b', { text: title }), h('p', { text: text }))));
    }
    if (!p) row(true, 'The same gauge', 'A vehicle fits the gauge it is built to.');
    else {
      var same = v.method === t.method && v.method === 'kinematic', w = worst(p), all = fitsAll(p);
      row(same ? p.by[state.r].fits : null, 'This drawing', here(p.by[state.r], v, t, state.r));
      var r = Number(w);
      if (p.by[w].room < p.by[state.r].room - 0.5) row(same ? p.by[w].fits : null, 'The tightest track', here(p.by[w], v, t, r));
      row(p.rule, 'The rule', p.rule ? 'A vehicle built to ' + v.label + ' passes on a track that lists ' + t.label + '.' : 'A vehicle built to ' + v.label + ' does not pass on a track that lists only ' + t.label + '.');
      var say = null;
      if (!same) say = 'These two can’t be compared by outline alone. ' + [v, t].filter(function (g) { return g.method !== 'kinematic'; }).map(function (g) { return g.label + ': ' + D.methods[g.method].charAt(0).toLowerCase() + D.methods[g.method].slice(1) + '.'; }).join(' ');
      else if (p.rule && !all) say = 'The rule and the outlines differ. ' + p.reason;
      else if (!p.rule && all) say = 'The outline fits, but the rule does not say so.' + (v.track === t.track ? ' The sources may not state it, or nobody has looked at it yet.' : ' They are for different track gauges.');
      if (say) box.appendChild(h('p', { cls: 'gauge-note', text: say }));
    }
    box.appendChild(list);
    var src = h('ul', { cls: 'sources' });
    [v, t].filter(function (g, i) { return !i || g !== v; }).forEach(function (g) {
      src.appendChild(source(g.label, g.source));
      if (g.curves) src.appendChild(source(g.label + ' in curves', g.curves));
      if (g.note) src.appendChild(h('li', { text: g.label + ': ' + g.note }));
    });
    box.appendChild(h('h3', { text: 'Sources' }));
    box.appendChild(src);
  }

  // ---- the numbers ----------------------------------------------------------------------------
  // the half widths at a height, just below and just above it
  function at(g, r, y) {
    var rows = g.outline[r], below = null, above = null;
    for (var i = 0; i + 1 < rows.length; i++) {
      var a = rows[i], b = rows[i + 1];
      if (a[0] === b[0] || y < a[0] || y > b[0]) continue;
      var k = (y - a[0]) / (b[0] - a[0]), w = [a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
      if (y > a[0]) below = w;
      if (y < b[0]) above = w;
    }
    return [below || above, above || below];
  }
  function widths() {
    var v = byId[state.v], t = byId[state.t], r = state.r, sides = r ? [0, 1] : [0], names = r ? [' inside', ' outside'] : [''];
    var heights = v.outline[r].concat(t.outline[r]).map(function (x) { return x[0]; }).filter(function (x, i, all) { return all.indexOf(x) === i; }).sort(function (a, b) { return b - a; });
    var head = h('tr', null, h('th', { scope: 'col', text: 'Height (mm)' }), sides.map(function (i) { return [v.label + names[i], t.label + names[i], 'Room' + names[i]]; }).reduce(function (a, b) { return a.concat(b); }, []).map(function (x) { return h('th', { scope: 'col', text: x }); }));
    var body = h('tbody');
    heights.forEach(function (y) {
      var a = at(v, r, y), b = at(t, r, y), step = function (x) { return x[0] && (x[0][0] !== x[1][0]); };
      (step(a) || step(b) ? [1, 0] : [0]).forEach(function (part, i, parts) {
        var tr = h('tr', null, h('th', { scope: 'row', text: y.toLocaleString('en') + (parts.length > 1 ? (part ? ', just above' : ', just below') : '') }));
        sides.forEach(function (side) {
          var x = a[part] && a[part][side], z = b[part] && b[part][side], both = x != null && z != null;
          [x, z].forEach(function (n) { tr.appendChild(h('td', { text: n == null ? '-' : Math.round(n).toLocaleString('en') })); });
          tr.appendChild(h('td', { cls: both && z - x <= -0.5 || x != null && z == null ? 'short' : '', text: both ? String(Math.round(z - x) || 0) : x != null ? 'above the track’s gauge' : '-' }));
        });
        body.appendChild(tr);
      });
    });
    $('widths').replaceChildren(h('p', { cls: 'muted', text: 'Half widths from the centre line, ' + curve(r) + ', in mm.' }), h('table', { cls: 'widths' }, h('thead', null, head), body));
  }

  // ---- all pairs ------------------------------------------------------------------------------
  var KINDS = {
    both: ['✓', 'The outline fits and the rule says so'],
    none: ['·', 'The outline does not fit, and the rule says so'],
    rule: ['!', 'The rule says it fits, the outline does not'],
    outline: ['+', 'The outline fits, the rule does not say so'],
    other: ['○', 'The outline fits, but the two are for different track gauges and the rule does not link them']
  };
  function grid() {
    var list = D.gauges.filter(function (g) { return kinematic(g.id); }), legend = $('grid-legend');
    Object.keys(KINDS).forEach(function (k) { legend.appendChild(h('li', null, h('i', { cls: 'k k-' + k, text: KINDS[k][0] }), KINDS[k][1])); });
    var body = h('tbody');
    list.forEach(function (v) {
      var tr = h('tr', null, h('th', { scope: 'row', text: v.label }));
      list.forEach(function (t) {
        if (v === t) { tr.appendChild(h('td')); return; }
        var p = D.pairs[v.id][t.id], all = fitsAll(p), kind = p.rule ? (all ? 'both' : 'rule') : all ? (v.track === t.track ? 'outline' : 'other') : 'none', say = v.label + ' on ' + t.label + ': ' + KINDS[kind][1];
        tr.appendChild(h('td', null, h('button', { type: 'button', cls: 'k k-' + kind, title: say, 'aria-label': say, text: KINDS[kind][0], 'data-pair': v.id + '>' + t.id, onclick: function () {
          state.v = v.id; state.t = t.id; state.r = Number(worst(p)); render(); $('compare').scrollIntoView({ behavior: 'smooth' });
        } })));
      });
      body.appendChild(tr);
    });
    $('grid').appendChild(h('table', null, h('thead', null, h('tr', null, h('th', { text: 'Vehicle ↓ track →' }), list.map(function (t) { return h('th', { scope: 'col', text: t.label }); }))), body));
  }

  function render() {
    var ok = radii();
    if (ok.indexOf(state.r) < 0) state.r = ok[ok.length - 1];
    $('vehicle').value = state.v; $('track').value = state.t;
    $('radius').querySelectorAll('button').forEach(function (b) {
      var r = Number(b.dataset.r);
      b.setAttribute('aria-pressed', String(r === state.r));
      b.disabled = ok.indexOf(r) < 0;
    });
    $('zoom').querySelectorAll('button').forEach(function (b, i) { b.setAttribute('aria-pressed', String(state.zoom === (i === 1))); });
    document.querySelectorAll('#grid button').forEach(function (b) { b.classList.toggle('sel', b.dataset.pair === state.v + '>' + state.t); });
    var u = new URL(location.href);
    u.searchParams.set('vehicle', byId[state.v].label); u.searchParams.set('track', byId[state.t].label);
    if (state.r) u.searchParams.set('curve', state.r); else u.searchParams.delete('curve');
    history.replaceState(null, '', u);
    draw(); verdict(); widths();
  }

  D.missing.forEach(function (m) { $('missing').appendChild(h('div', null, h('dt', { text: m.reason }), h('dd', { text: m.gauges.join(', ') }))); });
  $('turtle').appendChild(Site.code('The rule', 'rules.ttl', D.turtle, true));
  grid();
  render();
})();
