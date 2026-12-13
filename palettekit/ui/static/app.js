/* PaletteKit Designer - descriptor editor.
   YAML is the source of truth: form edits update the model, the server
   serializes it, and the YAML pane shows exactly what will be saved. */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const S = { path: '', model: {}, yaml: '', sel: ['palette'], preview: null };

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
      $('yaml').value = out.yaml;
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
    $('yaml').value = S.yaml;
    setStatus(state.ok ? 'valid' : state.error, !state.ok);
    renderAll();
  }

  // ---------- tree ----------

  function treeItem(label, path, badge) {
    const active = JSON.stringify(path) === JSON.stringify(S.sel) ? ' active' : '';
    return `<div class="tree-item${active}" data-path='${esc(JSON.stringify(path))}'>${esc(label)}`
      + (badge ? `<span class="badge">${esc(badge)}</span>` : '') + '</div>';
  }

  function renderTree() {
    const m = S.model;
    const html = [];
    html.push(treeItem('Palette', ['palette']));
    if (m.demo) html.push(treeItem('Demo application', ['demo']));

    html.push('<div class="tree-group"><span>Shared Resources</span><button data-add="sr" title="Add shared resource">+</button></div>');
    (m.sharedResources || []).forEach((sr, i) => {
      if (!sr || typeof sr !== 'object') return;
      html.push(treeItem(sr.displayName || sr.name || `Resource ${i + 1}`, ['sharedResources', i], 'SR'));
      const sections = new Map();
      (sr.fields || []).forEach((f, j) => {
        if (!f || typeof f !== 'object') return;
        const sec = f.section || 'General';
        if (!sections.has(sec)) sections.set(sec, []);
        sections.get(sec).push([f, j]);
      });
      for (const [sec, list] of sections) {
        html.push(`<div class="tree-section"><span>${esc(sec)}</span><button data-add="field" data-sr="${i}" title="Add field">+</button></div>`);
        list.forEach(([f, j]) => html.push(treeItem(f.label || f.name || `Field ${j + 1}`,
          ['sharedResources', i, 'fields', j], f.type || 'string')));
      }
      if (!(sr.fields || []).length) {
        html.push(`<div class="tree-section"><span>no fields</span><button data-add="field" data-sr="${i}">+</button></div>`);
      }
    });

    html.push('<div class="tree-group"><span>Activities</span><button data-add="activity" title="Add activity">+</button></div>');
    (m.activities || []).forEach((a, i) => {
      if (!a || typeof a !== 'object') return;
      html.push(treeItem(a.name || `Activity ${i + 1}`, ['activities', i], a.kind || 'sync'));
      for (const key of ['properties', 'input', 'output', 'fault']) {
        const list = a[key] || [];
        if (!list.length && key !== 'input') continue;
        html.push(`<div class="tree-section"><span>${key}</span><button data-add="${key}" data-act="${i}">+</button></div>`);
        list.forEach((f, j) => html.push(treeItem(f.label || f.name || `${key} ${j + 1}`,
          ['activities', i, key, j], f.type || '')));
      }
    });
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

  function srFieldForm(obj, path) {
    return `<h2>Shared-resource field</h2>
      ${textInput(obj, 'name', 'Name', path)}
      ${selectInput(obj, 'type', 'Type', ['string', 'password', 'int', 'long', 'boolean', 'date', 'decimal', 'object', 'array'], path)}
      ${textInput(obj, 'label', 'Label', path)}
      ${textInput(obj, 'tooltip', 'Tooltip', path)}
      ${textInput(obj, 'default', 'Default', path)}
      ${checkInput(obj, 'optional', 'Optional', path)}
      ${textInput(obj, 'section', 'Section', path)}
      ${selectInput(obj, 'control', 'Control', ['text', 'password', 'combo', 'checkbox', 'spinner', 'keyvalue', 'file'], path)}
      ${listInput(obj, 'enum', 'Enum values', path)}
      ${checkInput(obj, 'moduleProperty', 'Module property', path)}
      ${checkInput(obj, 'hidden', 'Hidden (model only)', path)}
      ${textInput(obj, 'placeholder', 'Placeholder', path)}
      ${checkInput(obj, 'readOnly', 'Read only', path)}
      ${numInput(obj, 'priority', 'Priority', path)}
      ${ruleEditor(obj, 'visibleWhen', 'Visible when', path)}
      ${ruleEditor(obj, 'enabledWhen', 'Enabled when', path)}
      ${ruleEditor(obj, 'requiredWhen', 'Required when', path)}
      ${validationEditor(obj, path)}
      ${groupEditor(obj, path)}
      ${textInput(obj, 'resourceType', 'Resource type (QName)', path)}
      ${textInput(obj, 'resourceFileExtension', 'Resource extension', path)}
      ${selectInput(obj, 'resourceViewer', 'Resource viewer', ['resource', 'identity'], path)}
      ${valueMapEditor(obj, path)}
      ${textInput(obj, 'itemName', 'Array item name', path)}
      ${selectInput(obj, 'itemType', 'Array item type', ['string', 'int', 'boolean', 'object'], path)}
      ${columnsEditor(obj, path)}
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
      ${textInput(obj, 'name', 'Name', path)}
      ${textInput(obj, 'label', 'Label', path)}
      ${selectInput(obj, 'type', 'Type', ['string', 'password', 'int', 'long', 'boolean', 'double'], path)}
      ${textInput(obj, 'default', 'Default', path)}
      ${textInput(obj, 'tooltip', 'Tooltip', path)}
      ${selectInput(obj, 'tab', 'Tab', ['general', 'advanced'], path)}
      ${checkInput(obj, 'moduleProperty', 'Module property', path)}
      ${listInput(obj, 'enum', 'Enum values', path)}
      ${selectInput(obj, 'control', 'Control', ['text', 'password', 'combo', 'checkbox', 'radio'], path)}
      ${textInput(obj, 'resourceType', 'Resource type (QName)', path)}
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
      (m.activities ||= []).push({ name: 'NewActivity', kind: 'sync', schema: 'inline', input: [], output: [], fault: [] });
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
      parts.push(`<div class="pv-section"><div class="pv-title">Shared Resource: ${esc(sr.displayName)}</div>`);
      for (const sec of sr.sections || []) {
        parts.push(`<div class="pv-title" style="background:#f7f8fa">${esc(sec.name)}</div><div class="pv-fields">`);
        for (const f of sec.fields) {
          const badges = [];
          for (const [key, label] of [['visibleWhen', 'visible'], ['enabledWhen', 'enabled'], ['requiredWhen', 'required']]) {
            if (f[key]) badges.push(`<span class="pv-badge rule">${label} when ${esc(ruleText(f[key]))}</span>`);
          }
          if (f.readOnly) badges.push('<span class="pv-badge">read only</span>');
          if (f.group) badges.push(`<span class="pv-badge">group ${esc(f.group.label || f.group.name)}</span>`);
          parts.push(`<div class="pv-row"><span class="pv-label">${esc(f.label)}</span>
            <span class="pv-control">${esc(f.control)}</span>${badges.join('')}</div>`);
        }
        parts.push('</div>');
      }
      parts.push('</div>');
    }
    for (const a of p.activities || []) {
      const tabs = ['General', 'Advanced', 'Input Editor', 'Output Editor']
        .map((t, i) => `<span class="pv-tab${i === 0 ? ' active' : ''}">${t}</span>`).join('');
      const rows = [['Input', a.input], ['Output', a.output], ['Fault', a.fault], ['Properties', a.properties]]
        .map(([label, list]) => `<div class="pv-row"><span class="pv-label">${label}</span>
          <span class="pv-control">${esc((list || []).join(', ') || 'none')}</span></div>`).join('');
      parts.push(`<div class="pv-section pv-activity"><div class="pv-title">Activity: ${esc(a.name)}
        <span class="pv-badge">${esc(a.kind)}</span></div>
        <div class="pv-tabs">${tabs}</div><div class="pv-fields">${rows}</div></div>`);
    }
    return parts.join('');
  }

  async function openPreview() {
    const out = await api('/api/render', { model: S.model });
    if (!out.ok) { setStatus(out.error, true); return; }
    $('preview-body').innerHTML = renderPreview(out.preview);
    $('preview-modal').classList.remove('hidden');
  }

  // ---------- wiring ----------

  $('tree').addEventListener('click', (e) => {
    const add = e.target.closest('[data-add]');
    if (add) { addNode(add.dataset.add, add.dataset); return; }
    const item = e.target.closest('.tree-item');
    if (item) {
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
    if (rm) removeNode(JSON.parse(rm.dataset.remove));
  });

  $('btn-apply').addEventListener('click', async () => {
    const text = $('yaml').value;
    const parsed = await api('/api/parse', { yaml: text });
    if (!parsed.ok) { setStatus(parsed.error, true); return; }
    S.model = parsed.model;
    S.yaml = text;
    setStatus('valid');
    renderAll();
  });

  $('btn-save').addEventListener('click', async () => {
    const out = await api('/api/save', { yaml: $('yaml').value });
    setStatus(out.ok ? `saved ${out.path}` : out.error, !out.ok);
  });

  $('btn-preview').addEventListener('click', openPreview);
  $('btn-close-preview').addEventListener('click', () => $('preview-modal').classList.add('hidden'));

  loadState().catch((e) => setStatus(String(e), true));
})();
