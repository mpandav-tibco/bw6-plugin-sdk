/* Behavior tests for the designer form module, run with: node tests/js/form.test.cjs */
const assert = require('assert');
const path = require('path');
const { pathToFileURL } = require('url');
const { JSDOM } = require('jsdom');

const root = path.resolve(__dirname, '..', '..');
const formFile = path.join(root, 'palettekit/ui/static/form.js');
const apiFile = path.join(root, 'palettekit/ui/static/api.js');

// A small stand-in for palettekit/descriptor_schema.py: only the $defs the
// form module consults, with the same $ref/$defs shape as the real schema.
const SCHEMA = {
  $defs: {
    field: {
      properties: {
        name: { type: 'string' },
        type: { enum: ['string', 'int', 'boolean'] },
        optional: { type: 'boolean' },
        priority: { type: 'integer' },
        enum: { type: 'array' },
        moduleProperty: { type: 'boolean' },
        visibleWhen: { $ref: '#/$defs/rule' },
        enabledWhen: { $ref: '#/$defs/rule' },
        requiredWhen: { $ref: '#/$defs/rule' },
        validation: { $ref: '#/$defs/validation' },
        group: { $ref: '#/$defs/group' },
        valueMap: { $ref: '#/$defs/valueMap' },
        columns: { type: 'array' },
      },
    },
    property: {
      properties: {
        name: { type: 'string' },
        label: { type: 'string' },
        type: { enum: ['string', 'boolean'] },
        tab: { type: 'string' },
        valuesFrom: { $ref: '#/$defs/valueSource' },
        validation: { $ref: '#/$defs/validation' },
      },
    },
    column: {
      properties: {
        name: { type: 'string' },
        label: { type: 'string' },
        width: { type: 'integer' },
        editor: { enum: ['text', 'checkbox'] },
      },
    },
    customTab: {
      properties: { name: { type: 'string' }, label: { type: 'string' } },
    },
    rule: {
      properties: {
        field: { type: 'string' },
        equals: { type: 'string' },
        notEquals: { type: 'string' },
        in: { type: 'array' },
      },
    },
    validation: {
      properties: { min: { type: 'integer' }, max: { type: 'integer' }, regex: { type: 'string' } },
    },
    group: { properties: { name: { type: 'string' }, label: { type: 'string' } } },
    valueMap: { properties: { field: { type: 'string' }, map: { type: 'object' } } },
    valueSource: { properties: { field: { type: 'string' }, values: { type: 'array' } } },
  },
};

(async () => {
  const { renderForm, onFormChange } = await import(pathToFileURL(formFile).href);
  const { esc } = await import(pathToFileURL(apiFile).href);

  const attrPath = (p) => `data-path='${esc(JSON.stringify(p))}'`;

  // ---------- nothing selected ----------

  assert.strictEqual(renderForm({}, ['palette', 'missing'], {}), '<h2>Nothing selected</h2>',
    'a path that resolves to nothing renders the empty state');
  assert.strictEqual(renderForm({ palette: { name: 'T' } }, ['palette', 'name'], {}),
    '<h2>Nothing selected</h2>', 'a primitive node has no form');

  // ---------- palette / demo ----------

  const paletteHtml = renderForm(
    { palette: { name: 'T', displayName: 'T <&>', icon: 'i.png' } }, ['palette'], {});
  assert.ok(paletteHtml.includes('<h2>Palette</h2>'));
  for (const key of ['name', 'displayName', 'package', 'namespace', 'version', 'provider', 'icon']) {
    assert.ok(paletteHtml.includes(`${attrPath(['palette'])} data-key="${key}" data-type="text"`),
      `palette renders the ${key} editor`);
  }
  assert.ok(paletteHtml.includes('value="T &lt;&amp;&gt;"'), 'field values are escaped');
  assert.ok(paletteHtml.includes('value="i.png"'));
  assert.ok(paletteHtml.includes('placeholder=""'), 'empty placeholders are still rendered');
  assert.ok(paletteHtml.includes('PNG relative to palette.yaml (32x32 recommended)'), 'icon hint');

  const demoHtml = renderForm({ demo: { appDir: '/apps/demo' } }, ['demo'], {});
  assert.ok(demoHtml.includes('<h2>Demo application</h2>'));
  assert.ok(demoHtml.includes(`${attrPath(['demo'])} data-key="appDir" data-type="text" value="/apps/demo"`));

  // ---------- shared resource ----------

  const srPath = ['sharedResources', 0];
  const srHtml = renderForm(
    { sharedResources: [{ name: 'C', displayName: 'Conn', abstract: true, extends: 'Base' }] }, srPath, {});
  assert.ok(srHtml.includes('<h2>Shared Resource</h2>'));
  assert.ok(srHtml.includes('data-key="abstract" data-type="bool" checked'), 'true booleans are checked');
  assert.ok(srHtml.includes('Single parent shared resource (template) to inherit fields from'));
  assert.ok(srHtml.includes('data-add="field" data-sr="0"'), 'add-field button carries the resource index');
  assert.ok(srHtml.includes(`data-remove='${esc(JSON.stringify(srPath))}'`), 'remove button carries the path');

  const srPlain = renderForm({ sharedResources: [{ name: 'C' }] }, srPath, {});
  assert.ok(!srPlain.includes('data-key="abstract" data-type="bool" checked'),
    'false booleans are not checked');

  // ---------- shared-resource field, driven by the schema ----------

  const fieldPath = ['sharedResources', 0, 'fields', 0];
  const field = {
    name: 'f', type: 'boolean', optional: true, priority: 5, enum: ['a', 'b'],
    moduleProperty: false,
    visibleWhen: { field: 'mode', equals: 'x' },
    validation: { min: 1 },
    columns: [{ name: 'c1', width: 100 }],
  };
  const fieldHtml = renderForm({ sharedResources: [{ fields: [field] }] }, fieldPath, SCHEMA);
  assert.ok(fieldHtml.includes('<h2>Shared-resource field</h2>'));
  assert.ok(fieldHtml.includes('<option value="boolean" selected>boolean</option>'),
    'enum properties become selects with the current value selected');
  assert.ok(fieldHtml.includes('data-key="optional" data-type="bool" checked'));
  assert.ok(fieldHtml.includes('data-key="priority" data-type="number" value="5"'),
    'integer properties become number inputs');
  assert.ok(fieldHtml.includes('data-key="enum" data-type="list" value="a, b"'),
    'array properties become comma-separated list inputs');
  assert.ok(!fieldHtml.includes('data-key="moduleProperty" data-type="bool" checked'));
  assert.ok(fieldHtml.includes('data-key="tooltip" data-type="text"'),
    'keys without schema entries fall back to text inputs');
  assert.ok(fieldHtml.includes('data-key="field" data-type="text" data-sub="visibleWhen"'));
  assert.ok(fieldHtml.includes('data-key="equals" data-type="text" data-sub="visibleWhen"'),
    'object editors render the referenced $defs properties');
  assert.ok(fieldHtml.includes('<span>Visible when</span>'));
  assert.ok(fieldHtml.includes('data-key="min" data-type="number" data-sub="validation"'));
  assert.ok(fieldHtml.includes('data-key="map" data-type="pairs" data-sub="valueMap"'),
    'object-typed sub-properties become key=value pair inputs');
  assert.ok(fieldHtml.includes('<span>Column 1</span>'));
  assert.ok(fieldHtml.includes('data-add="column"'));
  assert.ok(fieldHtml.includes(`data-remove='${esc(JSON.stringify([...fieldPath, 'columns', 0]))}'`));
  assert.ok(fieldHtml.includes('data-key="width" data-type="number" value="100"'),
    'column editors use $defs.column');
  assert.ok(fieldHtml.includes(`data-remove='${esc(JSON.stringify(fieldPath))}'`), 'remove-field button');

  const emptyColumns = renderForm(
    { sharedResources: [{ fields: [{ name: 'rows', type: 'array', columns: [] }] }] }, fieldPath, SCHEMA);
  assert.ok(emptyColumns.includes('No column definitions yet.'));
  assert.ok(emptyColumns.includes('data-add="column"'), 'array fields can still add a column');

  const noTable = renderForm(
    { sharedResources: [{ fields: [{ name: 's', type: 'string' }] }] }, fieldPath, SCHEMA);
  assert.ok(!noTable.includes('Table columns'), 'non-array fields without columns get no table editor');

  // ---------- activity ----------

  const actPath = ['activities', 0];
  const activity = {
    name: 'A', kind: 'async', schema: 'dynamic',
    properties: [{}, {}], customTabs: [{}], input: [{}], output: [], fault: [],
    inputSchema: { file: 'in.xsd', element: 'Req' },
  };
  const actHtml = renderForm({ activities: [activity] }, actPath, {});
  assert.ok(actHtml.includes('<h2>Activity</h2>'));
  assert.ok(actHtml.includes('<option value="async" selected>async</option>'));
  assert.ok(actHtml.includes('<option value="dynamic" selected>dynamic</option>'));
  assert.ok(actHtml.replace(/\s+/g, ' ').includes('2 properties, 1 custom tabs, 1 inputs, 0 outputs, 0 faults'));
  assert.ok(actHtml.includes('input imported from in.xsd (Req)'),
    'imported schema refs are called out as read-only');
  assert.ok(!actHtml.includes('data-key="abstract" data-type="bool" checked'));
  assert.ok(actHtml.includes(`data-remove='${esc(JSON.stringify(actPath))}'`));

  // ---------- custom tab / property / schema field ----------

  const tabHtml = renderForm(
    { activities: [{ customTabs: [{ name: 'cfg', label: 'Config' }] }] },
    ['activities', 0, 'customTabs', 0], SCHEMA);
  assert.ok(tabHtml.includes('<h2>Custom tab</h2>'));
  assert.ok(tabHtml.includes('data-key="name" data-type="text" value="cfg"'));
  assert.ok(tabHtml.includes('Section.java'), 'the hand-written section hint is shown');

  const propHtml = renderForm(
    { activities: [{ properties: [{ name: 'p', label: 'P', type: 'boolean', tab: 'advanced', valuesFrom: { field: 'x' }, columns: [{ name: 'c' }] }] }] },
    ['activities', 0, 'properties', 0], SCHEMA);
  assert.ok(propHtml.includes('<h2>Property</h2>'));
  assert.ok(propHtml.includes('<option value="boolean" selected>boolean</option>'));
  assert.ok(propHtml.includes('data-key="field" data-type="text" data-sub="valuesFrom"'));
  assert.ok(propHtml.includes('Table columns'), 'property columns use the same table editor');

  const sfHtml = renderForm(
    { activities: [{ input: [{ name: 'in1', type: 'int', optional: true, enum: ['x', 'y'], itemName: 'item', itemType: 'string' }] }] },
    ['activities', 0, 'input', 0], {});
  assert.ok(sfHtml.includes('<h2>Schema field</h2>'));
  assert.ok(sfHtml.includes('<option value="int" selected>int</option>'));
  assert.ok(sfHtml.includes('data-key="optional" data-type="bool" checked'));
  assert.ok(sfHtml.includes('data-key="enum" data-type="list" value="x, y"'));
  assert.ok(sfHtml.includes('<option value="string" selected>string</option>'), 'item type is selected');
  assert.ok(sfHtml.includes(`data-remove='${esc(JSON.stringify(['activities', 0, 'input', 0]))}'`));

  // ---------- generic fallback ----------

  const genericHtml = renderForm(
    { documentation: { name: '<Doc>', links: [{ label: 'x' }] } }, ['documentation'], {});
  assert.ok(genericHtml.includes('<h2>&lt;Doc&gt;</h2>'), 'generic nodes use the escaped node title');
  assert.ok(genericHtml.includes('<pre>'), 'generic nodes dump their JSON');
  assert.ok(genericHtml.includes('&quot;links&quot;'));

  // ---------- edits ----------

  async function change(model, dataset, props = {}) {
    const calls = [];
    const el = { dataset, value: '', checked: false, ...props };
    await onFormChange(el, {
      model,
      syncModel: async () => { calls.push('sync'); },
      renderAll: () => { calls.push('render'); },
    });
    return calls;
  }

  let m = { palette: { name: 'T' } };
  let calls = await change(m, { path: JSON.stringify(['palette']), key: 'name', type: 'text' }, { value: 'New' });
  assert.strictEqual(m.palette.name, 'New');
  assert.deepStrictEqual(calls, ['sync', 'render'], 'an edit syncs the model, then rerenders');

  m = { palette: { name: 'T', displayName: 'X' } };
  await change(m, { path: JSON.stringify(['palette']), key: 'displayName', type: 'text' }, { value: '' });
  assert.ok(!('displayName' in m.palette), 'empty text removes the key');

  m = { palette: {} };
  await change(m, { path: JSON.stringify(['palette']), key: 'flag', type: 'bool' }, { checked: true });
  assert.strictEqual(m.palette.flag, true);
  await change(m, { path: JSON.stringify(['palette']), key: 'flag', type: 'bool' }, { checked: false });
  assert.strictEqual(m.palette.flag, false, 'unchecked booleans are stored as false, not removed');

  m = { palette: {} };
  await change(m, { path: JSON.stringify(['palette']), key: 'n', type: 'number' }, { value: '42' });
  assert.strictEqual(m.palette.n, 42, 'numbers are converted');
  await change(m, { path: JSON.stringify(['palette']), key: 'n', type: 'number' }, { value: '' });
  assert.ok(!('n' in m.palette), 'an empty number removes the key');

  m = { palette: {} };
  await change(m, { path: JSON.stringify(['palette']), key: 'tags', type: 'list' }, { value: ' a, b ,, c ' });
  assert.deepStrictEqual(m.palette.tags, ['a', 'b', 'c'], 'lists are trimmed and emptied entries dropped');
  await change(m, { path: JSON.stringify(['palette']), key: 'tags', type: 'list' }, { value: ' , ' });
  assert.ok(!('tags' in m.palette), 'an empty list removes the key');

  m = { palette: {} };
  await change(m, { path: JSON.stringify(['palette']), key: 'map', type: 'pairs' },
    { value: 'A=1, B = two, broken, =skip' });
  assert.deepStrictEqual(m.palette.map, { A: '1', B: 'two' }, 'pairs are split on the first =');
  await change(m, { path: JSON.stringify(['palette']), key: 'map', type: 'pairs' }, { value: ' ' });
  assert.ok(!('map' in m.palette), 'an empty pair map removes the key');

  const fieldP = JSON.stringify(['sharedResources', 0, 'fields', 0]);
  m = { sharedResources: [{ fields: [{ visibleWhen: { field: 'mode' } }] }] };
  await change(m, { path: fieldP, key: 'visibleWhen', sub: 'field', type: 'text' }, { value: '' });
  assert.deepStrictEqual(m.sharedResources[0].fields[0], {},
    'emptied sub-objects are pruned all the way up');

  m = { sharedResources: [{ fields: [{}] }] };
  await change(m, { path: fieldP, key: 'visibleWhen', sub: 'field', type: 'text' }, { value: 'mode' });
  assert.deepStrictEqual(m.sharedResources[0].fields[0], { visibleWhen: { field: 'mode' } },
    'sub-values create their container');

  m = { sharedResources: [{ fields: [{ visibleWhen: 'stale' }] }] };
  await change(m, { path: fieldP, key: 'visibleWhen', sub: 'field', type: 'text' }, { value: 'mode' });
  assert.deepStrictEqual(m.sharedResources[0].fields[0], { visibleWhen: { field: 'mode' } },
    'a non-object container is replaced');

  m = { palette: {} };
  calls = await change(m, { path: JSON.stringify(['palette', 'missing']), key: 'x', type: 'text' }, { value: 'v' });
  assert.deepStrictEqual(calls, [], 'editing a missing node is a no-op');
  assert.deepStrictEqual(m, { palette: {} });

  m = { palette: { name: 'T' } };
  calls = await change(m, { path: JSON.stringify(['palette', 'name']), key: 'name', type: 'text' }, { value: 'v' });
  assert.deepStrictEqual(calls, [], 'editing a primitive node is a no-op');
  assert.strictEqual(m.palette.name, 'T');

  m = { palette: {} };
  await change(m, { path: JSON.stringify(['palette']), key: 'w', type: 'weird' }, { value: 'plain' });
  assert.strictEqual(m.palette.w, 'plain', 'unknown input types fall back to text');

  // A real DOM input from the rendered form drives the same handler.
  const domModel = { palette: { name: 'T' } };
  const dom = new JSDOM(`<div id="form">${renderForm(domModel, ['palette'], {})}</div>`);
  const input = dom.window.document.querySelector('#form [data-key="displayName"]');
  assert.ok(input, 'the rendered form parses as HTML with the expected input');
  input.value = 'Shown';
  const seen = [];
  await onFormChange(input, {
    model: domModel,
    syncModel: async () => seen.push('sync'),
    renderAll: () => seen.push('render'),
  });
  assert.strictEqual(domModel.palette.displayName, 'Shown', 'data attributes round-trip through the DOM');
  assert.deepStrictEqual(seen, ['sync', 'render']);

  console.log('form tests: OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
