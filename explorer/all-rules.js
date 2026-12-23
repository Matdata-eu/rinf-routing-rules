// All rules: an overview, and per rule (#key) its table of trains against tracks and its special cases.
(function () {
  'use strict';
  var h = Site.h, code = Site.code, R = Site.data.rules;
  var side = document.getElementById('side'), pick = document.getElementById('pick'), list = document.getElementById('list');
  var search = document.getElementById('q'), box = document.getElementById('rule');
  var WORDS = { A: 'Compatible', B: 'Data missing', C: 'Operational limit', D: 'Exceptional transport', E: 'Not compatible' };
  var IF_FAILS = {
    E: 'A failure is a hard stop: the train cannot use the track.',
    D: 'The infrastructure manager can waive a failure, as an exceptional transport.',
    C: 'The train fits the track, but has to run differently: shorter, slower, or with a permission.'
  };
  var TITLE = document.title;
  var state = { q: '', level: '', sel: null, all: false, more: false };

  function current() { return R.filter(function (r) { return r.key === location.hash.slice(1); })[0]; }
  function neverFails(r) { return r.cells && !r.cells.some(function (row) { return row.some(function (c) { return c.r === 'fail'; }); }); }
  function word(c) { return c.r === 'not_applicable' ? 'Compatible, rule not needed' : c.c ? 'Needs a check' : WORDS[c.l]; }
  function pill(level, text) { return h('span', { cls: 'pill cell-' + level, text: text }); }
  function failPill(r, before) {
    if (neverFails(r)) return pill('B', 'Never fails, may ask for a check');
    return pill(r.level, before ? 'If it fails: ' + WORDS[r.level].toLowerCase() : WORDS[r.level]);
  }
  function haystack(r) {
    if (!r.hay) {
      var words = [r.label, r.key, r.comment, r.group];
      (r.trains || []).concat(r.tracks || []).forEach(function (x) { words.push(x.n); });
      r.cases.forEach(function (c) { words = words.concat(c.train, c.track, c.why); });
      r.hay = words.join(' ').toLowerCase();
    }
    return r.hay;
  }
  function found() {
    var terms = state.q.toLowerCase().split(/\s+/);
    return R.filter(function (r) { return terms.every(function (t) { return haystack(r).indexOf(t) >= 0; }); });
  }
  function byGroup(rules, each) {
    var last = null;
    rules.forEach(function (r) { each(r, r.group !== last ? r.group : null); last = r.group; });
  }
  function button(text, onclick, attrs) {
    var b = h('button', Object.assign({ type: 'button', cls: 'btn btn-plain', text: text }, attrs));
    b.addEventListener('click', onclick);
    return b;
  }

  // ---- the list on the left ---------------------------------------------------------------
  function renderList() {
    var now = current(), hits = found();
    list.replaceChildren();
    if (state.q) list.appendChild(h('p', { cls: 'muted hits', role: 'status', text: hits.length + ' of ' + R.length + ' rules mention this' }));
    else list.appendChild(h('a', Object.assign({ cls: 'all', href: '#', text: 'All rules at a glance' }, now ? {} : { 'aria-current': 'page' })));
    byGroup(hits, function (r, group) {
      if (group) list.appendChild(h('h2', { text: group }));
      list.appendChild(h('a', Object.assign({ href: '#' + r.key }, r === now ? { 'aria-current': 'page' } : {}), h('i', { cls: 'dot cell-' + r.level, title: WORDS[r.level] }), r.label));
    });
    document.getElementById('pick-name').textContent = now ? now.label : 'All rules at a glance';
  }

  // ---- the overview -----------------------------------------------------------------------
  // one train that fits and one that does not, on the same track where there is one
  function pair(r) {
    var i, j, pass, fail;
    function first(result) { return r.cases.filter(function (c) { return c.r === result; })[0]; }
    function of(c) { return c ? [c.train.join(', '), c.track.join(', ')] : null; }
    if (!r.cells) return [of(first('pass')), of(first('fail'))];
    function row(col, result) { return r.cells.findIndex(function (cells) { return cells[col].r === result; }); }
    for (j = 0; j < r.tracks.length; j++) {
      pass = row(j, 'pass'); fail = row(j, 'fail');
      if (pass >= 0 && fail >= 0) return [[r.trains[pass].n, r.tracks[j].n], [r.trains[fail].n, r.tracks[j].n]];
    }
    for (j = 0; j < r.tracks.length; j++) if ((i = row(j, 'pass')) >= 0) return [[r.trains[i].n, r.tracks[j].n], null];
    return [null, null];
  }
  function example(x, label) {
    return h('td', { 'data-l': label }, x ? [x[0], h('small', { text: 'Track: ' + x[1] })] : h('span', { cls: 'muted', text: 'None' }));
  }
  function renderOverview() {
    var rules = found().filter(function (r) { return !state.level || r.level === state.level; });
    var filters = h('div', { cls: 'tabs', role: 'group', 'aria-label': 'What a failure means' });
    ['', 'E', 'D', 'C'].forEach(function (l) {
      var n = l ? R.filter(function (r) { return r.level === l; }).length : R.length;
      filters.appendChild(h('button', { type: 'button', 'aria-pressed': String(state.level === l), text: (l ? WORDS[l] : 'All') + ' ' + n, onclick: function () { state.level = l; render(); } }));
    });
    var body = h('tbody');
    byGroup(rules, function (r, group) {
      if (group) body.appendChild(h('tr', { cls: 'group' }, h('th', { colspan: 4, scope: 'colgroup', text: group })));
      var p = pair(r);
      var tr = h('tr', { cls: 'go' }, h('td', null, h('a', { href: '#' + r.key, text: r.label })), example(p[0], 'Fits'), example(p[1], 'Does not fit'), h('td', null, failPill(r)));
      tr.addEventListener('click', function (e) { if (!e.target.closest('a')) location.hash = r.key; });
      body.appendChild(tr);
    });
    box.replaceChildren(
      h('h1', { text: 'All rules at a glance' }),
      h('p', { cls: 'lead', text: 'One train that fits and one that does not, for each rule. Open a rule to see all its examples.' }),
      filters);
    if (state.level) box.appendChild(h('p', { cls: 'muted', text: IF_FAILS[state.level] }));
    if (!rules.length) {
      box.appendChild(h('p', null, 'No rule matches. ', button('Clear the search', function () { search.value = state.q = ''; state.level = ''; render(); })));
      return;
    }
    box.appendChild(h('div', { cls: 'card' }, h('table', { cls: 'over stack' },
      h('thead', null, h('tr', null, ['Rule', 'Fits, for example', 'Does not fit, for example', 'If it fails'].map(function (t) { return h('th', { scope: 'col', text: t }); }))), body)));
  }

  // ---- one rule ---------------------------------------------------------------------------
  function sentence(c) {
    return h('div', { cls: 'sentence' },
      h('p', { text: c.m }, c.s ? h('span', { cls: 'site-note', title: 'The rules have no sentence for this result', text: 'Explanation' }) : null),
      c.n ? h('p', { cls: 'muted', text: c.n }, h('span', { cls: 'site-note', text: 'Explanation' })) : null);
  }
  function tech(r, c, track, train) {
    return h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' },
      code('Track and train', 'made up', (track || '# RINF says nothing') + '\n# train: ' + train, true),
      c.h != null ? code('SHACL shape', 'compiled by TripleTrail for this train', r.shapes[c.h], true) : null));
  }
  function bits(items) { return h('ul', null, items.map(function (x) { return h('li', { text: x.charAt(0).toUpperCase() + x.slice(1) }); })); }
  function table(heads, rows) {
    return h('div', { cls: 'card' }, h('table', { cls: 'rows stack' },
      h('thead', null, h('tr', null, heads.map(function (t) { return h('th', { scope: 'col', text: t }); }))), h('tbody', null, rows)));
  }
  function matrix(r) {
    if (!state.sel) {
      var row = Math.max(0, r.cells.findIndex(function (cells) { return cells.some(function (c) { return c.r === 'fail'; }); }));
      state.sel = [row, Math.max(0, r.cells[row].findIndex(function (c) { return c.r === 'fail'; }))];
    }
    var y = state.sel[0], x = state.sel[1], c = r.cells[y][x];
    var body = h('tbody', null, r.trains.map(function (t, i) {
      return h('tr', null, h('th', { scope: 'row', text: t.n }), r.tracks.map(function (k, j) {
        var cell = r.cells[i][j], on = i === y && j === x;
        return h('td', null, h('button', {
          type: 'button', cls: 'cell-' + cell.l + (on ? ' sel' : ''), 'data-cell': i + ',' + j, 'aria-pressed': String(on), text: word(cell),
          'aria-label': t.n + ', track: ' + k.n + ': ' + word(cell), onclick: function () { choose(i, j); }
        }));
      }));
    }));
    var count = r.trains.length * r.tracks.length;
    var section = h('section', null, h('h2', { text: 'Which trains fit which tracks' }), h('p', { cls: 'muted', text: 'Pick a result to read why.' }),
      h('div', { cls: 'card matrix' }, h('table', null, h('thead', null,
        h('tr', { cls: 'axes' }, h('th', { text: 'Train' }), h('th', { colspan: r.tracks.length, text: 'Track' })),
        h('tr', null, h('th'), r.tracks.map(function (k) { return h('th', { scope: 'col', text: k.n }); }))), body)),
      h('div', { cls: 'card said', id: 'said', 'aria-live': 'polite' },
        h('p', null, h('span', { cls: 'muted', text: 'Train: ' }), h('b', { text: r.trains[y].n }), h('span', { cls: 'muted', text: ', track: ' }), h('b', { text: r.tracks[x].n }), ' ', pill(c.l, word(c))),
        sentence(c),
        c.r === 'fail' && r.mitigations.length ? h('p', { cls: 'muted', text: 'What can help: ' + r.mitigations.join(', ').toLowerCase() + '.' }) : null,
        tech(r, c, r.tracks[x].ttl, r.trains[y].v)),
      h('p', null, button(state.all ? 'Hide the sentences' : 'Read all ' + count + ' results as sentences', function () { state.all = !state.all; render(); }, { 'aria-expanded': String(state.all), id: 'read-all' })));
    if (state.all) {
      var rows = [];
      r.trains.forEach(function (t, i) {
        r.tracks.forEach(function (k, j) {
          var cell = r.cells[i][j];
          rows.push(h('tr', null, h('td', { 'data-l': 'Train', text: t.n }), h('td', { 'data-l': 'Track', text: k.n }), h('td', null, pill(cell.l, word(cell))), h('td', null, sentence(cell))));
        });
      });
      section.appendChild(table(['Train', 'Track', 'Result', 'Sentence'], rows));
    }
    return section;
  }
  function choose(i, j) {
    var left = box.querySelector('.matrix').scrollLeft;
    state.sel = [i, j];
    render();
    box.querySelector('.matrix').scrollLeft = left;
    box.querySelector('[data-cell="' + i + ',' + j + '"]').focus({ preventScroll: true });
    var bottom = document.getElementById('said').getBoundingClientRect().bottom;
    if (bottom > innerHeight) scrollBy({ top: Math.min(bottom - innerHeight + 16, 320) });
  }
  function cases(r) {
    var shown = state.more ? r.cases : r.cases.slice(0, 6);
    var section = h('section', null, h('h2', { text: r.cells ? 'Special cases' : 'Example situations' }),
      h('p', { cls: 'muted', text: r.cells ? 'Situations the table cannot show.' : 'This rule weighs several values at once, so it has situations instead of a table.' }),
      table(['Train', 'Track', 'Result', 'Why'], shown.map(function (c) {
        return h('tr', null, h('td', { 'data-l': 'Train' }, bits(c.train)), h('td', { 'data-l': 'Track' }, bits(c.track)), h('td', null, pill(c.l, word(c))),
          h('td', null, h('p', { text: c.why + '.' }), h('details', null, h('summary', { text: 'What the rule says' }), sentence(c)), tech(r, c, c.ttl, c.v)));
      })));
    if (shown.length < r.cases.length) section.appendChild(h('p', null, button('Show ' + (r.cases.length - 6) + ' more', function () { state.more = true; render(); }, { id: 'show-more' })));
    return section;
  }
  function together(r) {
    var p = h('p', { cls: 'nudge together' }, h('span', null, 'One of these is enough: ')), span = p.firstChild;
    r.oneOf.forEach(function (keys, i) {
      if (i) span.append(', or ');
      keys.forEach(function (k, j) {
        var other = R.filter(function (x) { return x.key === k; })[0];
        if (j) span.append(' together with ');
        span.appendChild(k === r.key ? h('b', { text: other.label }) : h('a', { href: '#' + k, text: other.label }));
      });
    });
    span.append('.');
    return p;
  }
  function renderRule(r) {
    var i = R.indexOf(r), prev = R[i - 1], next = R[i + 1];
    var example = r.cells && state.sel ? ' (' + r.trains[state.sel[0]].n + ', track: ' + r.tracks[state.sel[1]].n + ')' : '';
    var parts = [
      h('p', { cls: 'muted small', text: r.group + ', rule ' + (i + 1) + ' of ' + R.length }),
      h('div', { cls: 'head' }, h('h1', { text: r.label }), failPill(r, true)),
      h('p', { cls: 'lead', text: r.comment }),
      r.oneOf ? together(r) : null,
      r.cells ? matrix(r) : null,
      r.terms.length ? h('section', null, h('h2', { text: 'Other values in RINF' }), h('dl', { cls: 'terms' }, r.terms.map(function (t) { return h('div', null, h('dt', { text: t.n }), h('dd', { text: t.t })); }))) : null,
      r.cases.length ? cases(r) : null,
      h('section', { cls: 'tech' }, code('The rule', 'rules.ttl', r.turtle, true)),
      h('p', { cls: 'report' }, 'Is a result wrong? ', h('a', { href: 'https://github.com/Matdata-eu/rinf-routing-rules/issues/new?title=' + encodeURIComponent('Rule ' + r.key + example), rel: 'noopener', text: 'Report it on GitHub' }), '.'),
      h('div', { cls: 'foot' }, prev ? h('a', { cls: 'btn btn-plain', href: '#' + prev.key, text: 'Previous: ' + prev.label }) : h('span'), next ? h('a', { cls: 'btn btn-plain', href: '#' + next.key, text: 'Next: ' + next.label }) : null)
    ];
    box.replaceChildren.apply(box, parts.filter(Boolean));
  }

  function render() {
    var r = current();
    renderList();
    if (r) renderRule(r); else renderOverview();
    document.title = r ? r.label + ' · ' + TITLE.split(' · ').pop() : TITLE;
  }
  function open() {
    state.sel = null; state.all = state.more = false;
    side.classList.remove('open');
    pick.setAttribute('aria-expanded', 'false');
    render();
    scrollTo(0, 0);
    var on = list.querySelector('[aria-current]');
    if (on && list.offsetHeight) list.scrollTop = on.offsetTop - list.offsetTop - list.clientHeight / 2;
  }
  search.addEventListener('input', function () { state.q = search.value.trim(); if (current()) renderList(); else render(); });
  pick.addEventListener('click', function () { pick.setAttribute('aria-expanded', String(side.classList.toggle('open'))); });
  window.addEventListener('hashchange', open);
  open();
})();
