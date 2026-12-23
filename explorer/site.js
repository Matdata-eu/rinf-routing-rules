// RINF Routing rules explorer: what every page shares. The content comes from data/*.js, built by
// scripts/explorer.py from the rules; text goes into the page with textContent only.
window.Site = (function () {
  'use strict';
  var D = window.RULES_DATA || {};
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

  function findingsList(findings) {
    var ul = h('ul', { cls: 'findings' });
    findings.forEach(function (f) {
      ul.appendChild(h('li', null, chip(f.level), h('div', null,
        h('b', { text: f.label + ' ' }), h('span', { cls: 'res ' + f.result, text: RESULT_WORDS[f.result] }),
        h('p', { text: f.text }, f.site ? h('span', { cls: 'site-note', text: 'Explanation' }) : null),
        h('div', { cls: 'tech' }, h('a', { href: '/all-rules#' + f.rule, text: 'rule:' + f.rule + ' and all its examples' })))));
    });
    return ul;
  }

  return { data: D, LEVEL_ORDER: LEVEL_ORDER, RESULT_WORDS: RESULT_WORDS, h: h, worst: worst, chip: chip, turtle: turtle, code: code, icon: icon, findingsList: findingsList };
})();
