/* Behavior tests for the preview renderer, run with: node tests/js/preview.test.cjs */
const assert = require('assert');
const { execFileSync } = require('child_process');
const path = require('path');
const { pathToFileURL } = require('url');

const root = path.resolve(__dirname, '..', '..');
const previewFile = path.join(root, 'palettekit/ui/static/preview.js');

// Render in a child process so a regression to the infinite loop is killed by
// the timeout and fails the test instead of hanging the whole test runner.
function renderInChild(md) {
  const script = `
    import(${JSON.stringify(pathToFileURL(previewFile).href)}).then(({ renderMarkdown }) => {
      process.stdout.write(renderMarkdown(${JSON.stringify(md)}));
    }).catch((err) => { console.error(err); process.exit(1); });
  `;
  return execFileSync(process.execPath, ['-e', script], { timeout: 5000, encoding: 'utf8' });
}

(async () => {
  const { ruleText, renderPreview, ruleMatches, activityBody, renderMarkdown } =
    await import(pathToFileURL(previewFile).href);

  // ---------- ruleText ----------

  assert.strictEqual(ruleText(null), '');
  assert.strictEqual(ruleText('mode'), '', 'non-object rules have no text');
  assert.strictEqual(ruleText({ field: 'mode' }), 'mode');
  assert.strictEqual(ruleText({ field: 'mode', equals: 'a' }), 'mode = a');
  assert.strictEqual(ruleText({ field: 'mode', notEquals: 'a' }), 'mode != a');
  assert.strictEqual(ruleText({ field: 'mode', equals: 'a', notEquals: 'b' }), 'mode = a',
    'equals wins over notEquals');
  assert.strictEqual(ruleText({ field: 'mode', equals: 0 }), 'mode = 0');
  assert.strictEqual(ruleText({ in: ['x', 'y'] }), 'in (x | y)');
  assert.strictEqual(ruleText({ field: 'mode', in: ['x', 'y'] }), 'mode in (x | y)');
  assert.strictEqual(ruleText({ field: 'mode', in: [] }), 'mode', 'empty in lists are ignored');

  // ---------- ruleMatches ----------

  assert.strictEqual(ruleMatches(null, {}), true);
  assert.strictEqual(ruleMatches({}, {}), true);
  assert.strictEqual(ruleMatches({ field: 'missing' }, {}), true,
    'a rule naming an unknown field without a comparison matches');
  assert.strictEqual(ruleMatches({ field: 'missing', equals: '' }, {}), true,
    'an unknown field compares as the empty string');
  assert.strictEqual(ruleMatches({ field: 'missing', equals: 'x' }, {}), false);
  const byName = { mode: { default: 'A' }, count: { default: 5 } };
  assert.strictEqual(ruleMatches({ field: 'mode', equals: 'a' }, byName), false,
    'equals is case-sensitive, like the generated Studio code');
  assert.strictEqual(ruleMatches({ field: 'mode', equals: 'A' }, byName), true);
  assert.strictEqual(ruleMatches({ field: 'mode', equals: 'b' }, byName), false);
  assert.strictEqual(ruleMatches({ field: 'mode', notEquals: 'a' }, byName), true,
    'notEquals is case-sensitive too');
  assert.strictEqual(ruleMatches({ field: 'mode', notEquals: 'A' }, byName), false);
  assert.strictEqual(ruleMatches({ field: 'mode', notEquals: 'b' }, byName), true);
  assert.strictEqual(ruleMatches({ field: 'mode', in: ['A', 'z'] }, byName), true);
  assert.strictEqual(ruleMatches({ field: 'mode', in: ['a'] }, byName), false,
    'in uses the same exact comparator as equals');
  assert.strictEqual(ruleMatches({ field: 'mode', in: ['z'] }, byName), false);
  assert.strictEqual(ruleMatches({ field: 'mode', equals: null }, byName), true,
    'null equals is ignored');
  assert.strictEqual(ruleMatches({ field: 'mode', notEquals: null }, byName), true,
    'null notEquals is ignored');
  assert.strictEqual(ruleMatches({ field: 'count', equals: '5' }, byName), true,
    'values are compared as strings');

  // ---------- renderPreview ----------

  const preview = {
    palette: 'T & Co',
    sharedResources: [{
      displayName: 'Conn <x>',
      sections: [{
        name: 'General',
        fields: [
          { name: 'mode', label: 'Mode', type: 'string', control: 'text', default: 'a', enum: [], moduleProperty: true },
          { name: 'secret', label: 'Secret', type: 'string', control: 'password', default: 's3cret', enum: [], visibleWhen: { field: 'mode', equals: 'b' } },
          { name: 'needs-mode', label: 'Needs mode', type: 'string', control: 'text', default: '', enum: [], enabledWhen: { field: 'mode', equals: 'zzz' } },
          { name: 'ro', label: 'RO', type: 'string', control: 'text', default: '', enum: [], readOnly: true, requiredWhen: { field: 'mode' }, moduleProperty: false },
          { name: 'g1', label: 'G1', type: 'string', control: 'text', default: '', enum: [], group: { name: 'g', label: 'Group one' } },
          { name: 'g2', label: 'G2', type: 'string', control: 'text', default: '', enum: [], group: { name: 'g' } },
        ],
      }],
    }],
    activities: [
      { name: 'Act', kind: 'sync', customTabs: [{ name: 'cfg', label: 'Config' }], input: [], output: [], fault: [], properties: [] },
      { name: 'Starter', kind: 'starter' },
    ],
  };

  const rowOf = (html, label) => {
    const m = html.match(new RegExp(`<div class="pv-row[^"]*">\\s*<span class="pv-label">${label}</span>[\\s\\S]*?</div>`));
    return m ? m[0] : '';
  };

  const html = renderPreview(preview);
  assert.ok(html.startsWith('<h2>T &amp; Co</h2>'), 'palette title is escaped');
  assert.ok(html.includes('Shared Resource: Conn &lt;x&gt;'), 'resource display name is escaped');
  assert.ok(html.includes('<span class="ico">'), 'resources get an icon');
  assert.ok(html.includes('<div class="pv-title" style="background:#f7f8fa">General</div>'));
  assert.ok(html.includes('1 field(s) hidden by rules with current values'),
    'the hidden-field count follows the current defaults');

  assert.ok(rowOf(html, 'Secret').includes('pv-hidden'), 'a failing visibleWhen hides the row');
  assert.ok(!rowOf(html, 'Mode').includes('pv-hidden'));
  assert.ok(rowOf(html, 'Secret').includes('<span class="pv-badge">disabled</span>'));
  assert.ok(!rowOf(html, 'Mode').includes('<span class="pv-badge">disabled</span>'));
  assert.ok(rowOf(html, 'Needs mode').includes('<span class="pv-badge">disabled</span>'),
    'a failing enabledWhen disables the row');
  assert.ok(rowOf(html, 'Secret').includes('visible when mode = b'));
  assert.ok(rowOf(html, 'Needs mode').includes('enabled when mode = zzz'));
  assert.ok(rowOf(html, 'RO').includes('required when mode'));
  assert.ok(rowOf(html, 'RO').includes('read only'));
  assert.ok(rowOf(html, 'Mode').includes('MP'), 'module properties are badged');
  assert.ok(!rowOf(html, 'RO').includes('MP'));

  assert.ok(html.includes('<fieldset class="pv-group"><legend>Group one</legend>'),
    'grouped fields share a fieldset named by the first label');
  const fieldset = html.slice(html.indexOf('<fieldset'), html.indexOf('</fieldset>'));
  assert.ok(fieldset.includes('G1') && fieldset.includes('G2'), 'both group members are inside it');

  assert.ok(html.includes('<span class="pv-tab active" data-act="0" data-tab="general">General</span>'),
    'the first activity tab is active');
  assert.ok(html.includes('data-act="0" data-tab="advanced"'));
  assert.ok(html.includes('data-tab="cfg">Config</span>'), 'custom tabs become preview tabs');
  assert.ok(html.includes('data-tab="input">Input Editor</span>'));
  assert.ok(html.includes('data-tab="output">Output Editor</span>'));
  assert.ok(html.includes('data-act="1" data-tab="general"'), 'each activity gets its own tab set');
  assert.ok(html.includes('<span class="pv-badge">sync</span>'));
  assert.ok(html.includes('<span class="pv-badge">starter</span>'));
  assert.ok(html.includes('circle cx="8" cy="8" r="6"'), 'starter activities use the starter icon');
  assert.ok(html.includes('<div class="pv-fields" id="pv-act-0"><div class="hint">No properties</div></div>'),
    'the general tab body starts on the activity properties');

  assert.strictEqual(renderPreview({ palette: 'P' }), '<h2>P</h2>', 'a bare preview renders just the title');

  // ---------- control mocks ----------

  const controlPreview = {
    palette: 'P',
    sharedResources: [{
      displayName: 'R',
      sections: [{
        name: 'S',
        fields: [
          { name: 'cb', label: 'CB', control: 'checkbox', default: 'TRUE', enum: [] },
          { name: 'cb2', label: 'CB2', control: 'checkbox', default: 'no', enum: [] },
          { name: 'rr', label: 'RR', control: 'resource reference', default: '', enum: [] },
          { name: 'rr2', label: 'RR2', control: 'resource reference', default: 'res://x', enum: [] },
          { name: 'combo', label: 'Combo', control: 'combo', default: 'b', enum: ['a', 'b'] },
          { name: 'combo2', label: 'Combo2', control: 'combo', default: '', enum: [] },
          { name: 'kv', label: 'KV', control: 'key/value table', default: '', enum: [] },
          { name: 'pwd', label: 'PWD', control: 'password', default: 'x', enum: [] },
          { name: 'spin', label: 'Spin', control: 'spinner', default: '7', enum: [] },
          { name: 'txt', label: 'TXT', control: 'text', default: 'v', enum: [], placeholder: 'say <hi>' },
        ],
      }],
    }],
    activities: [],
  };
  const cHtml = renderPreview(controlPreview);
  assert.ok(rowOf(cHtml, 'CB').includes('type="checkbox" disabled checked'));
  assert.ok(!rowOf(cHtml, 'CB2').includes('checked'));
  assert.ok(rowOf(cHtml, 'RR').includes('<span class="pv-link">none</span>'));
  assert.ok(rowOf(cHtml, 'RR2').includes('<span class="pv-link">res://x</span>'));
  assert.ok(rowOf(cHtml, 'Combo').includes('<option>a</option>'));
  assert.ok(rowOf(cHtml, 'Combo').includes('<option selected>b</option>'));
  assert.ok(rowOf(cHtml, 'Combo2').includes('<option selected></option>'));
  assert.ok(rowOf(cHtml, 'KV').includes('<th>Name</th><th>Value</th>'));
  assert.ok(rowOf(cHtml, 'PWD').includes('<input type="password" disabled value="x">'));
  assert.ok(rowOf(cHtml, 'Spin').includes('<input type="number" disabled value="7">'));
  assert.ok(rowOf(cHtml, 'TXT').includes('placeholder="say &lt;hi&gt;"'));
  assert.ok(!cHtml.includes('hidden by rules'), 'no hidden hint when no rule hides a field');

  // ---------- activityBody ----------

  const act = {
    name: 'A',
    input: [{ name: 'x', type: 'string', optional: true }, { name: 'y', type: 'int' }],
    output: [{ name: 'o', type: 'boolean' }],
    fault: [{ name: 'boom', type: 'string' }],
    inputSchema: { file: 'in.xsd', element: 'Req' },
    outputSchema: { file: 'out.xsd', message: 'Msg' },
    properties: [
      { name: 'p1', label: 'One', type: 'string', tab: 'general', control: 'text' },
      { name: 'p2', label: 'Two', type: 'int', tab: 'advanced', control: 'spinner' },
      { name: 'p3', label: 'Three', type: 'string', tab: 'cfg', valuesFrom: { field: 'x' }, moduleProperty: true },
    ],
  };
  const inputBody = activityBody(act, 'input');
  assert.ok(inputBody.includes('Imported from in.xsd (Req)'));
  assert.ok(inputBody.includes('<td>x</td><td>string</td><td>yes</td>'));
  assert.ok(inputBody.includes('<td>y</td><td>int</td><td></td>'));

  const outputBody = activityBody(act, 'output');
  assert.ok(outputBody.includes('Imported from out.xsd (Msg)'));
  assert.ok(outputBody.includes('<td>o</td><td>boolean</td><td></td>'));
  assert.ok(outputBody.includes('>Fault</div>'), 'faults get their own heading');
  assert.ok(outputBody.includes('<td>boom</td><td>string</td><td></td>'));

  const generalBody = activityBody(act, 'general');
  assert.ok(generalBody.includes('One'));
  assert.ok(generalBody.includes('<span class="pv-badge">text</span>'));
  assert.ok(!generalBody.includes('Two'), 'properties are filtered by tab');
  assert.ok(activityBody(act, 'advanced').includes('Two'));
  assert.ok(activityBody(act, 'advanced').includes('<span class="pv-badge">spinner</span>'));
  const cfgBody = activityBody(act, 'cfg');
  assert.ok(cfgBody.includes('Three'));
  assert.ok(cfgBody.includes('<span class="pv-badge">values</span>'));
  assert.ok(cfgBody.includes('MP'));

  assert.strictEqual(activityBody({}, 'input'), '<div class="hint">No fields</div>');
  assert.strictEqual(activityBody({ properties: [] }, 'general'), '<div class="hint">No properties</div>');
  assert.ok(!activityBody({ output: [] }, 'output').includes('Fault'), 'no fault section without faults');

  // ---------- renderMarkdown ----------

  assert.strictEqual(renderMarkdown(''), '<div class="md"></div>');
  assert.strictEqual(renderMarkdown(null), '<div class="md"></div>');
  assert.strictEqual(renderMarkdown('# Title\n\nHello **bold** and `code`.'),
    '<div class="md"><h2>Title</h2><p>Hello <strong>bold</strong> and <code>code</code>.</p></div>',
    'headings are shifted one level and inline markup is expanded');
  assert.strictEqual(renderMarkdown('#### Deep'), '<div class="md"><h5>Deep</h5></div>',
    'heading levels are capped at h5');
  assert.strictEqual(renderMarkdown('line one\nline two\n\nnext'),
    '<div class="md"><p>line one line two</p><p>next</p></div>', 'paragraph lines are joined');
  assert.strictEqual(renderMarkdown('```js\nconst a = 1 < 2;\n```'),
    '<div class="md"><pre class="md-code">const a = 1 &lt; 2;</pre></div>',
    'fenced code is escaped and the language is ignored');
  assert.strictEqual(renderMarkdown('| A | B |\n|---|---|\n| 1 | 2 |'),
    '<div class="md"><table class="md-table"><thead><tr><th>A</th><th>B</th></tr></thead>'
    + '<tbody><tr><td>1</td><td>2</td></tr></tbody></table></div>',
    'the separator row is dropped from markdown tables');
  assert.strictEqual(renderMarkdown('<script> & `x<y>`'),
    '<div class="md"><p>&lt;script&gt; &amp; <code>x&lt;y&gt;</code></p></div>',
    'raw HTML is escaped before inline markup is applied');

  // Regression: lines starting with # that are not headings used to loop forever.
  assert.strictEqual(renderInChild('#text'), '<div class="md"><p>#text</p></div>');
  assert.strictEqual(renderInChild('##### five'), '<div class="md"><p>##### five</p></div>');
  assert.strictEqual(renderInChild('#'), '<div class="md"><p>#</p></div>');
  assert.strictEqual(renderInChild('#text\nplain'), '<div class="md"><p>#text plain</p></div>',
    'a non-heading # line joins the following paragraph');
  assert.strictEqual(renderInChild('#text\n# Real'),
    '<div class="md"><p>#text</p><h2>Real</h2></div>',
    'a real heading after a non-heading # line still renders');

  console.log('preview tests: OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
