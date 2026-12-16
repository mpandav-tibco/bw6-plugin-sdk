/* Tree view of the descriptor model. */

import { esc } from './api.js';

const _svg = 'width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"';
const ICON = {
  palette: `<svg ${_svg}><rect x="2" y="2" width="5" height="5" rx="1"/><rect x="9" y="2" width="5" height="5" rx="1"/><rect x="2" y="9" width="5" height="5" rx="1"/><rect x="9" y="9" width="5" height="5" rx="1"/></svg>`,
  sr: `<svg ${_svg}><ellipse cx="8" cy="4" rx="5" ry="2"/><path d="M3 4v8c0 1.1 2.2 2 5 2s5-.9 5-2V4"/><path d="M3 8c0 1.1 2.2 2 5 2s5-.9 5-2"/></svg>`,
  activity: `<svg ${_svg}><rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M6 2.5v3M10 2.5v3M2.5 6h3M2.5 10h3"/></svg>`,
  starter: `<svg ${_svg}><circle cx="8" cy="8" r="6"/><path d="M6.6 5.6l3.8 2.4-3.8 2.4z" fill="currentColor" stroke="none"/></svg>`,
  property: `<svg ${_svg}><path d="M2 5h12M2 11h12"/><circle cx="6" cy="5" r="1.8" fill="#fff"/><circle cx="10" cy="11" r="1.8" fill="#fff"/></svg>`,
  input: `<svg ${_svg}><path d="M2 8h9"/><path d="M8 5l3 3-3 3"/></svg>`,
  output: `<svg ${_svg}><path d="M5 8h9"/><path d="M11 5l3 3-3 3"/></svg>`,
  fault: `<svg ${_svg}><path d="M8 2.5l6 10.5H2z"/><path d="M8 6.5v3"/><circle cx="8" cy="11.4" r=".7" fill="currentColor" stroke="none"/></svg>`,
  field: `<svg ${_svg}><circle cx="8" cy="8" r="2.2" fill="currentColor" stroke="none"/></svg>`,
};

export function icon(name) {
  return `<span class="ico">${ICON[name] || ICON.field}</span>`;
}

const TYPE_BADGE = {
  string: 'str', password: 'pwd', int: 'int', integer: 'int', short: 'int', long: 'long',
  boolean: 'bool', bool: 'bool', decimal: 'dec', date: 'date', dateTime: 'time',
  object: 'obj', array: 'arr',
};

function badgeOf(f) {
  if (f.resourceType) return 'res';
  if (Array.isArray(f.enum) && f.enum.length) return 'enum';
  return TYPE_BADGE[f.type] || f.type || '';
}

export function treeItem(label, path, sel, opts = {}) {
  const active = JSON.stringify(path) === JSON.stringify(sel) ? ' active' : '';
  const level = opts.level || 0;
  return `<div class="tree-item${active} lv${level}${opts.hidden ? ' is-hidden' : ''}"
    data-path='${esc(JSON.stringify(path))}' title="${esc(opts.title || label)}">
    ${icon(opts.icon || 'field')}
    <span class="tree-label">${esc(label)}</span>
    ${opts.badge ? `<span class="badge">${esc(opts.badge)}</span>` : ''}
    ${opts.hidden ? '<span class="badge">hidden</span>' : ''}
  </div>`;
}

export function groupHeader(label, key, collapsed, opts = {}) {
  const isCollapsed = collapsed.has(key);
  const add = opts.add
    ? `<button data-add="${opts.add}" ${opts.addAttrs || ''} title="Add ${esc(label.toLowerCase())}">+</button>`
    : '';
  return `<div class="tree-group${opts.level ? ' lv' + opts.level : ''}" data-toggle="${esc(key)}">
    <span class="chev">${isCollapsed ? '\u25B8' : '\u25BE'}</span>
    <span class="g-label">${esc(label)}</span>${add}</div>`;
}

export function renderTree(model, sel, collapsed) {
  const m = model;
  const html = [];
  html.push(treeItem('Palette', ['palette'], sel, { icon: 'palette', badge: m.palette?.name || '' }));
  if (m.demo) html.push(treeItem('Demo application', ['demo'], sel, { icon: 'starter' }));

  html.push(groupHeader('Shared Resources', 'sharedResources', collapsed, { add: 'sr' }));
  if (!collapsed.has('sharedResources')) {
    (m.sharedResources || []).forEach((sr, i) => {
      if (!sr || typeof sr !== 'object') return;
      html.push(treeItem(sr.displayName || sr.name || `Resource ${i + 1}`,
        ['sharedResources', i], sel, {
          icon: 'sr', level: 1,
          badge: sr.abstract ? 'SR abstract' : (sr.extends ? `SR extends ${sr.extends}` : 'SR'),
        }));
      const sections = new Map();
      (sr.fields || []).forEach((f, j) => {
        if (!f || typeof f !== 'object') return;
        const sec = f.section || 'General';
        if (!sections.has(sec)) sections.set(sec, []);
        sections.get(sec).push([f, j]);
      });
      for (const [sec, list] of sections) {
        const key = `sr:${i}:${sec}`;
        html.push(groupHeader(sec, key, collapsed, { add: 'field', addAttrs: `data-sr="${i}"`, level: 2 }));
        if (collapsed.has(key)) continue;
        list.forEach(([f, j]) => html.push(treeItem(f.label || f.name || `Field ${j + 1}`,
          ['sharedResources', i, 'fields', j], sel,
          { icon: 'field', badge: badgeOf(f), level: 3, hidden: !!f.hidden })));
      }
      if (!(sr.fields || []).length) html.push('<div class="tree-empty lv3">no fields</div>');
    });
  }

  const activities = [];
  const starters = [];
  const signalins = [];
  (m.activities || []).forEach((a, i) => {
    if (!a || typeof a !== 'object') return;
    if (a.kind === 'starter') starters.push([a, i]);
    else if (a.kind === 'signalin') signalins.push([a, i]);
    else activities.push([a, i]);
  });

  const activityGroup = (title, key, items, kind) => {
    html.push(groupHeader(title, key, collapsed, { add: 'activity', addAttrs: kind ? `data-kind="${kind}"` : '' }));
    if (collapsed.has(key)) return;
    items.forEach(([a, i]) => {
      html.push(treeItem(a.name || `Activity ${i + 1}`, ['activities', i], sel,
        {
          icon: (a.kind === 'starter' || a.kind === 'signalin') ? 'starter' : 'activity',
          badge: (a.kind || 'sync') + (a.abstract ? ' abstract' : (a.extends ? ` extends ${a.extends}` : '')),
          level: 1,
        }));
      for (const sub of ['properties', 'customTabs', 'input', 'output', 'fault']) {
        const skey = `act:${i}:${sub}`;
        const schemaRef = a[`${sub}Schema`];
        if (schemaRef && typeof schemaRef === 'object') {
          // Imported from an XSD/WSDL file: shown read-only, no inline fields
          // are added to the YAML (the *Schema key round-trips untouched).
          html.push(groupHeader(sub, skey, collapsed, { level: 2 }));
          if (!collapsed.has(skey)) {
            html.push(`<div class="tree-empty lv3">imported from ${esc(schemaRef.file || '')}`
              + ` (${esc(schemaRef.element || schemaRef.message || '')}) - read-only</div>`);
          }
          continue;
        }
        const list = a[sub] || [];
        if (!list.length && sub !== 'input') continue;
        html.push(groupHeader(sub, skey, collapsed, { add: sub, addAttrs: `data-act="${i}"`, level: 2 }));
        if (collapsed.has(skey)) continue;
        list.forEach((f, j) => html.push(treeItem(f.label || f.name || `${sub} ${j + 1}`,
          ['activities', i, sub, j], sel,
          {
            icon: sub === 'properties' ? 'property' : sub,
            badge: badgeOf(f), level: 3,
          })));
      }
    });
  };
  activityGroup('Activities', 'activities-group', activities, '');
  activityGroup('Starters', 'starters-group', starters, 'starter');
  activityGroup('Signal-In', 'signalins-group', signalins, 'signalin');

  return html.join('');
}
