/* PaletteKit Designer - descriptor editor.
   YAML is the source of truth: form edits update the model, the server
   serializes it, and the YAML pane shows exactly what will be saved. */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const S = { path: '', model: {}, yaml: '', sel: ['palette'], preview: null, collapsed: new Set(), file: null, isDescriptor: true, descriptorRel: '', templateView: null, schema: null };
  let yamlEditor = null;

  function yamlText() {
    return yamlEditor ? yamlEditor.getValue() : $('yaml').value;
  }

  function setYamlText(text) {
    if (yamlEditor) {
      if (yamlEditor.getValue() !== text) yamlEditor.setValue(text);
    } else {
      $('yaml').value = text;
    }
  }

  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  async function api(path, body) {
    const res = await fetch(path, body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : {});
    return res.json();
  }

  function setStatus(text, bad) {
    const el = $('status');
    el.textContent = text || '';
    el.className = 'status ' + (bad ? 'bad' : 'ok');
    el.title = text || '';
  }

  // ---------- model access ----------

  function resolve(path) {
    let obj = S.model;
    for (const key of path) {
      if (obj == null) return null;
      obj = obj[key];
    }
    return obj;
  }

  function resolveParent(path) {
    return resolve(path.slice(0, -1));
  }

  function kindOf(path) {
    if (!path.length || path[0] === 'palette') return 'palette';
    if (path[0] === 'demo') return 'demo';
    if (path[0] === 'sharedResources') return path.length === 2 ? 'sr' : 'srfield';
    if (path[0] === 'activities') {
      if (path.length === 2) return 'activity';
      if (path[2] === 'properties') return 'property';
      return 'schemafield';
    }
    return 'generic';
  }

  function nodeTitle(path) {
    if (!path.length) return 'Descriptor';
    const obj = resolve(path);
    if (!obj || typeof obj !== 'object') return path[path.length - 1];
    const kind = kindOf(path);
    if (kind === 'palette') return 'Palette';
    if (kind === 'sr') return obj.displayName || obj.name || 'Shared Resource';
    if (kind === 'srfield' || kind === 'schemafield') return obj.label || obj.name || 'Field';
    if (kind === 'activity') return obj.name || 'Activity';
    if (kind === 'property') return obj.label || obj.name || 'Property';
    return obj.name || obj.displayName || path[path.length - 1];
  }

  // ---------- server sync ----------

  async function syncModel() {
    const out = await api('/api/render', { model: S.model });
    if (out.yaml !== undefined) {
      S.yaml = out.yaml;
      setYamlText(out.yaml);
    }
    if (out.preview) S.preview = out.preview;
    setStatus(out.ok ? 'valid' : out.error, !out.ok);
    return out.ok;
  }

  async function loadState() {
    const state = await api('/api/state');
    S.path = state.path;
    S.model = state.model || {};
    S.yaml = state.yaml || '';
    $('path').textContent = S.path;
    S.descriptorRel = S.path.split(/[\\/]/).pop();
    S.file = S.descriptorRel;
    S.isDescriptor = true;
    $('file-name').textContent = S.file;
    setYamlText(S.yaml);
    setStatus(state.ok ? 'valid' : state.error, !state.ok);
    renderAll();
  }

  // ---------- tree ----------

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

  function icon(name) {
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

  function treeItem(label, path, opts = {}) {
    const active = JSON.stringify(path) === JSON.stringify(S.sel) ? ' active' : '';
    const level = opts.level || 0;
    return `<div class="tree-item${active} lv${level}${opts.hidden ? ' is-hidden' : ''}"
      data-path='${esc(JSON.stringify(path))}' title="${esc(opts.title || label)}">
      ${icon(opts.icon || 'field')}
      <span class="tree-label">${esc(label)}</span>
      ${opts.badge ? `<span class="badge">${esc(opts.badge)}</span>` : ''}
      ${opts.hidden ? '<span class="badge">hidden</span>' : ''}
    </div>`;
  }

  function groupHeader(label, key, opts = {}) {
    const collapsed = S.collapsed.has(key);
    const add = opts.add
      ? `<button data-add="${opts.add}" ${opts.addAttrs || ''} title="Add ${esc(label.toLowerCase())}">+</button>`
      : '';
    return `<div class="tree-group${opts.level ? ' lv' + opts.level : ''}" data-toggle="${esc(key)}">
      <span class="chev">${collapsed ? '\u25B8' : '\u25BE'}</span>
      <span class="g-label">${esc(label)}</span>${add}</div>`;
  }

  function renderTree() {
    const m = S.model;
    const html = [];
    html.push(treeItem('Palette', ['palette'], { icon: 'palette', badge: m.palette?.name || '' }));
    if (m.demo) html.push(treeItem('Demo application', ['demo'], { icon: 'starter' }));

    html.push(groupHeader('Shared Resources', 'sharedResources', { add: 'sr' }));
    if (!S.collapsed.has('sharedResources')) {
      (m.sharedResources || []).forEach((sr, i) => {
        if (!sr || typeof sr !== 'object') return;
        html.push(treeItem(sr.displayName || sr.name || `Resource ${i + 1}`,
          ['sharedResources', i], { icon: 'sr', badge: 'SR', level: 1 }));
        const sections = new Map();
        (sr.fields || []).forEach((f, j) => {
          if (!f || typeof f !== 'object') return;
          const sec = f.section || 'General';
          if (!sections.has(sec)) sections.set(sec, []);
          sections.get(sec).push([f, j]);
        });
        for (const [sec, list] of sections) {
          const key = `sr:${i}:${sec}`;
          html.push(groupHeader(sec, key, { add: 'field', addAttrs: `data-sr="${i}"`, level: 2 }));
          if (S.collapsed.has(key)) continue;
          list.forEach(([f, j]) => html.push(treeItem(f.label || f.name || `Field ${j + 1}`,
            ['sharedResources', i, 'fields', j],
            { icon: 'field', badge: badgeOf(f), level: 3, hidden: !!f.hidden })));
        }
        if (!(sr.fields || []).length) html.push('<div class="tree-empty lv3">no fields</div>');
      });
    }

    const activities = [];
    const starters = [];
    (m.activities || []).forEach((a, i) => {
      if (!a || typeof a !== 'object') return;
      (a.kind === 'starter' ? starters : activities).push([a, i]);
    });

    const activityGroup = (title, key, items, kind) => {
      html.push(groupHeader(title, key, { add: 'activity', addAttrs: kind ? `data-kind="${kind}"` : '' }));
      if (S.collapsed.has(key)) return;
      items.forEach(([a, i]) => {
        html.push(treeItem(a.name || `Activity ${i + 1}`, ['activities', i],
          { icon: a.kind === 'starter' ? 'starter' : 'activity', badge: a.kind || 'sync', level: 1 }));
        for (const sub of ['properties', 'input', 'output', 'fault']) {
          const list = a[sub] || [];
          if (!list.length && sub !== 'input') continue;
          const skey = `act:${i}:${sub}`;
          html.push(groupHeader(sub, skey, { add: sub, addAttrs: `data-act="${i}"`, level: 2 }));
          if (S.collapsed.has(skey)) continue;
          list.forEach((f, j) => html.push(treeItem(f.label || f.name || `${sub} ${j + 1}`,
            ['activities', i, sub, j],
            {
              icon: sub === 'properties' ? 'property' : sub,
              badge: badgeOf(f), level: 3,
            })));
        }
      });
    };
    activityGroup('Activities', 'activities-group', activities, '');
    activityGroup('Starters', 'starters-group', starters, 'starter');

    $('tree').innerHTML = html.join('');
  }

  // ---------- form primitives ----------

  function row(label, control, hint) {
    return `<label class="row"><span class="lbl">${esc(label)}</span><span class="ctl">${control}`
      + (hint ? `<span class="hint">${esc(hint)}</span>` : '') + '</span></label>';
  }

  function attrs(path, key, type, sub) {
    return `data-path='${esc(JSON.stringify(path))}' data-key="${esc(key)}" data-type="${type}"`
      + (sub ? ` data-sub="${esc(sub)}"` : '');
  }

  function textInput(obj, key, label, path, opts = {}) {
    const v = obj?.[key] ?? '';
    return row(label, `<input type="text" ${attrs(path, key, 'text', opts.sub)} value="${esc(v)}"`
      + ` placeholder="${esc(opts.placeholder || '')}">`, opts.hint);
  }

  function numInput(obj, key, label, path, opts = {}) {
    const v = obj?.[key] ?? '';
    return row(label, `<input type="number" ${attrs(path, key, 'number', opts.sub)} value="${esc(v)}">`, opts.hint);
  }

  function checkInput(obj, key, label, path, opts = {}) {
    const checked = obj?.[key] ? ' checked' : '';
    return row(label, `<input type="checkbox" ${attrs(path, key, 'bool', opts.sub)}${checked}>`, opts.hint);
  }

  function selectInput(obj, key, label, options, path, opts = {}) {
    const v = obj?.[key] ?? '';
    const optsHtml = ['', ...options].map((o) =>
      `<option value="${esc(o)}"${String(v) === String(o) ? ' selected' : ''}>${esc(o || '(none)')}</option>`).join('');
    return row(label, `<select ${attrs(path, key, 'text', opts.sub)}>${optsHtml}</select>`, opts.hint);
  }

  function listInput(obj, key, label, path, opts = {}) {
    const raw = obj?.[key];
    const v = Array.isArray(raw) ? raw.join(', ') : (raw ?? '');
    return row(label, `<input type="text" ${attrs(path, key, 'list', opts.sub)} value="${esc(v)}"`
      + ` placeholder="${esc(opts.placeholder || 'comma separated')}">`, opts.hint);
  }

  function pairsInput(obj, key, label, path, opts = {}) {
    const raw = obj?.[key] || {};
    const v = Object.entries(raw).map(([k, x]) => `${k}=${x}`).join(', ');
    return row(label, `<input type="text" ${attrs(path, key, 'pairs', opts.sub)} value="${esc(v)}"`
      + ' placeholder="KEY=value, OTHER=value">', opts.hint);
  }

  // ---------- composite editors ----------

  function ruleEditor(obj, key, label, path) {
    const rule = obj?.[key] && typeof obj[key] === 'object' ? obj[key] : {};
    return `<div class="subgroup"><div class="sg-title"><span>${esc(label)}</span></div>
      ${textInput(rule, 'field', 'Field', path, { sub: key })}
      ${textInput(rule, 'equals', 'Equals', path, { sub: key })}
      ${textInput(rule, 'notEquals', 'Not equals', path, { sub: key })}
      ${listInput(rule, 'in', 'One of', path, { sub: key })}
    </div>`;
  }

  function validationEditor(obj, path) {
    const v = obj?.validation && typeof obj.validation === 'object' ? obj.validation : {};
    return `<div class="subgroup"><div class="sg-title"><span>Validation</span></div>
      ${textInput(v, 'regex', 'Regex', path, { sub: 'validation' })}
      ${textInput(v, 'message', 'Message', path, { sub: 'validation' })}
      ${numInput(v, 'min', 'Min', path, { sub: 'validation' })}
      ${numInput(v, 'max', 'Max', path, { sub: 'validation' })}
    </div>`;
  }

  function groupEditor(obj, path) {
    const g = obj?.group && typeof obj.group === 'object' ? obj.group : {};
    return `<div class="subgroup"><div class="sg-title"><span>Collapsible group</span></div>
      ${textInput(g, 'name', 'Name', path, { sub: 'group' })}
      ${textInput(g, 'label', 'Label', path, { sub: 'group' })}
      ${checkInput(g, 'collapsed', 'Collapsed by default', path, { sub: 'group' })}
    </div>`;
  }

  function valueMapEditor(obj, path) {
    const vm = obj?.valueMap && typeof obj.valueMap === 'object' ? obj.valueMap : {};
    return `<div class="subgroup"><div class="sg-title"><span>Value map</span></div>
      ${textInput(vm, 'field', 'Controlled by field', path, { sub: 'valueMap' })}
      ${pairsInput(vm, 'values', 'Values', path, { sub: 'valueMap' })}
    </div>`;
  }

  function columnsEditor(obj, path) {
    if (obj?.type !== 'array' && !Array.isArray(obj?.columns)) return '';
    const cols = Array.isArray(obj.columns) ? obj.columns : [];
    const rows = cols.map((c, i) => {
      const p = [...path, 'columns', i];
      return `<div class="subgroup"><div class="sg-title"><span>Column ${i + 1}</span>
          <button data-remove='${esc(JSON.stringify(p))}' class="mini">remove</button></div>
        ${textInput(c, 'name', 'Name', p)}
        ${textInput(c, 'label', 'Label', p)}
        ${numInput(c, 'width', 'Width', p)}
        ${selectInput(c, 'editor', 'Editor', ['text', 'checkbox'], p)}
      </div>`;
    }).join('');
    return `<div class="subgroup"><div class="sg-title"><span>Table columns</span>
        <button data-add="column" data-path='${esc(JSON.stringify(path))}' class="mini">add column</button></div>
      ${rows || '<div class="hint">No column definitions - columns come from the array item fields.</div>'}
    </div>`;
  }

  // ---------- node forms ----------

  function paletteForm(obj, path) {
    return `<h2>Palette</h2>
      ${textInput(obj, 'name', 'Name', path)}
      ${textInput(obj, 'displayName', 'Display name', path)}
      ${textInput(obj, 'package', 'Package', path)}
      ${textInput(obj, 'namespace', 'Namespace', path)}
      ${textInput(obj, 'version', 'Version', path)}
      ${textInput(obj, 'provider', 'Provider', path)}`;
  }

  function demoForm(obj, path) {
    return `<h2>Demo application</h2>${textInput(obj, 'appDir', 'Application directory', path)}`;
  }

  function srForm(obj, path) {
    const idx = path[1];
    return `<h2>Shared Resource</h2>
      ${textInput(obj, 'name', 'Name', path)}
      ${textInput(obj, 'displayName', 'Display name', path)}
      <div class="actions">
        <button data-add="field" data-sr="${idx}">Add field</button>
        <button data-remove='${esc(JSON.stringify(path))}'>Remove resource</button>
      </div>`;
  }

  // Keys shown in the field form; widget and allowed values come from $defs.field.
  const FIELD_KEYS = ['name', 'type', 'label', 'tooltip', 'default', 'optional', 'section',
    'control', 'enum', 'moduleProperty', 'hidden', 'placeholder', 'readOnly', 'priority',
    'resourceType', 'resourceFileExtension', 'resourceViewer', 'itemName', 'itemType'];
  const PROPERTY_KEYS = ['name', 'label', 'type', 'default', 'tooltip', 'tab',
    'moduleProperty', 'enum', 'control', 'resourceType'];

  function prettyLabel(key) {
    return key.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase());
  }

  function autoInput(obj, key, path, defName, sub) {
    const prop = S.schema?.$defs?.[defName]?.properties?.[key];
    const label = prettyLabel(key);
    const opts = { sub };
    if (prop?.enum) return selectInput(obj, key, label, prop.enum, path, opts);
    if (prop?.type === 'boolean') return checkInput(obj, key, label, path, opts);
    if (prop?.type === 'integer') return numInput(obj, key, label, path, opts);
    if (prop?.type === 'array') return listInput(obj, key, label, path, opts);
    if (prop?.type === 'object') return pairsInput(obj, key, label, path, opts);
    return textInput(obj, key, label, path, opts);
  }

  function objectEditor(obj, key, path, label) {
    const prop = S.schema?.$defs?.field?.properties?.[key]
      || S.schema?.$defs?.property?.properties?.[key];
    const ref = String(prop?.$ref || '').split('/').pop();
    const def = S.schema?.$defs?.[ref];
    if (!def?.properties) return '';
    const value = obj?.[key] && typeof obj[key] === 'object' ? obj[key] : {};
    return `<div class="subgroup"><div class="sg-title"><span>${esc(label || prettyLabel(key))}</span></div>
      ${Object.keys(def.properties).map((sub) => autoInput(value, sub, path, ref, key)).join('')}
    </div>`;
  }

  function srFieldForm(obj, path) {
    const rows = FIELD_KEYS.map((key) => autoInput(obj, key, path, 'field'));
    rows.push(
      objectEditor(obj, 'visibleWhen', path, 'Visible when'),
      objectEditor(obj, 'enabledWhen', path, 'Enabled when'),
      objectEditor(obj, 'requiredWhen', path, 'Required when'),
      objectEditor(obj, 'validation', path),
      objectEditor(obj, 'group', path),
      objectEditor(obj, 'valueMap', path),
      columnsEditor(obj, path),
    );
    return `<h2>Shared-resource field</h2>${rows.join('')}
      <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove field</button></div>`;
  }

  function activityForm(obj, path) {
    const idx = path[1];
    return `<h2>Activity</h2>
      ${textInput(obj, 'name', 'Name', path)}
      ${textInput(obj, 'description', 'Description', path)}
      ${selectInput(obj, 'kind', 'Kind', ['sync', 'async', 'starter'], path)}
      ${selectInput(obj, 'schema', 'Schema', ['inline', 'dynamic'], path)}
      ${textInput(obj, 'resource', 'Shared resource', path)}
      ${textInput(obj, 'runtimeTemplate', 'Runtime template', path)}
      <div class="hint">${(obj.properties || []).length} properties, ${(obj.input || []).length} inputs,
        ${(obj.output || []).length} outputs, ${(obj.fault || []).length} faults</div>
      <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove activity</button></div>`;
  }

  function propertyForm(obj, path) {
    return `<h2>Property</h2>
      ${PROPERTY_KEYS.map((key) => autoInput(obj, key, path, 'property')).join('')}
      <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove property</button></div>`;
  }

  function schemaFieldForm(obj, path) {
    return `<h2>Schema field</h2>
      ${textInput(obj, 'name', 'Name', path)}
      ${selectInput(obj, 'type', 'Type', ['string', 'int', 'long', 'boolean', 'decimal', 'date', 'dateTime', 'object', 'array'], path)}
      ${checkInput(obj, 'optional', 'Optional', path)}
      ${listInput(obj, 'enum', 'Enum values', path)}
      ${textInput(obj, 'itemName', 'Array item name', path)}
      ${selectInput(obj, 'itemType', 'Array item type', ['string', 'int', 'boolean', 'object'], path)}
      <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove field</button></div>`;
  }

  function renderForm() {
    const path = S.sel;
    const obj = resolve(path);
    if (!obj || typeof obj !== 'object') {
      $('form').innerHTML = '<h2>Nothing selected</h2>';
      return;
    }
    let body = '';
    switch (kindOf(path)) {
      case 'palette': body = paletteForm(obj, path); break;
      case 'demo': body = demoForm(obj, path); break;
      case 'sr': body = srForm(obj, path); break;
      case 'srfield': body = srFieldForm(obj, path); break;
      case 'activity': body = activityForm(obj, path); break;
      case 'property': body = propertyForm(obj, path); break;
      case 'schemafield': body = schemaFieldForm(obj, path); break;
      default: body = `<h2>${esc(nodeTitle(path))}</h2><pre>${esc(JSON.stringify(obj, null, 2))}</pre>`;
    }
    $('form').innerHTML = body;
  }

  function renderAll() {
    renderTree();
    renderForm();
  }

  // ---------- edits ----------

  function valueFrom(el) {
    const type = el.dataset.type;
    if (type === 'bool') return el.checked;
    if (type === 'number') return el.value === '' ? undefined : Number(el.value);
    if (type === 'list') return el.value.split(',').map((s) => s.trim()).filter(Boolean);
    if (type === 'pairs') {
      const out = {};
      el.value.split(',').map((s) => s.trim()).filter(Boolean).forEach((pair) => {
        const at = pair.indexOf('=');
        if (at > 0) out[pair.slice(0, at).trim()] = pair.slice(at + 1).trim();
      });
      return out;
    }
    return el.value;
  }

  async function onFormChange(el) {
    const path = JSON.parse(el.dataset.path);
    const obj = resolve(path);
    if (!obj || typeof obj !== 'object') return;
    const key = el.dataset.key;
    const sub = el.dataset.sub;
    const value = valueFrom(el);
    const empty = value === '' || value === undefined
      || (Array.isArray(value) && !value.length)
      || (value && typeof value === 'object' && !Array.isArray(value) && !Object.keys(value).length);
    if (sub) {
      let container = obj[key];
      if (!container || typeof container !== 'object') container = obj[key] = {};
      if (empty) delete container[sub]; else container[sub] = value;
      if (!Object.keys(container).length) delete obj[key];
    } else if (empty) {
      delete obj[key];
    } else {
      obj[key] = value;
    }
    await syncModel();
    renderAll();
  }

  async function addNode(kind, dataset) {
    const m = S.model;
    if (kind === 'sr') {
      (m.sharedResources ||= []).push({ name: 'NewResource', displayName: 'New Resource', fields: [] });
      S.sel = ['sharedResources', m.sharedResources.length - 1];
    } else if (kind === 'activity') {
      const starter = dataset.kind === 'starter';
      (m.activities ||= []).push({
        name: starter ? 'NewStarter' : 'NewActivity',
        kind: starter ? 'starter' : 'sync',
        schema: 'inline', input: [], output: [], fault: [],
      });
      S.sel = ['activities', m.activities.length - 1];
    } else if (kind === 'field') {
      const i = dataset.sr !== undefined ? Number(dataset.sr)
        : (S.sel[0] === 'sharedResources' ? Number(S.sel[1]) : 0);
      const sr = (m.sharedResources || [])[i];
      if (!sr) return;
      (sr.fields ||= []).push({ name: 'newField', type: 'string', label: 'New Field', section: 'General' });
      S.sel = ['sharedResources', i, 'fields', sr.fields.length - 1];
    } else if (['properties', 'input', 'output', 'fault'].includes(kind)) {
      const i = Number(dataset.act);
      const act = (m.activities || [])[i];
      if (!act) return;
      const item = kind === 'properties'
        ? { name: 'newProperty', label: 'New Property' }
        : { name: 'newField', type: 'string' };
      (act[kind] ||= []).push(item);
      S.sel = ['activities', i, kind, act[kind].length - 1];
    } else if (kind === 'column') {
      const path = JSON.parse(dataset.path);
      const field = resolve(path);
      if (!field) return;
      (field.columns ||= []).push({ name: 'newColumn', label: 'New Column', width: 150 });
      S.sel = [...path, 'columns', field.columns.length - 1];
    }
    await syncModel();
    renderAll();
  }

  async function removeNode(path) {
    const parent = resolveParent(path);
    const key = path[path.length - 1];
    if (!parent) return;
    if (Array.isArray(parent)) parent.splice(Number(key), 1);
    else delete parent[key];
    S.sel = path.slice(0, -1);
    await syncModel();
    renderAll();
  }

  // ---------- preview ----------

  function ruleText(rule) {
    if (!rule || typeof rule !== 'object') return '';
    const parts = [];
    if (rule.field) {
      if (rule.equals !== undefined) parts.push(`${rule.field} = ${rule.equals}`);
      else if (rule.notEquals !== undefined) parts.push(`${rule.field} != ${rule.notEquals}`);
      else parts.push(rule.field);
    }
    if (Array.isArray(rule.in) && rule.in.length) parts.push(`in (${rule.in.join(' | ')})`);
    return parts.join(' ');
  }

  function renderPreview(p) {
    const parts = [`<h2>${esc(p.palette)}</h2>`];
    for (const sr of p.sharedResources || []) {
      parts.push(`<div class="pv-section"><div class="pv-title">${icon('sr')} Shared Resource: ${esc(sr.displayName)}</div>`);
      const byName = {};
      for (const sec of sr.sections || []) for (const f of sec.fields) byName[f.name] = f;
      for (const sec of sr.sections || []) {
        const hidden = sec.fields.filter((f) => !ruleMatches(f.visibleWhen, byName)).length;
        parts.push(`<div class="pv-title" style="background:#f7f8fa">${esc(sec.name)}</div><div class="pv-fields">`);
        parts.push(renderSrFields(sec.fields, byName));
        if (hidden) parts.push(`<div class="hint">${hidden} field(s) hidden by rules with current values</div>`);
        parts.push('</div>');
      }
      parts.push('</div>');
    }
    (p.activities || []).forEach((a, i) => {
      const tabs = [['general', 'General'], ['advanced', 'Advanced'], ['input', 'Input Editor'], ['output', 'Output Editor']]
        .map(([key, label], n) => `<span class="pv-tab${n === 0 ? ' active' : ''}" data-act="${i}" data-tab="${key}">${label}</span>`).join('');
      parts.push(`<div class="pv-section pv-activity"><div class="pv-title">${icon(a.kind === 'starter' ? 'starter' : 'activity')} Activity: ${esc(a.name)}
        <span class="pv-badge">${esc(a.kind)}</span></div>
        <div class="pv-tabs">${tabs}</div>
        <div class="pv-fields" id="pv-act-${i}">${activityBody(a, 'general')}</div></div>`);
    });
    return parts.join('');
  }

  function ruleMatches(rule, byName) {
    if (!rule || typeof rule !== 'object' || !rule.field) return true;
    const value = String(byName[rule.field]?.default ?? '');
    const same = (a, b) => String(a).toLowerCase() === String(b).toLowerCase();
    if (rule.equals !== undefined && rule.equals !== null && !same(rule.equals, value)) return false;
    if (rule.notEquals !== undefined && rule.notEquals !== null && same(rule.notEquals, value)) return false;
    if (Array.isArray(rule.in) && rule.in.length && !rule.in.map(String).includes(value)) return false;
    return true;
  }

  function controlMock(f) {
    const v = f.default || '';
    if (f.control === 'checkbox') return `<input type="checkbox" disabled${/^true$/i.test(v) ? ' checked' : ''}>`;
    if (f.control === 'resource reference') {
      return `<span class="pv-link">${esc(v || 'none')}</span><span class="pv-icon">..</span><span class="pv-icon">x</span>`;
    }
    if (f.control === 'combo') {
      const values = f.enum.length ? f.enum : [v];
      const opts = values.map((o) => `<option${o === v ? ' selected' : ''}>${esc(o)}</option>`).join('');
      return `<select disabled>${opts}</select>`;
    }
    if (f.control === 'key/value table') {
      return '<table class="pv-table"><tr><th>Name</th><th>Value</th></tr><tr><td>&nbsp;</td><td></td></tr></table>';
    }
    if (f.control === 'password') return `<input type="password" disabled value="${esc(v)}">`;
    if (f.control === 'spinner') return `<input type="number" disabled value="${esc(v)}">`;
    return `<input type="text" disabled value="${esc(v)}"${f.placeholder ? ` placeholder="${esc(f.placeholder)}"` : ''}>`;
  }

  function srFieldRow(f, byName) {
    const shown = ruleMatches(f.visibleWhen, byName);
    const enabled = shown && ruleMatches(f.enabledWhen, byName);
    const badges = [];
    for (const [key, label] of [['visibleWhen', 'visible'], ['enabledWhen', 'enabled'], ['requiredWhen', 'required']]) {
      if (f[key]) badges.push(`<span class="pv-badge rule">${label} when ${esc(ruleText(f[key]))}</span>`);
    }
    if (f.readOnly) badges.push('<span class="pv-badge">read only</span>');
    return `<div class="pv-row${shown ? '' : ' pv-hidden'}">
      <span class="pv-label">${esc(f.label)}</span>
      <span class="pv-control">${controlMock(f)}</span>
      ${f.moduleProperty ? '<span class="pv-mp" title="module property">MP</span>' : ''}
      ${enabled ? '' : '<span class="pv-badge">disabled</span>'}
      ${badges.join('')}</div>`;
  }

  function renderSrFields(fields, byName) {
    const out = [];
    let i = 0;
    while (i < fields.length) {
      const f = fields[i];
      if (f.group) {
        const gname = f.group.name || f.group.label;
        const members = [];
        while (i < fields.length && fields[i].group
               && (fields[i].group.name || fields[i].group.label) === gname) {
          members.push(fields[i]);
          i++;
        }
        out.push(`<fieldset class="pv-group"><legend>${esc(f.group.label || gname)}</legend>
          ${members.map((x) => srFieldRow(x, byName)).join('')}</fieldset>`);
      } else {
        out.push(srFieldRow(f, byName));
        i++;
      }
    }
    return out.join('');
  }

  function schemaTable(fields) {
    if (!fields.length) return '<div class="hint">No fields</div>';
    return `<table class="pv-table"><tr><th>Name</th><th>Type</th><th>Optional</th></tr>
      ${fields.map((f) => `<tr><td>${esc(f.name)}</td><td>${esc(f.type)}</td><td>${f.optional ? 'yes' : ''}</td></tr>`).join('')}</table>`;
  }

  function propertyTable(props) {
    if (!props.length) return '<div class="hint">No properties</div>';
    return `<table class="pv-table"><tr><th>Name</th><th>Type</th></tr>
      ${props.map((p) => `<tr><td>${esc(p.label || p.name)}</td><td>${esc(p.type)}
        ${p.moduleProperty ? '<span class="pv-mp" title="module property">MP</span>' : ''}</td></tr>`).join('')}</table>`;
  }

  function activityBody(a, tab) {
    if (tab === 'input') return schemaTable(a.input || []);
    if (tab === 'output') {
      return schemaTable(a.output || [])
        + ((a.fault || []).length
          ? '<div class="hint" style="margin-top:8px">Fault</div>' + schemaTable(a.fault)
          : '');
    }
    return propertyTable((a.properties || []).filter((p) => (p.tab || 'general') === tab));
  }

  async function openPreview() {
    const out = await api('/api/render', { model: S.model });
    if (!out.ok) { setStatus(out.error, true); return; }
    S.preview = out.preview;
    $('preview-body').innerHTML = renderPreview(out.preview);
    $('preview-modal').classList.remove('hidden');
  }

  // ---------- project files, plan, templates, reference ----------

  function fmtSize(n) {
    if (n >= 1024 * 1024) return (n / 1024 / 1024).toFixed(1) + ' MB';
    if (n >= 1024) return Math.round(n / 1024) + ' KB';
    return n + ' B';
  }

  function renderFileTree(files) {
    const rows = [];
    let lastDir = null;
    for (const f of files) {
      const parts = f.path.split('/');
      const dir = parts.slice(0, -1).join('/');
      if (dir !== lastDir) {
        rows.push(`<div class="ws-dir">${esc(dir || '/')}</div>`);
        lastDir = dir;
      }
      rows.push(`<div class="ws-file" data-file="${esc(f.path)}" title="${esc(f.path)}">
        <span class="name">${esc(parts[parts.length - 1])}</span>
        <span class="sz">${fmtSize(f.size)}</span></div>`);
    }
    $('ws-tree').innerHTML = rows.join('') || '<div class="hint">No files</div>';
  }

  async function loadFiles() {
    const out = await api('/api/files');
    if (!out.ok) { setStatus(out.error, true); return; }
    renderFileTree(out.files);
  }

  async function openFile(rel) {
    const out = await api('/api/file?path=' + encodeURIComponent(rel));
    if (!out.ok) { setStatus(out.error, true); return; }
    S.file = rel;
    S.isDescriptor = rel === S.descriptorRel;
    $('file-name').textContent = rel;
    $('btn-apply').disabled = !S.isDescriptor;
    setYamlText(out.content);
    if (S.isDescriptor) {
      const parsed = await api('/api/parse', { yaml: out.content });
      if (parsed.ok) {
        S.model = parsed.model;
        renderAll();
      }
    }
    setStatus(`editing ${rel}`);
  }

  async function newFile() {
    const rel = window.prompt('New file path (relative to the palette directory):', 'notes.md');
    if (!rel) return;
    const out = await api('/api/file', { path: rel, content: '' });
    if (!out.ok) { setStatus(out.error, true); return; }
    await loadFiles();
    await openFile(out.path);
  }

  function logText(text) {
    const el = $('run-log');
    el.textContent = text;
    el.scrollTop = el.scrollHeight;
  }

  let jobTimer = null;

  async function pollJob() {
    clearTimeout(jobTimer);
    const job = await api('/api/job');
    logText(job.log || '');
    if (job.running) {
      jobTimer = setTimeout(pollJob, 1200);
      return;
    }
    setStage(job.action, job.ok ? 'done' : 'failed');
    if (!document.getElementById('side-files').classList.contains('hidden')) loadFiles();
    setStatus(job.ok === false ? 'pipeline step failed' : job.ok ? 'pipeline step finished' : '',
      job.ok === false);
  }

  function setStage(name, state) {
    const button = document.querySelector(`#pipeline-bar [data-run="${name}"]`);
    if (button) button.dataset.state = state;
  }

  async function runPipeline(action) {
    if (action === 'validate') {
      const out = await api('/api/validate', { yaml: yamlText() });
      setStage('validate', out.ok ? 'done' : 'failed');
      logText(out.ok ? 'descriptor is valid' : out.error);
      return;
    }
    if (action === 'plan') {
      const out = await api('/api/plan', { model: S.model });
      setStage('plan', out.ok ? 'done' : 'failed');
      logText(out.ok ? out.plan : out.error);
      return;
    }
    const bwHome = $('bw-home').value.trim();
    localStorage.setItem('pk.bwHome', bwHome);
    const out = await api('/api/run', {
      action, bwHome, out: $('out-dir').value.trim() || 'build',
    });
    if (!out.ok) { setStage(action, 'failed'); logText(out.error); return; }
    setStage(action, 'running');
    logText(`running ${action}...`);
    pollJob();
  }

  async function loadTemplateList() {
    const out = await api('/api/templates');
    if (!out.ok) { setStatus(out.error, true); return; }
    S.templates = out.templates;
    $('tpl-list').innerHTML = out.templates.map((t, i) =>
      `<div class="ws-file" data-tpl="${i}" title="${esc(t.path)}">
        <span class="name">${esc(t.name)}</span></div>`).join('');
  }

  function showTemplateDrawer(i) {
    const t = S.templates?.[i];
    if (!t) return;
    S.templateView = i;
    $('form').innerHTML = `<h2>Template: ${esc(t.name)}</h2>
      <div class="hint template-path">${esc(t.path)}</div>
      <div class="actions">
        <button data-use-template="${i}">Use template</button>
        <button data-close-template="1">Back to palette</button>
      </div>
      <pre class="template-preview">${esc(t.yaml)}</pre>`;
  }

  async function useTemplate(i) {
    const t = S.templates?.[i];
    if (!t) return;
    if (!window.confirm(`Replace the editor content with template "${t.name}"?`)) return;
    setYamlText(t.yaml);
    const parsed = await api('/api/parse', { yaml: t.yaml });
    if (parsed.ok) {
      S.model = parsed.model;
      S.isDescriptor = true;
      S.file = S.descriptorRel;
      $('file-name').textContent = S.file;
      $('btn-apply').disabled = false;
      S.templateView = null;
      renderAll();
    }
  }

  function renderMarkdown(md) {
    const inline = (s) => esc(s)
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    const lines = String(md || '').split('\n');
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (line.startsWith('```')) {
        const code = [];
        i++;
        while (i < lines.length && !lines[i].startsWith('```')) { code.push(lines[i]); i++; }
        i++;
        out.push(`<pre class="md-code">${esc(code.join('\n'))}</pre>`);
        continue;
      }
      if (/^\|/.test(line)) {
        const rows = [];
        while (i < lines.length && /^\|/.test(lines[i])) { rows.push(lines[i]); i++; }
        const cells = (r) => r.replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
        const head = cells(rows[0]);
        const body = rows.slice(2).map(cells);
        out.push('<table class="md-table"><thead><tr>'
          + head.map((c) => `<th>${inline(c)}</th>`).join('') + '</tr></thead><tbody>'
          + body.map((r) => '<tr>' + r.map((c) => `<td>${inline(c)}</td>`).join('') + '</tr>').join('')
          + '</tbody></table>');
        continue;
      }
      const h = line.match(/^(#{1,4})\s+(.*)$/);
      if (h) {
        const level = Math.min(h[1].length + 1, 5);
        out.push(`<h${level}>${inline(h[2])}</h${level}>`);
        i++;
        continue;
      }
      if (line.trim() === '') { i++; continue; }
      const para = [];
      while (i < lines.length && lines[i].trim() !== '' && !/^(#|\||```)/.test(lines[i])) {
        para.push(lines[i]);
        i++;
      }
      out.push(`<p>${inline(para.join(' '))}</p>`);
    }
    return `<div class="md">${out.join('')}</div>`;
  }

  async function openReference() {
    const out = await api('/api/reference');
    $('ref-body').innerHTML = out.ok ? renderMarkdown(out.markdown) : esc(out.error);
    $('reference-modal').classList.remove('hidden');
  }

  // ---------- wiring ----------

  $('tree').addEventListener('click', (e) => {
    const add = e.target.closest('[data-add]');
    if (add) { addNode(add.dataset.add, add.dataset); return; }
    const toggle = e.target.closest('[data-toggle]');
    if (toggle) {
      const key = toggle.dataset.toggle;
      if (S.collapsed.has(key)) S.collapsed.delete(key); else S.collapsed.add(key);
      renderTree();
      return;
    }
    const item = e.target.closest('.tree-item');
    if (item) {
      S.templateView = null;
      S.sel = JSON.parse(item.dataset.path);
      renderAll();
    }
  });

  $('form').addEventListener('change', (e) => {
    const el = e.target;
    if (el.dataset && el.dataset.key) onFormChange(el);
  });

  $('form').addEventListener('click', (e) => {
    const add = e.target.closest('[data-add]');
    if (add) { addNode(add.dataset.add, add.dataset); return; }
    const rm = e.target.closest('[data-remove]');
    if (rm) { removeNode(JSON.parse(rm.dataset.remove)); return; }
    const use = e.target.closest('[data-use-template]');
    if (use) { useTemplate(Number(use.dataset.useTemplate)); return; }
    if (e.target.closest('[data-close-template]')) {
      S.templateView = null;
      renderAll();
    }
  });

  $('btn-apply').addEventListener('click', async () => {
    if (!S.isDescriptor) {
      setStatus(`YAML apply is only available for ${S.descriptorRel}`);
      return;
    }
    const text = yamlText();
    const parsed = await api('/api/parse', { yaml: text });
    if (!parsed.ok) { setStatus(parsed.error, true); return; }
    S.model = parsed.model;
    S.yaml = text;
    setStatus('valid');
    renderAll();
  });

  async function saveYaml() {
    if (!S.isDescriptor) {
      const out = await api('/api/file', { path: S.file, content: yamlText() });
      setStatus(out.ok ? `saved ${out.path}` : out.error, !out.ok);
      return;
    }
    const out = await api('/api/save', { yaml: yamlText() });
    setStatus(out.ok ? `saved ${out.path}` : out.error, !out.ok);
  }

  $('btn-save').addEventListener('click', saveYaml);

  $('btn-preview').addEventListener('click', openPreview);
  $('btn-close-preview').addEventListener('click', () => $('preview-modal').classList.add('hidden'));

  $('btn-new-file').addEventListener('click', newFile);
  $('ws-tree').addEventListener('click', (e) => {
    const file = e.target.closest('.ws-file');
    if (file) openFile(file.dataset.file);
  });

  document.querySelector('.side-tabs').addEventListener('click', (e) => {
    const tab = e.target.closest('[data-side]');
    if (!tab) return;
    document.querySelectorAll('.side-tabs button').forEach((x) => x.classList.toggle('active', x === tab));
    document.querySelectorAll('.side-pane').forEach((p) => p.classList.toggle('hidden', p.id !== 'side-' + tab.dataset.side));
    if (tab.dataset.side === 'files') loadFiles();
    if (tab.dataset.side === 'templates') loadTemplateList();
  });

  $('pipeline-bar').addEventListener('click', (e) => {
    const run = e.target.closest('[data-run]');
    if (run) runPipeline(run.dataset.run);
  });

  $('tpl-list').addEventListener('click', (e) => {
    const item = e.target.closest('[data-tpl]');
    if (item) showTemplateDrawer(Number(item.dataset.tpl));
  });

  $('btn-reference').addEventListener('click', openReference);
  $('btn-close-reference').addEventListener('click', () => $('reference-modal').classList.add('hidden'));

  $('preview-body').addEventListener('click', (e) => {
    const tab = e.target.closest('.pv-tab');
    if (!tab || tab.dataset.act === undefined) return;
    const body = document.getElementById(`pv-act-${tab.dataset.act}`);
    const act = S.preview?.activities?.[Number(tab.dataset.act)];
    if (!body || !act) return;
    tab.parentElement.querySelectorAll('.pv-tab').forEach((t) => t.classList.toggle('active', t === tab));
    body.innerHTML = activityBody(act, tab.dataset.tab);
  });

  if (window.CodeMirror) {
    yamlEditor = CodeMirror.fromTextArea($('yaml'), {
      mode: 'text/x-yaml',
      lineNumbers: true,
      indentUnit: 2,
      tabSize: 2,
      extraKeys: { 'Cmd-S': saveYaml, 'Ctrl-S': saveYaml },
    });
  }

  $('bw-home').value = localStorage.getItem('pk.bwHome') || '';
  api('/api/config').then((cfg) => {
    if (!$('bw-home').value && cfg.bwHome) $('bw-home').value = cfg.bwHome;
  });
  api('/api/job').then((job) => {
    if (job.running || job.log) {
      logText(job.log);
      if (job.running) pollJob();
    }
  });

  async function loadSchema() {
    const out = await api('/api/schema');
    if (out.ok) S.schema = out.schema;
  }

  loadSchema().catch(() => {});
  loadState().catch((e) => setStatus(String(e), true));
})();
