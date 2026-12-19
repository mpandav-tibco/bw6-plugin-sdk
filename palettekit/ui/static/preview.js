/* Preview rendering: approximate Studio UI and markdown reference. */

import { esc } from './api.js';
import { icon } from './tree.js';

export function ruleText(rule) {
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

export function renderPreview(p) {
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
    const customTabs = (a.customTabs || []).map((t) => [t.name, t.label || t.name]);
    const tabs = [['general', 'General'], ['advanced', 'Advanced'], ...customTabs, ['input', 'Input Editor'], ['output', 'Output Editor']]
      .map(([key, label], n) => `<span class="pv-tab${n === 0 ? ' active' : ''}" data-act="${i}" data-tab="${key}">${label}</span>`).join('');
    parts.push(`<div class="pv-section pv-activity"><div class="pv-title">${icon((a.kind === 'starter' || a.kind === 'signalin') ? 'starter' : 'activity')} Activity: ${esc(a.name)}
      <span class="pv-badge">${esc(a.kind)}</span></div>
      <div class="pv-tabs">${tabs}</div>
      <div class="pv-fields" id="pv-act-${i}">${activityBody(a, 'general')}</div></div>`);
  });
  return parts.join('');
}

export function ruleMatches(rule, byName) {
  if (!rule || typeof rule !== 'object' || !rule.field) return true;
  const value = String(byName[rule.field]?.default ?? '');
  // Exact string comparison, like the generated Studio code
  // ("expected".equals(actual) / Arrays.asList(...).contains(actual)) - one
  // comparator for equals, notEquals and in so they can never disagree.
  const same = (a, b) => String(a) === String(b);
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
      ${p.control ? `<span class="pv-badge">${esc(p.control)}</span>` : ''}
      ${p.valuesFrom ? '<span class="pv-badge">values</span>' : ''}
      ${p.moduleProperty ? '<span class="pv-mp" title="module property">MP</span>' : ''}</td></tr>`).join('')}</table>`;
}

function schemaImportNote(ref) {
  return ref ? `<div class="hint">Imported from ${esc(ref.file || '')} (${esc(ref.element || ref.message || '')})</div>` : '';
}

export function activityBody(a, tab) {
  if (tab === 'input') return schemaImportNote(a.inputSchema) + schemaTable(a.input || []);
  if (tab === 'output') {
    return schemaImportNote(a.outputSchema) + schemaTable(a.output || [])
      + (((a.fault || []).length || a.faultSchema)
        ? '<div class="hint" style="margin-top:8px">Fault</div>' + schemaImportNote(a.faultSchema) + schemaTable(a.fault || [])
        : '');
  }
  return propertyTable((a.properties || []).filter((p) => (p.tab || 'general') === tab));
}

export function renderMarkdown(md) {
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
    // The current line is not a heading, fence or table row (those were
    // handled above), so it always starts a paragraph. Seeding it keeps a
    // line like "#text" or "##### five" from looping forever.
    const para = [line];
    i++;
    while (i < lines.length && lines[i].trim() !== '' && !/^(#|\||```)/.test(lines[i])) {
      para.push(lines[i]);
      i++;
    }
    out.push(`<p>${inline(para.join(' '))}</p>`);
  }
  return `<div class="md">${out.join('')}</div>`;
}
