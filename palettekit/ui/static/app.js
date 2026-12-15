/* PaletteKit Designer - descriptor editor.
   YAML is the source of truth: form edits update the model, the server
   serializes it, and the YAML pane shows exactly what will be saved. */

import { api, esc, setStatus } from './api.js';
import { resolve } from './model.js';
import { renderTree } from './tree.js';
import { renderForm, onFormChange } from './form.js';
import { renderPreview, activityBody, renderMarkdown } from './preview.js';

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

function resolveParent(path) {
  return resolve(S.model, path.slice(0, -1));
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

function renderAll() {
  $('tree').innerHTML = renderTree(S.model, S.sel, S.collapsed);
  $('form').innerHTML = renderForm(S.model, S.sel, S.schema);
}

// ---------- edits ----------

async function addNode(kind, dataset) {
  const m = S.model;
  if (kind === 'sr') {
    (m.sharedResources ||= []).push({ name: 'NewResource', displayName: 'New Resource', fields: [] });
    S.sel = ['sharedResources', m.sharedResources.length - 1];
  } else if (kind === 'activity') {
    const starter = dataset.kind === 'starter';
    const signalin = dataset.kind === 'signalin';
    (m.activities ||= []).push({
      name: starter ? 'NewStarter' : signalin ? 'NewSignalIn' : 'NewActivity',
      kind: starter ? 'starter' : signalin ? 'signalin' : 'sync',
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
  } else if (['properties', 'customTabs', 'input', 'output', 'fault'].includes(kind)) {
    const i = Number(dataset.act);
    const act = (m.activities || [])[i];
    if (!act) return;
    const item = kind === 'customTabs'
      ? { name: 'CustomTab' }
      : kind === 'properties'
        ? { name: 'newProperty', label: 'New Property' }
        : { name: 'newField', type: 'string' };
    (act[kind] ||= []).push(item);
    S.sel = ['activities', i, kind, act[kind].length - 1];
  } else if (kind === 'column') {
    const path = JSON.parse(dataset.path);
    const field = resolve(S.model, path);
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
    $('tree').innerHTML = renderTree(S.model, S.sel, S.collapsed);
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
  if (el.dataset && el.dataset.key) onFormChange(el, { model: S.model, syncModel, renderAll });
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
  yamlEditor = window.CodeMirror.fromTextArea($('yaml'), {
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
