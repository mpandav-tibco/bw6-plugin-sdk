/* DOM smoke test for the designer frontend, run with: node tests/js/smoke.test.cjs */
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { JSDOM } = require('jsdom');

const root = path.resolve(__dirname, '..', '..');
const html = fs.readFileSync(path.join(root, 'palettekit/ui/static/index.html'), 'utf8');
const appFile = path.join(root, 'palettekit/ui/static/app.js');

const MODEL = {
  palette: { name: 'T', displayName: 'T' },
  sharedResources: [{
    name: 'C', displayName: 'C',
    fields: [{ name: 'f', type: 'string', label: 'F', section: 'S' }],
  }],
  activities: [{ name: 'A', kind: 'sync', input: [{ name: 'i', type: 'string' }] }],
};

const RENDERED_YAML = 'palette:\n  name: T\n  displayName: Edited\n';

function mockFetch() {
  const calls = [];
  const fetch = async (url, opts = {}) => {
    calls.push({ url, body: opts.body ? JSON.parse(opts.body) : null });
    let data = { ok: true };
    if (url === '/api/state') {
      data = { path: '/tmp/palette.yaml', yaml: 'palette:\n  name: T\n', model: MODEL, ok: true, error: '' };
    } else if (url === '/api/schema') {
      data = { ok: true, schema: {} };
    } else if (url === '/api/config') {
      data = { ok: true, bwHome: '' };
    } else if (url === '/api/job') {
      data = { running: false, log: '' };
    } else if (url === '/api/render') {
      data = { ok: true, yaml: RENDERED_YAML, preview: { palette: 'T', sharedResources: [], activities: [] } };
    } else if (url === '/api/save') {
      data = { ok: true, path: '/tmp/palette.yaml' };
    }
    return { json: async () => data };
  };
  return { fetch, calls };
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 25));

(async () => {
  const dom = new JSDOM(html, { url: 'http://127.0.0.1:8765/' });
  global.window = dom.window;
  global.document = dom.window.document;
  global.localStorage = dom.window.localStorage;
  const { fetch, calls } = mockFetch();
  global.fetch = fetch;

  // jsdom does not execute type="module" scripts, so import the entry module
  // ourselves after installing the DOM globals it expects.
  await import(pathToFileURL(appFile).href);
  await tick();

  const tree = document.getElementById('tree');
  const items = tree.querySelectorAll('.tree-item');
  assert.ok(items.length >= 2, 'tree renders palette and resource items');
  assert.ok(tree.textContent.includes('C'), 'shared resource appears in the tree');

  // select the shared-resource field and edit it through the form
  const fieldItem = [...items].find((el) =>
    el.dataset.path === JSON.stringify(['sharedResources', 0, 'fields', 0]));
  assert.ok(fieldItem, 'field node exists in the tree');
  fieldItem.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  await tick();

  const labelInput = document.querySelector('#form [data-key="label"]');
  assert.ok(labelInput, 'field form renders the label editor');
  labelInput.value = 'Edited';
  labelInput.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  await tick();

  const renderCall = calls.find((c) => c.url === '/api/render');
  assert.ok(renderCall, 'form edit calls /api/render');
  assert.strictEqual(renderCall.body.model.sharedResources[0].fields[0].label, 'Edited');
  assert.strictEqual(document.getElementById('yaml').value, RENDERED_YAML,
    'YAML pane reflects the serialized model');

  // save the YAML currently in the editor
  document.getElementById('yaml').value = RENDERED_YAML;
  document.getElementById('btn-save').click();
  await tick();
  const saveCall = calls.find((c) => c.url === '/api/save');
  assert.ok(saveCall, 'save posts to /api/save');
  assert.strictEqual(saveCall.body.yaml, RENDERED_YAML);

  console.log('frontend smoke test: OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
