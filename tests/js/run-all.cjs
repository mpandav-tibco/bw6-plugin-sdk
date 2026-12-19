/* Runs every *.test.cjs in this directory in order and stops at the first failure. */
const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const files = fs.readdirSync(__dirname).filter((f) => f.endsWith('.test.cjs')).sort();

let status = 0;
for (const file of files) {
  console.log(`\n# ${file}`);
  const res = spawnSync(process.execPath, [path.join(__dirname, file)], { stdio: 'inherit' });
  if (res.status !== 0) {
    status = res.status || 1;
    break;
  }
}
process.exit(status);
