// One rule at a time: a few trains against a few tracks.
(function () {
  'use strict';
  var D = Site.data, RESULT_WORDS = Site.RESULT_WORDS, h = Site.h, chip = Site.chip, code = Site.code, icon = Site.icon, findingsList = Site.findingsList;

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
    document.getElementById('matrix-more').href = '/all-rules#' + m.key;
    box.replaceChildren(h('table', null, h('thead', null, thead), body));
    renderCell(m);
  }
  function renderCell(m) {
    var box = document.getElementById('cell-detail');
    box.replaceChildren();
    if (!mSel) {
      box.appendChild(h('p', { cls: 'muted', text: 'Click a cell to read the finding.' }));
      box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' }, code('The rule', 'rules.ttl', m.turtle, true))));
      return;
    }
    var row = m.trains[mSel[0]], col = m.tracks[mSel[1]], t = row.tracks[col.id];
    box.appendChild(h('h3', null, chip(t.level), row.name + ' on ' + col.name));
    box.appendChild(findingsList(t.findings));
    box.appendChild(h('div', { cls: 'tech' }, h('div', { cls: 'tech-grid' },
      code('The rule', 'rules.ttl', m.turtle, true),
      code('Track', 'RINF data, made up', col.turtle),
      code('Train profile', 'what the planner writes', row.profile),
      code('SHACL shape', 'compiled by TripleTrail for this train', row.shapes, true),
      code('SHACL report', 'TripleTrail\u2019s validator on every track of the table', row.report, true))));
  }
  renderMatrix();
})();
