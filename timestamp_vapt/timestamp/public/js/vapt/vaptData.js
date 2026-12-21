/*
 * vaptData.js: every number on the Summary page comes from here.
 *
 *   var data = VaptData.build(findings, { asOf: '2026-12-05' });
 *
 * `findings` is the list the tracker already loads from the server. Nothing is
 * typed in by hand: change a finding and every figure below changes with it.
 * No browser APIs are used, so the same file is tested under Node.
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.VaptData = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // The Summary groups Critical with High, and calls Informational "Info".
  var CHART_ORDER = ['Low', 'Info', 'Medium', 'High'];
  var TABLE_ORDER = ['High', 'Info', 'Low', 'Medium'];
  var BUCKETS = ['>180D', '91-180D', '61-90D', '31-60D'];
  var BUCKET_ALL = BUCKETS.concat(['0-30D']);
  var AGED_MIN_DAYS = 91; // "aged 90+ days" means older than 90 days

  function severityGroup(sev) {
    if (sev === 'Critical' || sev === 'High') return 'High';
    if (sev === 'Informational' || sev === 'Info') return 'Info';
    return sev; // Medium, Low
  }

  function dayNumber(iso) {
    var p = String(iso || '').slice(0, 10).split('-');
    if (p.length !== 3) return NaN;
    return Math.floor(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000);
  }
  function ageDays(from, to) {
    var a = dayNumber(from), b = dayNumber(to);
    if (isNaN(a) || isNaN(b)) return 0;
    return Math.max(0, b - a);
  }
  function bucketFor(days) {
    if (days > 180) return '>180D';
    if (days >= 91) return '91-180D';
    if (days >= 61) return '61-90D';
    if (days >= 31) return '31-60D';
    return '0-30D';
  }
  // Aging against the allowed time: 30 days from the finding date, for every severity
  var ALLOWED_DAYS = 30;
  function dayWord(n) { return n + (n === 1 ? ' day' : ' days'); }
  function agingText(open, age) {
    if (open) {
      return age <= ALLOWED_DAYS
        ? 'Within ' + ALLOWED_DAYS + ' days (' + dayWord(ALLOWED_DAYS - age) + ' left)'
        : 'Overdue by ' + dayWord(age - ALLOWED_DAYS);
    }
    return age <= ALLOWED_DAYS ? 'Closed in ' + dayWord(age) : 'Closed ' + dayWord(age - ALLOWED_DAYS) + ' late';
  }
  function zeroBy(keys) { var o = {}; keys.forEach(function (k) { o[k] = 0; }); return o; }
  function monthKey(iso) { return String(iso || '').slice(0, 7); }
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function monthLabel(key) {
    var p = String(key).split('-');
    return p.length === 2 && MONTHS[+p[1] - 1] ? MONTHS[+p[1] - 1] + ' ' + p[0] : key;
  }

  function build(findings, opts) {
    opts = opts || {};
    var asOf = opts.asOf;
    var envOf = opts.environmentOf || function (f) { return f.environment || ''; };
    var typeOf = opts.typeOf || function (f) { return f.type === 'Server' ? 'Server' : (f.appType || 'Web Application'); };
    var appName = opts.applicationName || function (f) { return f.appName || f.app; };

    var details = (findings || []).map(function (f) {
      var open = f.status !== 'Closed';
      var age = ageDays(f.identified, open ? asOf : (f.closed || asOf));
      return {
        id: f.id,
        application: appName(f),
        environment: envOf(f),
        type: typeOf(f),
        title: f.title,
        severity: severityGroup(f.sev),
        severityRaw: f.sev,
        reported: f.identified || '',
        age: age,
        bucket: open ? bucketFor(age) : 'Closed',
        aging: agingText(open, age),
        status: f.status,
        open: open
      };
    });

    var bySeverity = zeroBy(CHART_ORDER), openBySeverity = zeroBy(CHART_ORDER), agedBySeverity = zeroBy(CHART_ORDER);
    details.forEach(function (d) {
      if (bySeverity[d.severity] === undefined) return;
      bySeverity[d.severity]++;
      if (d.open) {
        openBySeverity[d.severity]++;
        if (d.age >= AGED_MIN_DAYS) agedBySeverity[d.severity]++;
      }
    });

    // Open findings per application per severity
    var byApp = {};
    details.forEach(function (d) {
      if (!d.open) return;
      var r = byApp[d.application] || (byApp[d.application] = { application: d.application, counts: zeroBy(TABLE_ORDER), total: 0 });
      if (r.counts[d.severity] !== undefined) { r.counts[d.severity]++; r.total++; }
    });
    var revRows = Object.keys(byApp).map(function (k) { return byApp[k]; })
      .sort(function (a, b) { return b.total - a.total || (a.application < b.application ? -1 : 1); });
    var revTotals = { counts: zeroBy(TABLE_ORDER), total: 0 };
    revRows.forEach(function (r) {
      TABLE_ORDER.forEach(function (s) { revTotals.counts[s] += r.counts[s]; });
      revTotals.total += r.total;
    });

    // Severity, then application, split into age buckets (open findings only)
    var groups = TABLE_ORDER.map(function (s) { return { severity: s, buckets: zeroBy(BUCKETS), total: 0, apps: {} }; });
    var groupOf = {}; groups.forEach(function (g) { groupOf[g.severity] = g; });
    var gTotals = { buckets: zeroBy(BUCKETS), total: 0 }, underThirtyOne = 0;
    details.forEach(function (d) {
      if (!d.open || !groupOf[d.severity]) return;
      if (d.bucket === '0-30D') { underThirtyOne++; return; }
      var g = groupOf[d.severity];
      var a = g.apps[d.application] || (g.apps[d.application] = { application: d.application, buckets: zeroBy(BUCKETS), total: 0 });
      a.buckets[d.bucket]++; a.total++;
      g.buckets[d.bucket]++; g.total++;
      gTotals.buckets[d.bucket]++; gTotals.total++;
    });
    groups.forEach(function (g) {
      g.apps = Object.keys(g.apps).map(function (k) { return g.apps[k]; })
        .sort(function (a, b) { return a.application < b.application ? -1 : 1; });
    });

    var open = 0; details.forEach(function (d) { if (d.open) open++; });
    return {
      totalVulnerabilities: details.length,
      openVulnerabilities: open,
      bySeverity: bySeverity,
      openBySeverity: openBySeverity,
      agedBySeverity: agedBySeverity,
      revalidationByApp: { rows: revRows, totals: revTotals },
      ageingBySeverityAndApp: { groups: groups, totals: gTotals, underThirtyOne: underThirtyOne },
      details: details
    };
  }

  var ALL = 'All';
  // A filter value is 'All', one value, or a list of ticked values ([] = All).
  // A row matches a list when it matches any value in it.
  function chosen(v) {
    if (v === null || v === undefined || v === '' || v === ALL) return null;
    var list = Array.isArray(v) ? v : [v];
    return list.length ? list : null;
  }
  function matchesAny(v, test) {
    var list = chosen(v);
    return !list || list.some(test);
  }
  function filterDetails(rows, f) {
    f = f || {};
    return rows.filter(function (d) {
      return matchesAny(f.application, function (x) { return d.application === x; }) &&
        matchesAny(f.type, function (x) { return d.type === x; }) &&
        matchesAny(f.title, function (x) { return d.title === x; }) &&
        matchesAny(f.severity, function (x) { return d.severity === x; }) &&
        matchesAny(f.status, function (x) { return x === 'Not closed' ? d.open : d.status === x; }) &&
        matchesAny(f.reported, function (x) { return monthKey(d.reported) === x; }) &&
        matchesAny(f.aging, function (x) { return x === '90+' ? (d.open && d.age >= AGED_MIN_DAYS) : d.bucket === x; });
    });
  }

  function csvCell(v) {
    var s = v === null || v === undefined ? '' : String(v);
    // stop spreadsheet programs treating text as a formula
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  var CSV_COLUMNS = [
    ['Application Name', 'application'], ['Environment', 'environment'], ['Type', 'type'],
    ['Vulnerability Name', 'title'], ['Severity', 'severity'], ['Reported Date', 'reported'],
    ['Age (days)', 'age'], ['Aging bucket', 'bucket'], ['Aging', 'aging'], ['Status', 'status']
  ];
  function toCsv(rows) {
    var head = CSV_COLUMNS.map(function (c) { return csvCell(c[0]); }).join(',');
    var body = rows.map(function (r) { return CSV_COLUMNS.map(function (c) { return csvCell(r[c[1]]); }).join(','); });
    return [head].concat(body).join('\r\n');
  }

  return {
    CHART_ORDER: CHART_ORDER, TABLE_ORDER: TABLE_ORDER, BUCKETS: BUCKETS, BUCKET_ALL: BUCKET_ALL,
    build: build, filterDetails: filterDetails, toCsv: toCsv,
    severityGroup: severityGroup, ageDays: ageDays, bucketFor: bucketFor,
    monthKey: monthKey, monthLabel: monthLabel
  };
});
