// Run:  node vapt_tracker/tests/vaptData.test.js   (from the repo root)
// Builds a dataset with the totals from the old dashboard screenshots and checks
// that vaptData.js computes them from the rows, not from typed-in numbers.
const assert = require('assert');
const VaptData = require('../public/js/vaptData.js');

const ASOF = '2026-12-05';
function daysAgo(n) { const d = new Date(Date.UTC(2026, 11, 5) - n * 86400000); return d.toISOString().slice(0, 10); }
const APPS = ['Temenos', 'Finpage IL', 'Samarth', 'Scienaptic - BRE', 'Audit', 'Audit - CT', 'OMNI', 'LOS', 'LOS - CT'];
// severity: [total, open, aged90plus among open]
const SPEC = { Low: [222, 81, 38], Info: [64, 26, 12], Medium: [55, 19, 12], High: [33, 14, 6] };
const RAW = { Low: 'Low', Info: 'Informational', Medium: 'Medium', High: 'High' };

const findings = []; let n = 0;
Object.keys(SPEC).forEach((g) => {
  const [total, open, aged] = SPEC[g];
  for (let i = 0; i < total; i++) {
    const isOpen = i < open, isAged = i < aged;
    // every fifth High is stored as Critical, which must still count as High
    const sev = g === 'High' && i % 5 === 0 ? 'Critical' : RAW[g];
    let age = 200 + (i % 50);
    if (isOpen && !isAged) age = [10, 40, 70, 85, 90][i % 5];   // 90 is NOT aged
    if (isOpen && isAged) age = [91, 120, 181, 300][i % 4];
    findings.push({
      id: 'F' + (++n), app: 'A', appName: APPS[n % APPS.length], type: n % 7 === 0 ? 'Server' : 'Application',
      title: 'Vuln ' + (n % 11), sev, status: isOpen ? 'Open' : 'Closed',
      identified: daysAgo(isOpen ? age : 300), closed: isOpen ? null : daysAgo(100)
    });
  }
});

const d = VaptData.build(findings, { asOf: ASOF });
assert.strictEqual(d.totalVulnerabilities, 374);
assert.deepStrictEqual(d.bySeverity, { Low: 222, Info: 64, Medium: 55, High: 33 });
assert.deepStrictEqual(d.openBySeverity, { Low: 81, Info: 26, Medium: 19, High: 14 });
assert.deepStrictEqual(d.agedBySeverity, { Low: 38, Info: 12, Medium: 12, High: 6 });
assert.deepStrictEqual(d.revalidationByApp.totals.counts, { High: 14, Info: 26, Low: 81, Medium: 19 });
assert.strictEqual(d.revalidationByApp.totals.total, 140);
assert.strictEqual(d.revalidationByApp.rows.reduce((s, r) => s + r.total, 0), 140);

// ageing table: aged buckets add up to the aged chart, and rows add up to groups
const ag = d.ageingBySeverityAndApp;
ag.groups.forEach((g) => {
  assert.strictEqual(g.buckets['>180D'] + g.buckets['91-180D'], d.agedBySeverity[g.severity], g.severity);
  assert.strictEqual(g.apps.reduce((s, a) => s + a.total, 0), g.total);
});
assert.strictEqual(ag.totals.total + ag.underThirtyOne, 140);

// boundaries
assert.strictEqual(VaptData.bucketFor(30), '0-30D'); assert.strictEqual(VaptData.bucketFor(31), '31-60D');
assert.strictEqual(VaptData.bucketFor(60), '31-60D'); assert.strictEqual(VaptData.bucketFor(61), '61-90D');
assert.strictEqual(VaptData.bucketFor(90), '61-90D'); assert.strictEqual(VaptData.bucketFor(91), '91-180D');
assert.strictEqual(VaptData.bucketFor(180), '91-180D'); assert.strictEqual(VaptData.bucketFor(181), '>180D');

// filters and csv
assert.strictEqual(VaptData.filterDetails(d.details, { severity: 'High', status: 'Not closed' }).length, 14);
assert.strictEqual(VaptData.filterDetails(d.details, { aging: '90+' }).length, 38 + 12 + 12 + 6);
assert.strictEqual(VaptData.filterDetails(d.details, { aging: '>180D', severity: 'All' }).length,
  d.details.filter((r) => r.bucket === '>180D').length);
assert.strictEqual(VaptData.toCsv([{ application: '=cmd', title: 'a, "b"', severity: 'High' }]).split('\r\n')[1].indexOf("'=cmd"), 0);
assert.strictEqual(VaptData.toCsv([]).split('\r\n').length, 1);

// nothing at all
const e = VaptData.build([], { asOf: ASOF });
assert.strictEqual(e.totalVulnerabilities, 0); assert.strictEqual(e.revalidationByApp.rows.length, 0);

console.log('vaptData tests: all passed');
console.log('checked  total 374 | all L222 I64 M55 H33 | open L81 I26 M19 H14 | aged L38 I12 M12 H6 | open grand total 140');
