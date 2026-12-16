/* Form view: primitives, per-node editors and form edit handlers. */

import { esc } from './api.js';
import { resolve, kindOf, nodeTitle } from './model.js';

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

function columnsEditor(obj, path, schema) {
  if (obj?.type !== 'array' && obj?.control !== 'table' && !Array.isArray(obj?.columns)) return '';
  const cols = Array.isArray(obj.columns) ? obj.columns : [];
  const rows = cols.map((c, i) => {
    const p = [...path, 'columns', i];
    return `<div class="subgroup"><div class="sg-title"><span>Column ${i + 1}</span>
        <button data-remove='${esc(JSON.stringify(p))}' class="mini">remove</button></div>
      ${Object.keys(schema?.$defs?.column?.properties || {}).map((k) => autoInput(c, k, p, 'column', undefined, schema)).join('')}
    </div>`;
  }).join('');
  return `<div class="subgroup"><div class="sg-title"><span>Table columns</span>
      <button data-add="column" data-path='${esc(JSON.stringify(path))}' class="mini">add column</button></div>
    ${rows || '<div class="hint">No column definitions yet.</div>'}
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
    ${textInput(obj, 'provider', 'Provider', path)}
    ${textInput(obj, 'icon', 'Icon', path, { hint: 'PNG relative to palette.yaml (32x32 recommended)' })}`;
}

function demoForm(obj, path) {
  return `<h2>Demo application</h2>${textInput(obj, 'appDir', 'Application directory', path)}`;
}

function srForm(obj, path) {
  const idx = path[1];
  return `<h2>Shared Resource</h2>
    ${textInput(obj, 'name', 'Name', path)}
    ${textInput(obj, 'displayName', 'Display name', path)}
    ${textInput(obj, 'extends', 'Extends', path, { hint: 'Single parent shared resource (template) to inherit fields from' })}
    ${checkInput(obj, 'abstract', 'Abstract (template only, not generated)', path)}
    ${textInput(obj, 'icon', 'Icon', path, { hint: 'PNG relative to palette.yaml (32x32 recommended)' })}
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
  'moduleProperty', 'enum', 'control', 'fileExtensions', 'fileDialogTitle',
  'activityFilter', 'resourceType'];

function prettyLabel(key) {
  return key.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toUpperCase());
}

function autoInput(obj, key, path, defName, sub, schema) {
  const prop = schema?.$defs?.[defName]?.properties?.[key];
  const label = prettyLabel(key);
  const opts = { sub };
  if (prop?.enum) return selectInput(obj, key, label, prop.enum, path, opts);
  if (prop?.type === 'boolean') return checkInput(obj, key, label, path, opts);
  if (prop?.type === 'integer') return numInput(obj, key, label, path, opts);
  if (prop?.type === 'array') return listInput(obj, key, label, path, opts);
  if (prop?.type === 'object') return pairsInput(obj, key, label, path, opts);
  return textInput(obj, key, label, path, opts);
}

function objectEditor(obj, key, path, label, schema) {
  const prop = schema?.$defs?.field?.properties?.[key]
    || schema?.$defs?.property?.properties?.[key];
  const ref = String(prop?.$ref || '').split('/').pop();
  const def = schema?.$defs?.[ref];
  if (!def?.properties) return '';
  const value = obj?.[key] && typeof obj[key] === 'object' ? obj[key] : {};
  return `<div class="subgroup"><div class="sg-title"><span>${esc(label || prettyLabel(key))}</span></div>
    ${Object.keys(def.properties).map((sub) => autoInput(value, sub, path, ref, key, schema)).join('')}
  </div>`;
}

function srFieldForm(obj, path, schema) {
  const rows = FIELD_KEYS.map((key) => autoInput(obj, key, path, 'field', undefined, schema));
  rows.push(
    objectEditor(obj, 'visibleWhen', path, 'Visible when', schema),
    objectEditor(obj, 'enabledWhen', path, 'Enabled when', schema),
    objectEditor(obj, 'requiredWhen', path, 'Required when', schema),
    objectEditor(obj, 'validation', path, undefined, schema),
    objectEditor(obj, 'group', path, undefined, schema),
    objectEditor(obj, 'valueMap', path, undefined, schema),
    columnsEditor(obj, path, schema),
  );
  return `<h2>Shared-resource field</h2>${rows.join('')}
    <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove field</button></div>`;
}

function activityForm(obj, path) {
  const idx = path[1];
  return `<h2>Activity</h2>
    ${textInput(obj, 'name', 'Name', path)}
    ${textInput(obj, 'description', 'Description', path)}
    ${selectInput(obj, 'kind', 'Kind', ['sync', 'async', 'starter', 'signalin'], path)}
    ${selectInput(obj, 'schema', 'Schema', ['inline', 'dynamic'], path)}
    ${textInput(obj, 'resource', 'Shared resource', path)}
    ${textInput(obj, 'extends', 'Extends', path, { hint: 'Single parent activity (template) to inherit properties and schema from' })}
    ${checkInput(obj, 'abstract', 'Abstract (template only, not generated)', path)}
    ${textInput(obj, 'runtimeTemplate', 'Runtime template', path)}
    ${textInput(obj, 'icon', 'Icon', path, { hint: 'PNG relative to palette.yaml (32x32 recommended)' })}
    <div class="hint">${(obj.properties || []).length} properties, ${(obj.customTabs || []).length} custom tabs, ${(obj.input || []).length} inputs,
      ${(obj.output || []).length} outputs, ${(obj.fault || []).length} faults</div>
    ${['input', 'output', 'fault'].map((sub) => {
      const ref = obj[`${sub}Schema`];
      return ref ? `<div class="hint">${esc(sub)} imported from ${esc(ref.file || '')} (${esc(ref.element || ref.message || '')}) - edit the schema file; the fields are read-only here.</div>` : '';
    }).join('')}
    <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove activity</button></div>`;
}

function customTabForm(obj, path, schema) {
  return `<h2>Custom tab</h2>
    ${autoInput(obj, 'name', path, 'customTab', undefined, schema)}
    ${autoInput(obj, 'label', path, 'customTab', undefined, schema)}
    <div class="hint">Hand-written section: logic/design/&lt;Activity&gt;${esc(obj.name || '')}Section.java becomes the tab UI; properties with this tab are model-only until you bind them there.</div>
    <div class="actions"><button data-remove='${esc(JSON.stringify(path))}'>Remove custom tab</button></div>`;
}

function propertyForm(obj, path, schema) {
  return `<h2>Property</h2>
    ${PROPERTY_KEYS.map((key) => autoInput(obj, key, path, 'property', undefined, schema)).join('')}
    ${objectEditor(obj, 'valuesFrom', path, 'Values from', schema)}
    ${objectEditor(obj, 'validation', path, 'Validation', schema)}
    ${columnsEditor(obj, path, schema)}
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

export function renderForm(model, sel, schema) {
  const path = sel;
  const obj = resolve(model, path);
  if (!obj || typeof obj !== 'object') return '<h2>Nothing selected</h2>';
  let body = '';
  switch (kindOf(path)) {
    case 'palette': body = paletteForm(obj, path); break;
    case 'demo': body = demoForm(obj, path); break;
    case 'sr': body = srForm(obj, path); break;
    case 'srfield': body = srFieldForm(obj, path, schema); break;
    case 'activity': body = activityForm(obj, path); break;
    case 'customtab': body = customTabForm(obj, path, schema); break;
    case 'property': body = propertyForm(obj, path, schema); break;
    case 'schemafield': body = schemaFieldForm(obj, path); break;
    default: body = `<h2>${esc(nodeTitle(model, path))}</h2><pre>${esc(JSON.stringify(obj, null, 2))}</pre>`;
  }
  return body;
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

export async function onFormChange(el, { model, syncModel, renderAll }) {
  const path = JSON.parse(el.dataset.path);
  const obj = resolve(model, path);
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
