/* Behavior tests for the descriptor tree view, run with: node tests/js/tree.test.cjs */
const assert = require('assert');
const path = require('path');
const { pathToFileURL } = require('url');

const root = path.resolve(__dirname, '..', '..');
const treeFile = path.join(root, 'palettekit/ui/static/tree.js');

(async () => {
  const { icon, treeItem, groupHeader, renderTree } = await import(pathToFileURL(treeFile).href);

  // icon: known names get their own glyph, unknown names fall back to the field dot.
  assert.ok(icon('palette').startsWith('<span class="ico"><svg'));
  assert.ok(icon('palette').includes('<rect x="2" y="2"'), 'palette icon is the grid glyph');
  assert.ok(icon('activity').includes('<rect x="2.5" y="2.5"'), 'activity icon is the window glyph');
  assert.ok(icon('nope').includes('<circle cx="8" cy="8" r="2.2"'), 'unknown icon falls back to field');

  // treeItem: path, active state, level, badges and escaping.
  const item = treeItem('Mode', ['sharedResources', 0], ['sharedResources', 0],
    { icon: 'sr', badge: 'enum', level: 2 });
  assert.ok(item.includes('class="tree-item active lv2"'), 'selected path is active at its level');
  assert.ok(item.includes(`data-path='[&quot;sharedResources&quot;,0]'`), 'path is JSON in a data attribute');
  assert.ok(item.includes('title="Mode"'), 'title defaults to the label');
  assert.ok(item.includes('<span class="tree-label">Mode</span>'));
  assert.ok(item.includes('<span class="badge">enum</span>'));
  assert.ok(!item.includes('is-hidden'));

  const other = treeItem('Mode', ['sharedResources', 0], ['palette'], { level: 0 });
  assert.ok(other.includes('class="tree-item lv0"'), 'non-selected path is not active');
  assert.ok(!other.includes(' active'));

  const hidden = treeItem('<X>', ['a'], [], { hidden: true, title: 'a & b' });
  assert.ok(hidden.includes('is-hidden'), 'hidden nodes are flagged');
  assert.ok(hidden.includes('<span class="badge">hidden</span>'));
  assert.ok(hidden.includes('&lt;X&gt;'), 'labels are escaped');
  assert.ok(hidden.includes('title="a &amp; b"'), 'titles are escaped');

  assert.ok(treeItem('x', ['a', { b: 1 }], ['a', { b: 1 }]).includes(' active'),
    'active compares paths structurally, not by identity');

  // groupHeader: chevron follows the collapsed set; the add button carries its dataset.
  const open = groupHeader('Shared Resources', 'sharedResources', new Set());
  assert.ok(open.includes('\u25BE'), 'expanded group shows the down chevron');
  assert.ok(open.includes('data-toggle="sharedResources"'));
  assert.ok(open.includes('<span class="g-label">Shared Resources</span>'));
  assert.ok(!open.includes('<button'), 'no add button without opts.add');

  const closed = groupHeader('Fields', 'f', new Set(['f']),
    { add: 'field', addAttrs: 'data-sr="0"', level: 2 });
  assert.ok(closed.includes('\u25B8'), 'collapsed group shows the right chevron');
  assert.ok(closed.includes('class="tree-group lv2"'));
  assert.ok(closed.includes('<button data-add="field" data-sr="0" title="Add fields">+</button>'));

  // renderTree: the whole descriptor becomes grouped, navigable items.
  const model = {
    palette: { name: 'T' },
    demo: { appDir: '/demo' },
    sharedResources: [{
      name: 'C', displayName: 'Conn', extends: 'Base',
      fields: [
        { name: 'f1', label: 'F1', type: 'boolean', section: 'General' },
        { name: 'f2', type: 'string', enum: ['a'], section: 'Other' },
        { name: 'f3', resourceType: '{x}y', section: 'General', hidden: true },
      ],
    }, { name: 'D', abstract: true, fields: [] }, { name: 'E', fields: [] }],
    activities: [
      {
        name: 'A1', kind: 'sync',
        properties: [{ name: 'p1', type: 'int' }],
        input: [{ name: 'i1', type: 'string' }],
        output: [], fault: [],
      },
      { name: 'S1', kind: 'starter' },
      { name: 'SI1', kind: 'signalin' },
      { name: 'A2', kind: 'async', inputSchema: { file: 'in.xsd', element: 'Req' } },
    ],
  };
  const html = renderTree(model, ['sharedResources', 0], new Set());
  assert.ok(html.includes('<span class="tree-label">Palette</span>'));
  assert.ok(html.includes('<span class="badge">T</span>'), 'palette badge shows its name');
  assert.ok(html.includes('<span class="tree-label">Demo application</span>'));
  assert.ok(html.includes('<span class="g-label">Shared Resources</span>'));
  assert.ok(html.includes('<span class="tree-label">Conn</span>'));
  assert.ok(html.includes('<span class="badge">SR extends Base</span>'), 'extends is shown on the resource');
  assert.ok(html.includes('<span class="badge">SR abstract</span>'), 'abstract is shown on the resource');
  assert.ok(html.includes('<span class="badge">SR</span>'), 'plain resources get the SR badge');
  assert.ok(html.includes('<span class="g-label">General</span>'), 'fields are grouped by section');
  assert.ok(html.includes('<span class="g-label">Other</span>'));
  assert.ok(html.indexOf('General') < html.indexOf('F1'), 'section header precedes its fields');
  assert.ok(html.indexOf('Other') < html.indexOf('f2'), 'each section header precedes its fields');
  assert.ok(html.includes('<span class="badge">bool</span>'), 'boolean type badge');
  assert.ok(html.includes('<span class="badge">enum</span>'), 'enum badge wins over type');
  assert.ok(html.includes('<span class="badge">res</span>'), 'resource type badge');
  assert.ok(html.includes('<div class="tree-empty lv3">no fields</div>'), 'empty resources say so');
  assert.ok(html.includes('class="tree-item active lv1"'), 'selected resource is active');

  // Activities are split into regular activities, starters and signal-ins.
  assert.ok(html.indexOf('A1') < html.indexOf('A2'));
  assert.ok(html.indexOf('A2') < html.indexOf('Starters'), 'all regular activities come before starters');
  assert.ok(html.indexOf('Starters') < html.indexOf('S1'));
  assert.ok(html.indexOf('S1') < html.indexOf('Signal-In'));
  assert.ok(html.indexOf('Signal-In') < html.indexOf('SI1'));
  assert.ok(html.includes('<span class="badge">sync</span>'));
  assert.ok(html.includes('<span class="badge">starter</span>'));
  assert.ok(html.includes('<span class="badge">int</span>'), 'property badge from its type');
  assert.ok(html.includes('imported from in.xsd (Req) - read-only'),
    'imported schema refs are shown read-only');

  // Collapsing a group hides its children but keeps the header.
  const collapsedTree = renderTree(model, [], new Set(['sharedResources']));
  assert.ok(collapsedTree.includes('<span class="g-label">Shared Resources</span>'));
  assert.ok(collapsedTree.includes('\u25B8'), 'collapsed group header keeps its chevron');
  assert.ok(!collapsedTree.includes('Conn'), 'collapsed resource group hides resources');
  assert.ok(!collapsedTree.includes('F1'));

  const collapsedSection = renderTree(model, [], new Set(['sr:0:General']));
  assert.ok(!collapsedSection.includes('F1'), 'collapsed section hides its fields');
  assert.ok(collapsedSection.includes('f2'), 'other sections stay open');

  // Empty and malformed models still render the static groups.
  const empty = renderTree({}, [], new Set());
  assert.ok(empty.includes('<span class="tree-label">Palette</span>'));
  assert.ok(!empty.includes('class="badge"'), 'an unnamed palette has no badge');
  assert.ok(!empty.includes('Demo application'), 'demo is only shown when present');
  assert.ok(empty.includes('<span class="g-label">Activities</span>'));

  const malformed = renderTree({ sharedResources: [null, 'x', { name: 'Ok' }] }, [], new Set());
  assert.ok(!malformed.includes('Resource 2'), 'non-object resources are skipped');
  assert.ok(malformed.includes('<span class="tree-label">Ok</span>'));

  console.log('tree tests: OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
