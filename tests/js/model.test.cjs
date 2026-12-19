/* Behavior tests for the pure descriptor-model helpers, run with: node tests/js/model.test.cjs */
const assert = require('assert');
const path = require('path');
const { pathToFileURL } = require('url');

const root = path.resolve(__dirname, '..', '..');
const modelFile = path.join(root, 'palettekit/ui/static/model.js');

(async () => {
  const { resolve, kindOf, nodeTitle } = await import(pathToFileURL(modelFile).href);

  const model = {
    palette: { name: 'T' },
    sharedResources: [{
      name: 'Conn',
      fields: [{ name: 'f', label: 'F' }],
    }],
    activities: [{
      name: 'Act',
      input: [{ name: 'in' }],
      properties: [{ name: 'prop', label: 'Prop' }],
      customTabs: [{ name: 'tab', label: 'Tab' }],
    }],
    documentation: { name: 'Doc' },
  };

  // resolve walks a path and stops at the first missing segment.
  assert.strictEqual(resolve(model, []), model, 'empty path returns the model itself');
  assert.strictEqual(resolve(model, ['sharedResources', 0, 'fields', 0, 'label']), 'F');
  assert.strictEqual(resolve(model, ['sharedResources', 0, 'fields', 0]), model.sharedResources[0].fields[0]);
  assert.strictEqual(resolve(model, ['sharedResources', 7, 'name']), null, 'missing index returns null');
  assert.strictEqual(resolve(model, ['palette', 'nope', 'deeper']), null, 'missing key returns null');
  assert.strictEqual(resolve({ a: { b: null } }, ['a', 'b', 'c']), null, 'null in the path returns null');
  assert.strictEqual(resolve(model, ['activities', 0, 'input', 3]), undefined,
    'a missing final segment is undefined');

  // kindOf classifies tree paths so each node gets the right editor.
  assert.strictEqual(kindOf([]), 'palette', 'the root path is the palette');
  assert.strictEqual(kindOf(['palette']), 'palette');
  assert.strictEqual(kindOf(['demo']), 'demo');
  assert.strictEqual(kindOf(['sharedResources', 0]), 'sr');
  assert.strictEqual(kindOf(['sharedResources', 0, 'fields', 1]), 'srfield');
  assert.strictEqual(kindOf(['activities', 0]), 'activity');
  assert.strictEqual(kindOf(['activities', 0, 'customTabs', 0]), 'customtab');
  assert.strictEqual(kindOf(['activities', 0, 'properties', 0]), 'property');
  assert.strictEqual(kindOf(['activities', 0, 'input', 0]), 'schemafield');
  assert.strictEqual(kindOf(['activities', 0, 'output', 0]), 'schemafield');
  assert.strictEqual(kindOf(['documentation']), 'generic');

  // nodeTitle picks a human title based on the node kind and its content.
  assert.strictEqual(nodeTitle(model, []), 'Descriptor');
  assert.strictEqual(nodeTitle(model, ['palette']), 'Palette');
  assert.strictEqual(nodeTitle(model, ['sharedResources', 0]), 'Conn');
  assert.strictEqual(nodeTitle(model, ['sharedResources', 0, 'fields', 0]), 'F');
  assert.strictEqual(nodeTitle(model, ['activities', 0]), 'Act');
  assert.strictEqual(nodeTitle(model, ['activities', 0, 'properties', 0]), 'Prop');
  assert.strictEqual(nodeTitle(model, ['activities', 0, 'customTabs', 0]), 'Tab');
  assert.strictEqual(nodeTitle(model, ['documentation']), 'Doc');
  assert.strictEqual(nodeTitle(model, ['palette', 'name']), 'name',
    'primitive nodes fall back to the last key');

  // Fallbacks when the model lacks names and labels.
  assert.strictEqual(nodeTitle({ sharedResources: [{}] }, ['sharedResources', 0]), 'Shared Resource');
  assert.strictEqual(nodeTitle({ sharedResources: [{ fields: [{}] }] }, ['sharedResources', 0, 'fields', 0]), 'Field');
  assert.strictEqual(nodeTitle({ activities: [{}] }, ['activities', 0]), 'Activity');
  assert.strictEqual(nodeTitle({ activities: [{ properties: [{}] }] }, ['activities', 0, 'properties', 0]), 'Property');
  assert.strictEqual(nodeTitle({ activities: [{ customTabs: [{}] }] }, ['activities', 0, 'customTabs', 0]), 'Custom tab');
  assert.strictEqual(nodeTitle({ sharedResources: [{ displayName: 'DN', name: 'N' }] }, ['sharedResources', 0]), 'DN',
    'displayName wins over name');
  assert.strictEqual(nodeTitle({ documentation: { displayName: 'D' } }, ['documentation']), 'D');
  assert.strictEqual(nodeTitle({ documentation: {} }, ['documentation']), 'documentation');

  console.log('model tests: OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
