// Copyright (c) 2026, Sentinel and contributors
// For license information, please see license.txt

// ======================================================
// VAPT DASHBOARD
// Quarterly VAPT assessments, findings and remediation, as a Desk Page:
//   /app/vapt-dashboard[/dashboard|summary|applications|findings|reports|teams]
// The dashboard runs inside a Shadow DOM, so its styles never touch the rest of
// the desk. Data comes from timestamp.timestamp.vapt.api (team rules applied there).
// Generated from the original standalone page; see the VAPT README.
// ======================================================

// Change this whenever vapt_dashboard.css or vaptData.js changes (browser cache).
const VAPT_ASSET_VERSION = "2026.12.21-9";

frappe.pages["vapt-dashboard"].on_page_load = function (wrapper) {
	vapt_dashboard_mount(wrapper);
};

frappe.pages["vapt-dashboard"].on_page_show = function () {
	if (window.vapt_dashboard_ctl) window.vapt_dashboard_ctl.onRoute();
};

// Moving between views (/app/vapt-dashboard/findings -> /reports) keeps the same page.
frappe.router.on("change", () => {
	const r = frappe.get_route() || [];
	if (r[0] === "vapt-dashboard" && window.vapt_dashboard_ctl) window.vapt_dashboard_ctl.onRoute();
});

function vapt_load_script(src) {
	return new Promise((resolve, reject) => {
		const s = document.createElement("script");
		s.src = src;
		s.onload = resolve;
		s.onerror = () => reject(new Error(__("Could not load {0}", [src])));
		document.head.appendChild(s);
	});
}

function vapt_dashboard_mount(wrapper) {
	// Fonts register on the document, so the font link goes in <head>
	if (!document.getElementById("vapt-font")) {
		const link = document.createElement("link");
		link.id = "vapt-font";
		link.rel = "stylesheet";
		link.href = "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&display=swap";
		document.head.appendChild(link);
	}

	const host = document.createElement("div");
	host.className = "vapt-host";
	$(wrapper).empty().append(host);
	const root = host.attachShadow({ mode: "open" });

	// Saved theme, otherwise follow the desk's light/dark setting
	let palette = null;
	try { palette = localStorage.getItem("vapt.palette"); } catch (e) { palette = null; }
	if (palette !== "dark" && palette !== "navy") {
		palette = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "navy";
	}
	host.setAttribute("data-palette", palette);

	root.innerHTML =
		`<link rel="stylesheet" href="/assets/timestamp/css/vapt/vapt_dashboard.css?v=${VAPT_ASSET_VERSION}">` +
		`<div class="vapt-body">${VAPT_MARKUP}</div>`;

	// Typing in the dashboard's fields must not trigger desk keyboard shortcuts
	host.addEventListener("keydown", (e) => {
		const t = e.composedPath()[0];
		if (t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) e.stopPropagation();
	});

	const ready = window.VaptData
		? Promise.resolve()
		: vapt_load_script(`/assets/timestamp/js/vapt/vaptData.js?v=${VAPT_ASSET_VERSION}`);
	ready.then(
		() => {
			window.vapt_dashboard_ctl = vapt_dashboard_app(root, host);
			window.vapt_dashboard_ctl.start();
		},
		(err) => frappe.msgprint(err.message)
	);
}

const VAPT_MARKUP = `
<div class="app">
  <aside class="sidebar" aria-label="Sidebar">
    <div class="brand">
      <div class="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5l7.5 2.8v6c0 4.7-3.2 8.6-7.5 10.2-4.3-1.6-7.5-5.5-7.5-10.2v-6L12 2.5z"/><path d="M8.8 12.2l2.2 2.2 4.3-4.4"/></svg>
      </div>
      <div class="brand-text"><div class="brand-name">VAPT Tracker</div><div class="brand-sub">Information Security</div></div>
    </div>
    <nav aria-label="Main">
      <ul class="nav">
        <li><a href="/app/vapt-dashboard/dashboard" data-route="dashboard"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="3" width="7.5" height="9" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="5" rx="1.5"/><rect x="13.5" y="11" width="7.5" height="10" rx="1.5"/><rect x="3" y="15" width="7.5" height="6" rx="1.5"/></svg>Dashboard</a></li>
        <li><a href="/app/vapt-dashboard/summary" data-route="summary"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M5 20V10M12 20V4M19 20v-7"/></svg>Summary</a></li>
        <li><a href="/app/vapt-dashboard/applications" data-route="applications"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M8 4v5"/></svg>Applications</a></li>
        <li><a href="/app/vapt-dashboard/findings" data-route="findings"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/></svg>Findings</a></li>
        <li><a href="/app/vapt-dashboard/reports" data-route="reports"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6"/></svg>Reports</a></li>
        <li><a href="/app/vapt-dashboard/teams" data-route="teams"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.2-5.5 6.5-5.5s5.9 1.9 6.5 5.5"/><circle cx="17.5" cy="9" r="2.6"/><path d="M17 14.6c2.5.2 4.1 1.8 4.5 4.4"/></svg>Team workload</a></li>
      </ul>
    </nav>
    <div class="side-user">
      <div class="who">
        <span class="avatar" aria-hidden="true" id="userInitials"></span>
        <span><span class="nm" id="userName"></span><br><span class="rl" id="userRole"></span></span>
      </div>
      <button type="button" class="side-out" id="signOutBtn"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 16l-4-4 4-4M6 12h10"/></svg>Sign out</button>
    </div>
  </aside>
  <div class="main">
    <header class="topbar">
      <button type="button" class="btn btn-ghost btn-sm signout-btn" id="signOutBtnTop">Sign out</button>
      <div class="quarter-wrap"><label class="sr-only" for="quarterSel">Quarter</label><select class="input" id="quarterSel" aria-label="Quarter"></select></div>
      <button type="button" class="btn btn-ghost btn-sm theme-btn" id="themeBtn" aria-pressed="false"></button>
    </header>
    <main class="content" id="view" tabindex="-1"></main>
  </div>
</div>

<dialog id="detailDlg" aria-labelledby="dlgTitle"></dialog>
<dialog id="addDlg" class="narrow" aria-labelledby="addTitle"></dialog>
<dialog id="importDlg" aria-labelledby="impTitle"></dialog>
<div class="toasts" id="toasts" role="status" aria-live="polite"></div>
`;

// ---------------------------------------------------------------------------
// The dashboard itself (unchanged logic from the standalone page; DOM lookups
// go through the shadow root ROOT, theme through the shadow host HOST).
// ---------------------------------------------------------------------------
function vapt_dashboard_app(ROOT, HOST) {
'use strict';

/* ======================= Reference data (filled from the server) ======================= */
var BOOT = window.VAPT_BOOT || {};
var CSRF = frappe.csrf_token || BOOT.csrf_token || '';
var BOOTED = false;
var AS_OF = '';
var QUARTER = '';
var QUARTERS = [];
var ME = { full_name: '', role: '', can_write: false, can_close: false, can_override_owner: false, can_add: false, restricted: true };
var USER = '';
var CLOUD = 'Cloud Team';
var CLOUD_OWNERS = [];
var TEAMS = [];
var ENGINEERS = {};
var APPS = [];
var SEVS = ['Critical','High','Medium','Low','Informational'];
var SEV_RANK = { Critical:0, High:1, Medium:2, Low:3, Informational:4 };
var SLA = { Critical:15, High:30, Medium:60, Low:90, Informational:180 };
var STATUSES = ['Open','Moved to revalidation','Reopened','Closed'];
var COORD_ONLY = ['Reopened','Closed'];
var JUST_CATS = ['Third-party or vendor dependency','Business or operational constraint','Compensating control in place','Not exploitable in our environment','Waiting for a scheduled release','Other'];
var JUST_MIN = 15;
var ST_CLASS = { 'Open':'st-open', 'Moved to revalidation':'st-reval', 'Reopened':'st-reopened', 'Closed':'st-closed' };
var ENV_STATES = ['Pending','Fixed','N/A'];
var ASSESS = ['Completed','Remediation','In progress','Not started'];

/* ======================= Talking to Frappe ======================= */
function plainMessage(raw) {
  // Frappe sends errors as _server_messages: a JSON list of JSON strings.
  try {
    var arr = JSON.parse(raw), out = [];
    arr.forEach(function (x) { try { out.push(JSON.parse(x).message); } catch (e) { out.push(String(x)); } });
    var d = document.createElement('div'); d.innerHTML = out.join(' ');
    return (d.textContent || '').trim();
  } catch (e) { return ''; }
}
function api(method, args) {
  return fetch('/api/method/timestamp.timestamp.vapt.api.' + method, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'Accept': 'application/json', 'X-Frappe-CSRF-Token': CSRF },
    body: JSON.stringify(args || {})
  }).then(function (res) {
    return res.text().then(function (text) {
      var data = null; try { data = JSON.parse(text); } catch (e) { data = null; }
      if (res.status === 401 || res.status === 403 && data && /logged in|session/i.test(text)) {
        location.replace('/login?redirect-to=/app/vapt-dashboard'); throw new Error('Please sign in again.');
      }
      if (!res.ok) {
        var msg = (data && data._server_messages && plainMessage(data._server_messages)) || (data && data.exception && String(data.exception).split(': ').slice(1).join(': ')) || 'The server could not complete that request (' + res.status + ').';
        throw new Error(msg);
      }
      return data ? data.message : null;
    });
  });
}

function applyBoot(b) {
  AS_OF = b.asOf; QUARTER = b.quarter; QUARTERS = (b.quarters && b.quarters.quarters) || [QUARTER];
  ME = b.user; USER = ME.full_name || ME.user;
  CLOUD = b.cloudTeam; CLOUD_OWNERS = b.cloudOwners || []; TEAMS = b.teams; ENGINEERS = b.engineers; APPS = b.apps;
  if (b.vocab.justificationCategories) JUST_CATS = b.vocab.justificationCategories;
  SEVS = b.vocab.severities; STATUSES = b.vocab.statuses; ENV_STATES = b.vocab.envStates;
  SEV_RANK = {}; SEVS.forEach(function (s, i) { SEV_RANK[s] = i; });
  SLA = b.sla;
  state.findings = b.findings;
}
function load(quarter) { return api('bootstrap', quarter ? { quarter: quarter } : {}).then(applyBoot); }

/* ======================= Utilities ======================= */
function appById(id) { for (var i = 0; i < APPS.length; i++) if (APPS[i].id === id) return APPS[i]; return { id:id, name:id, owner:'', team:'', status:'Not started', host:'' }; }
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]; }); }
var MS = 86400000, MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function toT(s) { var p = s.split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]); }
function toS(t) { return new Date(t).toISOString().slice(0, 10); }
function addDays(s, n) { return toS(toT(s) + n * MS); }
function diffDays(a, b) { return Math.round((toT(a) - toT(b)) / MS); }
function maxDate(a, b) { return !a ? b : !b ? a : (a > b ? a : b); }
function fmt(s) { if (!s) return '-'; var d = new Date(toT(s)); return d.getUTCDate() + ' ' + MON[d.getUTCMonth()] + ' ' + d.getUTCFullYear(); }
function pad(n) { return String(n).padStart(2, '0'); }
function today() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
function nowTime() { var d = new Date(); return pad(d.getHours()) + ':' + pad(d.getMinutes()); }
function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
function slug(s) { return String(s).toLowerCase().replace(/[^a-z]/g, ''); }

function isClosed(f) { return f.status === 'Closed'; }
// Whether this user may change the finding: the server sends canEdit per finding
// (coordinator: all; VAPT Manager, the SDL: their own applications; engineer: their team)
function canEditFinding(f) { return f.canEdit === undefined ? !!ME.can_write : !!f.canEdit; }
function isOpen(f) { return f.status !== 'Closed'; }
function isOverdue(f) { return isOpen(f) && f.target < AS_OF; }
function daysOverdue(f) { return diffDays(AS_OF, f.target); }

/* ======================= State ======================= */
var state = {
  findings: [],
  route: 'dashboard',
  dash: { app:'', owner:'', sev:'' },
  list: { app:'', sev:'', q:'', status:'' },
  openId: null
};
function byId(id) { for (var i = 0; i < state.findings.length; i++) if (state.findings[i].id === id) return state.findings[i]; return null; }

/* ======================= The ownership rule (display only) ======================= */
// The server decides the owner. This mirrors the same rule so the Add form and
// the "Why this owner" text can explain it before anything is saved.
function ownerFor(application, findingType) {
  var app = typeof application === 'string' ? appById(application) : application;
  if (!app) return null;
  if (findingType === 'Server') return CLOUD;
  if (app.cloudOwnsApplication) return CLOUD;
  return app.team;
}
function ownerReason(appId, type) {
  var app = appById(appId), team = ownerFor(app, type);
  if (app.cloudOwnsApplication) return app.name + ' is a special case. The ' + CLOUD + ' owns both its application-level and server-level findings.';
  if (type === 'Server') return 'The ' + CLOUD + ' owns server-level findings for every application.';
  return 'Application-level finding. Owned by ' + ownersFor(app, type, team).join(', ') + ' (' + team + ').';
}

/* ======================= Responsible owner (names) ======================= */
// The team rule above still decides who owns a finding. These only pick the NAMES
// to show: the server sends them (owners.py); this mirrors it for previews.
function ownersFor(application, findingType, team) {
  var app = typeof application === 'string' ? appById(application) : application;
  team = team || ownerFor(app, findingType);
  var names = team === CLOUD ? (app.cloudOwnsApplication ? app.owners : CLOUD_OWNERS) : (team === app.team ? app.owners : null);
  return names && names.length ? names.slice() : (team ? [team] : []);
}
function ownerList(f) { return f.owners && f.owners.length ? f.owners : ownersFor(f.app, f.type, f.team); }
function ownerText(f) { return ownerList(f).join(', '); }
function hasOwner(f, name) { return !name || ownerList(f).indexOf(name) !== -1; }
function ownerOptions() {
  var seen = {}, out = [];
  state.findings.forEach(function (f) { ownerList(f).forEach(function (n) { if (!seen[n]) { seen[n] = 1; out.push(n); } }); });
  return out.sort();
}

/* ======================= History ======================= */
function sortedHistory(f) {
  return f.history.map(function (h, i) { return { h:h, i:i }; }).sort(function (a, b) {
    var ka = a.h.date + ' ' + a.h.time, kb = b.h.date + ' ' + b.h.time;
    return ka === kb ? b.i - a.i : (ka < kb ? 1 : -1);
  }).map(function (x) { return x.h; });
}
function lastUpdated(f) { return sortedHistory(f)[0] || { date: f.identified, time: '', by: '' }; }

/* ======================= Actions (every change is saved on the server) ======================= */
function saved(msg) {
  statusMoves = { id: null, status: null, moves: undefined };
  return load(QUARTER).then(function () { toast(msg); refresh(); return true; });
}
function failed(e) { toast(e && e.message ? e.message : 'That change could not be saved.', true); return load(QUARTER).then(refresh, refresh).then(function () { return false; }); }

/* Status, UAT and Prod changes on a finding are saved one after another: a
   change made while the previous one is still saving waits for it, so the two
   saves never overlap and the reload after the first cannot undo the second. */
var writeQueue = Promise.resolve();
function queued(fn) {
  var next = writeQueue.then(fn, fn);
  writeQueue = next.then(null, function () {});
  return next;
}
function setStatus(id, status) { return queued(function () { return doSetStatus(id, status); }); }
function setEnv(id, env, newState, newDate) { return queued(function () { return doSetEnv(id, env, newState, newDate); }); }
function doSetStatus(id, status) {
  var f = byId(id);
  if (!f || STATUSES.indexOf(status) === -1) { toast('That status change is not valid.', true); return Promise.resolve(false); }
  if (f.status === status) return Promise.resolve(false);
  if (status === 'Closed' && f.prod.state !== 'Fixed' && f.prod.state !== 'N/A') {
    toast('Set Prod to Fixed or N/A before closing.', true); refresh(); return Promise.resolve(false);
  }
  return api('set_status', { finding: id, status: status }).then(function () { return saved('Status updated'); }, failed);
}

function doSetEnv(id, env, newState, newDate) {
  var f = byId(id), key = env === 'UAT' ? 'uat' : 'prod';
  if (!f || ENV_STATES.indexOf(newState) === -1) { toast('That change is not valid.', true); return Promise.resolve(false); }
  if (isClosed(f)) { toast('Reopen the finding to change these.', true); refresh(); return Promise.resolve(false); }
  var cur = f[key];
  if (newState === cur.state && !(newState === 'Fixed' && newDate && newDate !== cur.date)) return Promise.resolve(false);
  if (newDate && !/^\d{4}-\d{2}-\d{2}$/.test(newDate)) { toast('Enter a valid date.', true); refresh(); return Promise.resolve(false); }
  return api('set_environment', { finding: id, env: key, state: newState, fixed_on: newDate || null }).then(function () { return saved(env + ' updated'); }, failed);
}

function changeOwner(id, team, reason) {
  var f = byId(id);
  reason = String(reason || '').trim();
  if (!f || TEAMS.indexOf(team) === -1) { toast('Choose a valid team.', true); return Promise.resolve(false); }
  if (!reason) { toast('A written reason is required to change the owner.', true); return Promise.resolve(false); }
  if (team === f.team) { toast('The ' + team + ' already owns this finding.', true); return Promise.resolve(false); }
  return api('change_owner', { finding: id, team: team, reason: reason }).then(function () { return saved('Owner changed and logged'); }, failed);
}

function addFinding(v) {
  var app = appById(v.app), title = String(v.title || '').trim();
  if (!app || ['Application','Server'].indexOf(v.type) === -1 || SEVS.indexOf(v.sev) === -1 || !title) {
    toast('Application, type, title and severity are required.', true); return Promise.resolve(null);
  }
  return api('add_finding', { application: app.docname || app.name, finding_type: v.type, title: title, severity: v.sev, quarter: QUARTER })
    .then(function (r) { return saved('Finding added').then(function () { return r; }); }, function (e) { toast(e.message, true); return null; });
}


/* ======================= Wording that follows the data ======================= */
function specialApps() { return APPS.filter(function (a) { return a.cloudOwnsApplication; }); }
function specialNames() { var n = specialApps().map(function (a) { return a.name; }); return n.length ? n.join(' and ') : 'no application'; }
function exceptionSentence() {
  var n = specialApps().map(function (a) { return a.name; });
  return n.length ? n.join(' and ') + (n.length === 1 ? ' is the exception' : ' are the exceptions') + ': the ' + CLOUD + ' fixes their application findings too.' : 'There are no exceptions at the moment.';
}
/* ======================= Toasts ======================= */
function toast(msg, isError) {
  var box = ROOT.getElementById('toasts'), el = document.createElement('div');
  el.className = 'toast' + (isError ? ' error' : '');
  el.innerHTML = (isError ? '<strong>Not saved.</strong>' : '') + esc(msg);
  box.appendChild(el);
  while (box.children.length > 3) box.removeChild(box.firstChild);
  setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, isError ? 6000 : 3500);
}

/* ======================= Badges ======================= */
function sevBadge(s) { return '<span class="badge tint sev sev-' + slug(s) + '">' + esc(s) + '</span>'; }
function justBadge(f) { return f.justification ? '<span class="badge just" title="A written justification is recorded for this finding">Justified</span>' : ''; }
function statusBadge(s) { return '<span class="badge tint st ' + ST_CLASS[s] + '">' + esc(s) + '</span>'; }
var TEAM_HUES = { 'Collections Team':0, 'Audit Team':1, 'Grievance Team':2, 'Sparc Team':4 };
function teamHue(name) {
  if (Object.prototype.hasOwnProperty.call(TEAM_HUES, name)) return TEAM_HUES[name];
  var s = String(name == null ? '' : name), h = 0;
  for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h % 6;
}
function teamBadge(t, label, text) { return '<span class="badge ' + (t === CLOUD ? 'team-cloud' : 'team-other tc' + teamHue(t)) + '"' + (text ? ' title="' + esc(t) + '"' : '') + '>' + esc(text || t) + '</span>' + (label ? '<span>' + esc(label) + '</span>' : ''); }
function ownerBadge(f) { return teamBadge(f.team, null, ownerText(f)); }
function overrideBadge(f) { return f.overridden ? ' <span class="badge tint override">Overridden</span>' : ''; }
function envChip(e) {
  var cls = e.state === 'Fixed' ? 'tint env-fixed' : e.state === 'N/A' ? 'env-na' : 'tint env-pending';
  return '<span class="badge ' + cls + '">' + esc(e.state) + '</span>';
}
function envCell(e) { return '<div class="env-cell">' + envChip(e) + (e.state === 'Fixed' ? '<span class="d">' + fmt(e.date) + '</span>' : '') + '</div>'; }
function assessBadge(s) { return '<span class="badge tint as-badge-' + slug(s) + '">' + esc(s) + '</span>'; }
function opt(v, label, sel, dis) { return '<option value="' + esc(v) + '"' + (sel ? ' selected' : '') + (dis ? ' disabled' : '') + '>' + esc(label) + '</option>'; }
var INFO_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.1"/></svg>';
var CLOSE_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';

/* ======================= Counting ======================= */
function tally(list) {
  var t = { total:list.length, closed:0, openOnTime:0, overdue:0, open:0, app:0, srv:0, critHigh:0, critHighOpen:0 };
  list.forEach(function (f) {
    if (isClosed(f)) t.closed++; else { t.open++; if (isOverdue(f)) t.overdue++; else t.openOnTime++; }
    if (f.type === 'Server') t.srv++; else t.app++;
    if (f.sev === 'Critical' || f.sev === 'High') { t.critHigh++; if (isOpen(f)) t.critHighOpen++; }
  });
  t.pct = t.total ? Math.round(t.closed / t.total * 100) : 0;
  return t;
}

/* ======================= Dashboard ======================= */
var view = ROOT.getElementById('view');

function renderDashboard() {
  var d = state.dash;
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Dashboard</h1><p class="sub">' + esc(QUARTER) + ' · as of ' + fmt(AS_OF) + '</p></div></div>' +
    '<form class="card filters" aria-label="Dashboard filters" onsubmit="return false">' +
      '<div class="field"><label for="dfApp">Application</label><select class="input" id="dfApp">' + opt('', 'All applications', !d.app) + APPS.map(function (a) { return opt(a.id, a.name, d.app === a.id); }).join('') + '</select></div>' +
      '<div class="field"><label for="dfOwner">Responsible owner</label><select class="input" id="dfOwner">' + opt('', 'All owners', !d.owner) + ownerOptions().map(function (n) { return opt(n, n, d.owner === n); }).join('') + '</select></div>' +
      '<div class="field"><label for="dfSev">Severity</label><select class="input" id="dfSev">' + opt('', 'All severities', !d.sev) + SEVS.map(function (s) { return opt(s, s, d.sev === s); }).join('') + '</select></div>' +
    '</form><div id="dashBody"></div>';
  renderDashBody();
}

function renderDashBody() {
  var d = state.dash;
  var list = state.findings.filter(function (f) { return (!d.app || f.app === d.app) && hasOwner(f, d.owner) && (!d.sev || f.sev === d.sev); });
  var t = tally(list);

  var kpis = kpiLine(t);

  // Findings by status
  var stCounts = STATUSES.map(function (s) { return { s:s, n: list.filter(function (f) { return f.status === s; }).length }; });
  var stMax = Math.max.apply(null, [1].concat(stCounts.map(function (x) { return x.n; })));
  var statusChart = '<div class="srows">' + stCounts.map(function (x) {
    return '<div class="srow"><div class="srow-label">' + esc(x.s) + '</div>' +
      '<div class="sbar" role="img" aria-label="' + esc(x.s) + ': ' + x.n + '"><div class="sbar-track ' + ST_CLASS[x.s] + '" style="width:' + (x.n / stMax * 100) + '%">' + (x.n ? '<span style="flex:1;background:var(--c);border-radius:5px"></span>' : '') + '</div></div>' +
      '<div class="srow-num">' + x.n + '</div></div>';
  }).join('') + '</div>';

  var legend = '<div class="legend" aria-hidden="true"><span><i class="lg closed"></i>Closed</span><span><i class="lg open"></i>Open</span><span><i class="lg overdue"></i>Overdue (striped)</span></div>';
  var sevRows = SEVS.map(function (s) { var x = tally(list.filter(function (f) { return f.sev === s; })); x.label = s; return x; });
  var ownerLabels = []; list.forEach(function (f) { var n = ownerText(f); if (ownerLabels.indexOf(n) === -1) ownerLabels.push(n); });
  var ownerRows = ownerLabels.map(function (n) { var x = tally(list.filter(function (f) { return ownerText(f) === n; })); x.label = n; return x; })
    .sort(function (a, b) { return b.total - a.total || (a.label < b.label ? -1 : 1); });

  // Assessment progress (applications)
  var apps = APPS.filter(function (a) { return !d.app || a.id === d.app; });
  var segs = ASSESS.map(function (s) { return { s:s, n: apps.filter(function (a) { return a.status === s; }).length }; });
  var done = segs[0].n;
  var segbar = '<div class="segbar" role="img" aria-label="' + esc(segs.map(function (x) { return x.s + ' ' + x.n; }).join(', ')) + '">' +
    segs.filter(function (x) { return x.n; }).map(function (x) { return '<span class="as-' + slug(x.s) + '" style="flex:' + x.n + '">' + x.n + '</span>'; }).join('') + '</div>';
  var statlist = '<ul class="statlist">' + segs.map(function (x) { return '<li><i class="lg as-' + slug(x.s) + '" aria-hidden="true"></i>' + esc(x.s) + '<b>' + x.n + '</b></li>'; }).join('') + '</ul>';

  // Needs attention
  var attn = list.filter(function (f) { return isOpen(f) && (f.sev === 'Critical' || f.sev === 'High'); }).sort(function (a, b) {
    var oa = isOverdue(a) ? 0 : 1, ob = isOverdue(b) ? 0 : 1; if (oa !== ob) return oa - ob;
    var ra = a.status === 'Reopened' ? 0 : 1, rb = b.status === 'Reopened' ? 0 : 1; if (ra !== rb) return ra - rb;
    if (SEV_RANK[a.sev] !== SEV_RANK[b.sev]) return SEV_RANK[a.sev] - SEV_RANK[b.sev];
    return a.target < b.target ? -1 : a.target > b.target ? 1 : 0;
  }).slice(0, 5);
  var attnHtml = attn.length ? '<ul class="attn">' + attn.map(function (f) {
    return '<li><button type="button" class="attn-btn" data-open="' + esc(f.id) + '">' +
      '<span><span class="attn-title">' + esc(f.title) + '</span><span class="attn-meta">' + esc(f.id) + ' · ' + esc(appById(f.app).name) + ' · ' + ownerBadge(f) + '</span></span>' +
      '<span class="attn-right"><span class="badges">' + sevBadge(f.sev) + (f.status === 'Reopened' ? statusBadge('Reopened') : '') + '</span>' +
      (isOverdue(f) ? '<span class="overdue">' + plural(daysOverdue(f), 'day') + ' overdue</span>' : '<span class="muted">Due ' + fmt(f.target) + '</span>') + '</span></button></li>';
  }).join('') + '</ul>' : '<p class="empty">No open critical or high findings for this selection.</p>';

  ROOT.getElementById('dashBody').innerHTML = kpis +
    '<div class="grid-2">' +
      '<section class="card card-pad" aria-labelledby="hSt"><div class="card-head"><h2 id="hSt">Findings by status</h2></div>' + statusChart + '</section>' +
      '<section class="card card-pad" aria-labelledby="hSev"><div class="card-head"><h2 id="hSev">Findings by severity</h2>' + legend + '</div><div class="srows">' + stackRows(sevRows) + '</div></section>' +
    '</div><div class="grid-2">' +
      '<section class="card card-pad" aria-labelledby="hTeam"><div class="card-head"><h2 id="hTeam">Findings by responsible owner</h2>' + legend + '</div><div class="srows">' + stackRows(ownerRows) + '</div></section>' +
      '<div style="display:flex;flex-direction:column;gap:18px">' +
        '<section class="card card-pad" aria-labelledby="hProg"><div class="card-head"><h2 id="hProg">Assessment progress</h2><p class="hint">' + done + ' of ' + APPS.length + ' applications completed</p></div>' + segbar + statlist + '</section>' +
        '<section class="card card-pad" aria-labelledby="hAttn"><div class="card-head"><h2 id="hAttn">Needs attention</h2><p class="hint">Open critical and high, overdue first</p></div>' + attnHtml + '</section>' +
      '</div>' +
    '</div>' + sumDpd();
}

function kpiLine(t) {
  function cell(tone, label, val, note, extra) {
    return '<li class="kl-cell ' + tone + '"><div class="kl-label">' + esc(label) + '</div><div class="kl-val">' + val + '</div>' + (extra || '') + '<div class="kl-note">' + esc(note) + '</div></li>';
  }
  var ch = t.critHigh, cho = t.critHighOpen;
  var chNote = !ch ? 'None in this selection' : !cho ? (ch === 1 ? 'The one is closed' : 'All closed') : cho === ch ? (ch === 1 ? 'Still open' : ch === 2 ? 'Both still open' : 'All ' + ch + ' still open') : cho + ' of ' + ch + ' still open';
  var openNote = !t.open ? 'Nothing open' : t.open === t.total ? 'Nothing has left the queue' : plural(t.total - t.open, 'finding') + ' closed so far';
  var odNote = !t.overdue ? 'Nothing past target date' : t.overdue === t.total ? 'All ' + t.total + ' are past target date' : t.overdue + ' open and past target date';
  var clNote = !t.closed ? 'Nothing verified yet' : t.closed === t.total ? 'All verified' : t.closed + ' verified and finished';
  var bar = '<div class="progress" role="progressbar" aria-label="Remediation complete" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + t.pct + '"><span style="width:' + t.pct + '%"></span></div>';
  return '<section class="kl" aria-label="Findings summary"><ul class="kl-row">' +
    cell('', 'Total findings', t.total, t.app + ' application, ' + t.srv + ' server') +
    cell(cho ? 'red' : '', 'Critical and high', ch, chNote) +
    cell(t.open ? 'amber' : '', 'Open', t.open, openNote) +
    cell(t.overdue ? 'red' : '', 'Overdue', t.overdue, odNote) +
    cell('', 'Closed', t.closed, clNote) +
    cell('', 'Remediation complete', t.pct + '<small>%</small>', t.closed + ' of ' + t.total + ' closed', bar) +
  '</ul></section>';
}
function stackRows(rows) {
  var max = Math.max.apply(null, [1].concat(rows.map(function (r) { return r.total; })));
  function seg(cls, n) { return n ? '<span class="seg-' + cls + '" style="flex:' + n + '"></span>' : ''; }
  return rows.map(function (r) {
    return '<div class="srow"><div class="srow-label">' + esc(r.label) + '<small>' + r.closed + ' closed · ' + r.openOnTime + ' open · ' + r.overdue + ' overdue</small></div>' +
      '<div class="sbar" role="img" aria-label="' + esc(r.label) + ': ' + r.total + ' findings, ' + r.closed + ' closed, ' + r.openOnTime + ' open, ' + r.overdue + ' overdue"><div class="sbar-track" style="width:' + (r.total / max * 100) + '%">' +
      seg('closed', r.closed) + seg('open', r.openOnTime) + seg('overdue', r.overdue) + '</div></div><div class="srow-num">' + r.total + '</div></div>';
  }).join('');
}

/* ======================= Applications ======================= */
function renderApplications() {
  var rows = APPS.map(function (a, i) {
    var list = state.findings.filter(function (f) { return f.app === a.id; });
    var open = list.filter(isOpen).length;
    var crit = list.filter(function (f) { return f.sev === 'Critical'; }).length;
    var oa = ownerFor(a, 'Application'), os = ownerFor(a, 'Server');
    var wfw = oa === os
      ? '<div class="wfw"><span class="row">' + teamBadge(oa, 'Application and server', ownersFor(a, 'Application', oa).join(', ')) + '</span></div>'
      : '<div class="wfw"><span class="row">' + teamBadge(os, 'Server', ownersFor(a, 'Server', os).join(', ')) + '</span><span class="row">' + teamBadge(oa, 'Application', ownersFor(a, 'Application', oa).join(', ')) + '</span></div>';
    return '<tr class="clickable" tabindex="0" data-app="' + a.id + '" aria-label="' + esc(a.name) + ': show its findings">' +
      '<td><span class="cell-title">' + esc(a.name) + '</span><div class="cell-sub">' + a.id + '</div></td>' +
      '<td class="nowrap">' + esc(a.owners && a.owners.length ? a.owners.join(', ') : a.owner) + '</td><td>' + assessBadge(a.status) + '</td>' +
      '<td class="num">' + list.length + '</td><td class="num">' + open + '</td>' +
      '<td class="num">' + (crit ? '<span class="crit-pos">' + crit + '</span>' : '0') + '</td>' +
      '<td>' + wfw + '</td><td class="nowrap">' + fmt(a.nextAssessment) + '</td></tr>';
  }).join('');
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Applications</h1><p class="sub">' + APPS.length + ' applications in scope this quarter</p></div></div>' +
    '<div class="callout" role="note">' + INFO_ICON + '<p><strong>Who fixes what.</strong> The Cloud Team fixes every server finding. ' + exceptionSentence() + ' For all other applications, the application team fixes application findings.</p></div>' +
    '<div class="card"><div class="table-wrap"><table><caption class="sr-only">Applications. Press Enter on a row to see its findings.</caption><thead><tr>' +
    '<th scope="col">Application</th><th scope="col">Owner</th><th scope="col">Assessment</th><th scope="col" class="num">Findings</th><th scope="col" class="num">Open</th><th scope="col" class="num">Critical</th><th scope="col">Who fixes what</th><th scope="col">Next assessment</th>' +
    '</tr></thead><tbody>' + rows + '</tbody></table></div></div>';
}

/* ======================= Findings ======================= */
function renderFindings() {
  var l = state.list;
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Findings</h1><p class="sub">' + esc(QUARTER) + ' · as of ' + fmt(AS_OF) + '</p></div>' +
      '<button type="button" class="btn btn-primary" id="addBtn"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>Add finding</button></div>' +
    '<form class="card filters" aria-label="Finding filters" onsubmit="return false">' +
      '<div class="field"><label for="ffApp">Application</label><select class="input" id="ffApp">' + opt('', 'All applications', !l.app) + APPS.map(function (a) { return opt(a.id, a.name, l.app === a.id); }).join('') + '</select></div>' +
      '<div class="field"><label for="ffSev">Severity</label><select class="input" id="ffSev">' + opt('', 'All severities', !l.sev) + SEVS.map(function (s) { return opt(s, s, l.sev === s); }).join('') + '</select></div>' +
      '<div class="field grow"><label for="ffQ">Search</label><input class="input" id="ffQ" type="search" placeholder="Finding ID or title" value="' + esc(l.q) + '"></div>' +
    '</form>' +
    '<div class="card"><div class="statusbar" id="statusBar" role="group" aria-label="Filter by status"></div>' +
    '<p class="sr-only" id="ffCount" aria-live="polite"></p>' +
    '<div class="table-wrap"><table class="ftable"><caption class="sr-only">Findings, sorted by severity then target date. Press Enter on a row to open it.</caption><thead><tr>' +
    '<th scope="col">Finding ID</th><th scope="col">Application</th><th scope="col">Vulnerability</th><th scope="col">Type</th><th scope="col">Severity</th><th scope="col">Responsible owner</th><th scope="col">Status</th><th scope="col">UAT</th><th scope="col">Prod</th><th scope="col">Target date</th>' +
    '</tr></thead><tbody id="ffBody"></tbody></table></div></div>';
  if (!ME.can_add) { var ab = ROOT.getElementById('addBtn'); if (ab) ab.parentNode.removeChild(ab); }
  renderFindingsBody();
}

function baseFiltered() {
  var l = state.list, q = l.q.trim().toLowerCase();
  return state.findings.filter(function (f) {
    if (l.app && f.app !== l.app) return false;
    if (l.sev && f.sev !== l.sev) return false;
    if (q && (f.id + ' ' + f.title).toLowerCase().indexOf(q) === -1) return false;
    return true;
  });
}

function renderFindingsBody() {
  var l = state.list, base = baseFiltered();
  var list = base.filter(function (f) { return !l.status || f.status === l.status; }).sort(function (a, b) {
    if (SEV_RANK[a.sev] !== SEV_RANK[b.sev]) return SEV_RANK[a.sev] - SEV_RANK[b.sev];
    if (a.target !== b.target) return a.target < b.target ? -1 : 1;
    return a.id < b.id ? -1 : 1;
  });

  var sbFocus = ROOT.activeElement && ROOT.activeElement.getAttribute('data-status');
  ROOT.getElementById('statusBar').innerHTML = [''].concat(STATUSES).map(function (s) {
    var n = s ? base.filter(function (f) { return f.status === s; }).length : base.length;
    return '<button type="button" class="sb-btn" data-status="' + esc(s || 'all') + '" aria-pressed="' + (l.status === s ? 'true' : 'false') + '">' +
      (s ? '<span class="dot ' + ST_CLASS[s] + '" aria-hidden="true"></span>' : '') + esc(s || 'All') + '<span class="n">' + n + '</span></button>';
  }).join('');
  if (sbFocus) { var b = ROOT.querySelector('.sb-btn[data-status="' + sbFocus + '"]'); if (b) b.focus(); }

  ROOT.getElementById('ffCount').textContent = 'Showing ' + plural(list.length, 'finding');
  ROOT.getElementById('ffBody').innerHTML = list.length ? list.map(function (f) {
    var tgt = fmt(f.target) + (isOverdue(f) ? '<div class="overdue">' + plural(daysOverdue(f), 'day') + ' overdue</div>' : '');
    return '<tr class="clickable" tabindex="0" data-open="' + esc(f.id) + '" aria-label="' + esc(f.id + ', ' + f.title + ', ' + f.status) + '">' +
      '<td class="nowrap"><strong>' + esc(f.id) + '</strong></td>' +
      '<td>' + esc(appById(f.app).name) + '</td>' +
      '<td class="cell-title">' + esc(f.title) + '</td>' +
      '<td>' + esc(f.type) + '</td>' +
      '<td>' + sevBadge(f.sev) + '</td>' +
      '<td><div class="badges">' + ownerBadge(f) + overrideBadge(f) + '</div></td>' +
      '<td><div class="badges">' + statusBadge(f.status) + justBadge(f) + '</div></td>' +
      '<td>' + envCell(f.uat) + '</td><td>' + envCell(f.prod) + '</td>' +
      '<td class="nowrap">' + tgt + '</td></tr>';
  }).join('') : '<tr><td colspan="10" class="empty">No findings match these filters. Try clearing the search or choosing All.</td></tr>';
}

/* ======================= Team workload ======================= */
function renderTeams() {
  var all = state.findings, cloud = all.filter(function (f) { return f.team === CLOUD; });
  var special = APPS.filter(function (a) { return a.cloudOwnsApplication; }).map(function (a) { return a.id; });
  var name = special.length ? appById(special[0]).name : 'Special-case apps';
  function inSpecial(f) { return special.indexOf(f.app) !== -1; }
  var g1 = cloud.filter(function (f) { return inSpecial(f) && f.type === 'Application'; });
  var g2 = cloud.filter(function (f) { return inSpecial(f) && f.type === 'Server'; });
  var g3 = cloud.filter(function (f) { return !inSpecial(f) && f.type === 'Server'; });
  function cc(k, l) { return '<div class="cc"><div class="k">' + esc(k) + '</div><div class="v">' + l.length + '</div><div class="s">' + l.filter(isOpen).length + ' open</div></div>'; }

  var rows = TEAMS.map(function (tm) {
    var t = tally(all.filter(function (f) { return f.team === tm; }));
    return '<tr' + (tm === CLOUD ? ' class="cloud-row"' : '') + '><th scope="row">' + teamBadge(tm) + '</th>' +
      '<td class="num">' + t.total + '</td><td class="num">' + t.app + '</td><td class="num">' + t.srv + '</td><td class="num">' + t.open + '</td>' +
      '<td class="num">' + (t.overdue ? '<span class="overdue">' + t.overdue + '</span>' : '0') + '</td><td class="num">' + t.critHigh + '</td>' +
      '<td><div class="complete-cell"><div class="progress" role="progressbar" aria-label="' + esc(tm) + ' completion" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + t.pct + '"><span style="width:' + t.pct + '%"></span></div><span>' + t.pct + '%</span></div></td></tr>';
  }).join('');

  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Team workload</h1><p class="sub">Findings assigned to each team</p></div></div>' +
    '<section class="card card-pad" style="margin-bottom:18px" aria-labelledby="hCloud"><div class="card-head"><h2 id="hCloud">Cloud Team</h2><p class="hint">' + plural(cloud.length, 'finding') + ' assigned</p></div>' +
      '<div class="cloud-cards">' + cc(name + ' application findings', g1) + cc(name + ' server findings', g2) + cc('Other applications, server findings only', g3) + '</div>' +
      '<div class="callout" role="note" style="margin:0">' + INFO_ICON + '<p>The Cloud Team owns both application and server findings for ' + specialNames() + '. For every other application, the Cloud Team owns server findings only. Their application findings sit with the application teams below.</p></div></section>' +
    '<section class="card" aria-labelledby="hTeams"><div class="card-pad" style="padding-bottom:8px"><h2 id="hTeams">All teams</h2></div><div class="table-wrap"><table><thead><tr>' +
    '<th scope="col">Team</th><th scope="col" class="num">Assigned</th><th scope="col" class="num">Application-level</th><th scope="col" class="num">Server-level</th><th scope="col" class="num">Open</th><th scope="col" class="num">Overdue</th><th scope="col" class="num">Critical and high</th><th scope="col">Completion</th>' +
    '</tr></thead><tbody>' + rows + '</tbody></table></div></section>';
}

/* ======================= Finding detail ======================= */
var detailDlg = ROOT.getElementById('detailDlg');
/* The status moves come from the Frappe Workflow on the server (api.status_choices).
   moves === null means the workflow is not set up, so the built-in list is used. */
var statusMoves = { id: null, status: null, moves: undefined };
function statusOptions(f) {
  var m = statusMoves;
  if (m.id !== f.id || m.status !== f.status) { loadStatusMoves(f); m = statusMoves; }
  if (m.moves === undefined) return opt(f.status, f.status, true) + '<option disabled>Loading allowed moves…</option>';
  if (m.moves === null) {
    // Closed: VAPT Managers (the SDLs) only. Reopened: coordinators only. Managers can do nothing else.
    return STATUSES.map(function (s) {
      var no = !canEditFinding(f) || (s === 'Closed' ? !ME.can_close : COORD_ONLY.indexOf(s) !== -1 && !ME.can_add);
      return opt(s, s, s === f.status, no && s !== f.status);
    }).join('');
  }
  return opt(f.status, f.status, true) + m.moves.map(function (x) {
    return opt(x.status, x.status + (x.blocked ? ' (' + x.blocked + ')' : ''), false, !!x.blocked);
  }).join('');
}
function loadStatusMoves(f) {
  var key = { id: f.id, status: f.status, moves: undefined };
  statusMoves = key;
  function fill(moves) {
    if (statusMoves !== key) return;
    key.moves = moves;
    var sel = detailDlg.querySelector('#statusSel');
    if (sel && state.openId === f.id) sel.innerHTML = statusOptions(f);
  }
  api('status_choices', { finding: f.id }).then(function (r) { fill(r && r.moves !== undefined ? r.moves : null); }, function () { fill(null); });
}
function openDetail(id) {
  if (!byId(id)) return;
  state.openId = id; state.editJust = false;
  statusMoves = { id: null, status: null, moves: undefined };
  renderDetail();
  if (!detailDlg.open) detailDlg.showModal();
  ROOT.getElementById('dlgTitle').focus();
}
function envRow(f, env) {
  var e = env === 'UAT' ? f.uat : f.prod, k = env.toLowerCase(), locked = isClosed(f) || !canEditFinding(f);
  return '<span class="env-name" id="' + k + 'Lbl">' + env + '</span>' +
    '<select class="input" id="' + k + 'State" aria-labelledby="' + k + 'Lbl" aria-describedby="envNote"' + (locked ? ' disabled' : '') + '>' +
      ENV_STATES.map(function (s) { return opt(s, s, e.state === s); }).join('') + '</select>' +
    '<input class="input" type="date" id="' + k + 'Date" aria-label="' + env + ' fixed date" value="' + esc(e.date || '') + '"' + (locked || e.state !== 'Fixed' ? ' disabled' : '') + ' max="' + today() + '">';
}
function renderDetail() {
  var f = byId(state.openId); if (!f) return;
  var app = appById(f.app), lu = lastUpdated(f), def = ownerFor(f.app, f.type);
  var hist = sortedHistory(f).map(function (h) {
    return '<li><div class="h-date">' + fmt(h.date) + ', ' + esc(h.time) + ' · ' + esc(h.by) + '</div><div>' + esc(h.text) + '</div></li>';
  }).join('');
  detailDlg.innerHTML =
    '<div class="dlg-head"><div><div class="dlg-ids">' + esc(f.id) + ' · ' + esc(app.id) + ' ' + esc(app.name) + '</div>' +
      '<h2 id="dlgTitle" tabindex="-1">' + esc(f.title) + '</h2>' +
      '<div class="badges">' + sevBadge(f.sev) + statusBadge(f.status) + justBadge(f) + ownerBadge(f) + overrideBadge(f) +
        (isOverdue(f) ? '<span class="badge tint overdue-badge">' + plural(daysOverdue(f), 'day') + ' overdue</span>' : '') + '</div></div>' +
      '<button type="button" class="icon-btn" data-close aria-label="Close">' + CLOSE_ICON + '</button></div>' +
    '<div class="dlg-body"><div class="dlg-grid">' +
      '<div class="dlg-main">' +
        '<section><h3 class="sec">Description</h3><p>' + esc(f.desc) + '</p></section>' +
        '<section><h3 class="sec">Recommendation</h3><p>' + esc(f.rec) + '</p></section>' +
        '<section><h3 class="sec">Details</h3><dl class="facts">' +
          '<dt>Type</dt><dd>' + esc(f.type) + '-level</dd>' +
          '<dt>' + (f.type === 'Server' ? 'Server' : 'Component') + '</dt><dd>' + esc(f.component) + '</dd>' +
          '<dt>CVSS</dt><dd>' + (f.cvss == null ? '-' : f.cvss.toFixed(1)) + ' (' + esc(f.sev) + ')</dd>' +
          (f.cvssVector ? '<dt>CVSS vector</dt><dd>' + esc(f.cvssVector) + '</dd>' : '') +
          (f.vendorStatus ? '<dt>Vendor status</dt><dd>' + esc(f.vendorStatus) + '</dd>' : '') +
          (f.cause ? '<dt>Cause</dt><dd>' + esc(f.cause) + '</dd>' : '') +
          (f.impact ? '<dt>Impact</dt><dd>' + esc(f.impact) + '</dd>' : '') +
          (f.responsibility ? '<dt>Responsibility</dt><dd>' + esc(f.responsibility) + '</dd>' : '') +
          (f.difficulty ? '<dt>Difficulty</dt><dd>' + esc(f.difficulty) + '</dd>' : '') +
          (f.vendorId ? '<dt>Report ID</dt><dd>' + esc(f.vendorId) + '</dd>' : '') +
          '<dt>Engineer</dt><dd>' + esc(f.engineer) + '</dd>' +
          '<dt>Identified</dt><dd>' + fmt(f.identified) + '</dd>' +
          '<dt>Target date</dt><dd>' + fmt(f.target) + ' <span class="muted">(' + SLA[f.sev] + '-day SLA)</span></dd>' +
          '<dt>Closed</dt><dd>' + (f.closed ? fmt(f.closed) : 'Not closed') + '</dd>' +
        '</dl><p class="last-upd">Last updated ' + fmt(lu.date) + ', ' + esc(lu.time) + ' by ' + esc(lu.by) + '</p></section>' +
        '<section><h3 class="sec">Why this owner</h3><p class="why">' + esc(ownerReason(f.app, f.type)) +
          (f.overridden ? ' The default owner (' + esc(def) + ') was overridden; see the history for the reason.' : '') + '</p></section>' +
        '<section><h3 class="sec">History <span class="muted" style="text-transform:none;letter-spacing:0;font-weight:400">(newest first)</span></h3><ol class="history">' + hist + '</ol></section>' +
      '</div>' +
      '<div class="dlg-side">' +
        '<div class="panel"><div class="field"><label for="statusSel">Status</label><select class="input" id="statusSel"' + (canEditFinding(f) ? '' : ' disabled') + '>' +
          statusOptions(f) + '</select>' +
          '<span class="hint">Shows only the moves your role can make now (set in the VAPT Finding Status workflow). Changes save immediately.</span></div></div>' +
        '<div class="panel" role="group" aria-labelledby="envHead"><h3 class="sec" id="envHead">Environments</h3>' +
          '<div class="env-grid">' + envRow(f, 'UAT') + envRow(f, 'Prod') + '</div>' +
          '<p class="hint" id="envNote" style="margin-top:8px">' + (isClosed(f) ? 'Reopen the finding to change these.' : !canEditFinding(f) ? (ME.can_write || ME.role === 'VAPT Manager' ? 'Only the owning team, the application\'s SDL or the coordinator can change this finding.' : 'Your role can view but not change these.') : 'Choosing Fixed sets the date to today. You can edit it.') + '</p></div>' +
        justPanel(f) +
        (ME.can_override_owner ? '<form class="panel" id="ownerForm" novalidate><h3 class="sec">Change owner</h3>' +
          '<div class="field"><label for="ownerTeam">Move to team (the owner follows the team)</label><select class="input" id="ownerTeam">' + TEAMS.map(function (t) { return opt(t, t, t === f.team); }).join('') + '</select></div>' +
          '<div class="field"><label for="ownerReason">Reason (required)</label><textarea class="input" id="ownerReason" aria-describedby="ownerErr" placeholder="Why should another team own this finding?"></textarea><p class="field-err" id="ownerErr" role="alert"></p></div>' +
          '<button type="submit" class="btn btn-ghost btn-sm">Change owner</button></form>' : '') +
      '</div>' +
    '</div></div>';
}

function justPanel(f) {
  var j = f.justification, canEdit = canEditFinding(f) && !isClosed(f), editing = canEdit && (!j || state.editJust);
  var h = '<div class="panel" id="justPanel"><h3 class="sec">Justification for not closing</h3>';
  if (j && !editing) {
    h += '<p class="just-cat">' + esc(j.category) + '</p><p class="just-quote">' + esc(j.text) + '</p>' +
      '<p class="just-by">Written by ' + esc(j.by) + (j.on ? ', ' + fmt(j.on.slice(0, 10)) + ' ' + esc(j.on.slice(11)) : '') + '</p>' +
      (canEdit ? '<div class="just-actions"><button type="button" class="btn btn-ghost btn-sm" id="justEdit">Edit</button><button type="button" class="btn btn-ghost btn-sm" id="justClear">Remove</button></div>' : '');
  } else if (editing) {
    h += '<form class="just-form" id="justForm" novalidate>' +
      '<p class="hint" style="margin:0 0 10px">Use this when the team cannot fix the finding and has a valid reason. The reason is saved with your name and the date, and it appears in the history.</p>' +
      '<div class="field"><label for="justCat">Reason category</label><select class="input" id="justCat">' + opt('', 'Choose a reason', !j) + JUST_CATS.map(function (c) { return opt(c, c, !!j && j.category === c); }).join('') + '</select></div>' +
      '<div class="field"><label for="justText">Justification</label><textarea class="input" id="justText" aria-describedby="justErr" placeholder="What stops the team from closing this, and what has been done or decided instead?">' + esc(j ? j.text : '') + '</textarea><p class="field-err" id="justErr" role="alert"></p></div>' +
      '<div class="just-actions"><button type="submit" class="btn btn-primary btn-sm">Save justification</button>' + (j ? '<button type="button" class="btn btn-ghost btn-sm" id="justCancel">Cancel</button>' : '') + '</div></form>';
  } else {
    h += '<p class="hint" style="margin:0">' + (j ? '' : isClosed(f) ? 'No justification was recorded.' : 'No justification recorded. Your role can view but not add one.') + '</p>';
  }
  return h + '</div>';
}
function saveJustification(id, category, text) {
  state.editJust = false;
  return api('set_justification', { finding: id, category: category, justification: text }).then(function () { return saved('Justification saved'); }, failed);
}
function clearJustification(id) {
  state.editJust = false;
  return api('clear_justification', { finding: id }).then(function () { return saved('Justification removed'); }, failed);
}

/* ======================= Add finding ======================= */
var addDlg = ROOT.getElementById('addDlg');
function openAdd() {
  var pre = state.list.app || APPS[0].id;
  addDlg.innerHTML =
    '<form id="addForm" novalidate><div class="dlg-head"><div><div class="dlg-ids">' + esc(QUARTER) + '</div><h2 id="addTitle" tabindex="-1">Add finding</h2></div>' +
    '<button type="button" class="icon-btn" data-close aria-label="Close">' + CLOSE_ICON + '</button></div><div class="dlg-body">' +
      '<div class="field"><label for="afApp">Application</label><select class="input" id="afApp">' + APPS.map(function (a) { return opt(a.id, a.name + ' (' + a.id + ')', a.id === pre); }).join('') + '</select></div>' +
      '<fieldset class="field"><legend class="lbl">Finding type</legend><div class="radio-row">' +
        '<label><input type="radio" name="afType" value="Application" checked> Application-level</label>' +
        '<label><input type="radio" name="afType" value="Server"> Server-level</label></div></fieldset>' +
      '<div class="field"><label for="afTitle">Title</label><input class="input" id="afTitle" aria-describedby="afErr"><p class="field-err" id="afErr" role="alert"></p></div>' +
      '<div class="field"><label for="afSev">Severity</label><select class="input" id="afSev">' + SEVS.map(function (s) { return opt(s, s, s === 'High'); }).join('') + '</select></div>' +
      '<div class="preview" id="afPreview" aria-live="polite"></div>' +
      '<div class="dlg-actions"><button type="button" class="btn btn-ghost" data-close>Cancel</button><button type="submit" class="btn btn-primary">Save finding</button></div>' +
    '</div></form>';
  updatePreview();
  addDlg.showModal();
  ROOT.getElementById('afTitle').focus();
}
function addValues() {
  var r = addDlg.querySelector('input[name="afType"]:checked');
  return { app: ROOT.getElementById('afApp').value, type: r ? r.value : 'Application', title: ROOT.getElementById('afTitle').value, sev: ROOT.getElementById('afSev').value };
}
function updatePreview() {
  var v = addValues(), team = ownerFor(v.app, v.type);
  ROOT.getElementById('afPreview').innerHTML = '<span>Responsible owner will be set to <strong>' + esc(ownersFor(v.app, v.type, team).join(', ')) + '</strong>.</span>' + teamBadge(team, null, ownersFor(v.app, v.type, team).join(', ')) +
    '<span class="hint" style="flex-basis:100%">Target date ' + fmt(addDays(today(), SLA[v.sev])) + ' (' + SLA[v.sev] + '-day ' + esc(v.sev) + ' SLA).</span>';
}

/* ======================= Routing & refresh ======================= */
/* ======================= Summary page (numbers come from vaptData.js) ======================= */
var SEV_CLASS = { High:'sv-high', Medium:'sv-medium', Low:'sv-low', Info:'sv-info' };
var DASH_EN = '<span class="dash" aria-label="none">–</span>';
var PAGE_SIZE = 25;
var DPD_BUCKETS = [
  ['overdue', 'Overdue'],
  ['1-30', '1–30 days'],
  ['31-60', '31–60 days'],
  ['61-90', '61–90 days'],
  ['91-180', '91–180 days'],
  ['180+', 'Beyond 180 days']
];
var CHEVRON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';
// Vulnerability Details filters: each is a list of ticked values; an empty list means All
function sumDefaults() { return { application:[], type:[], title:[], severity:[], status:[], reported:[], aging:['>180D'] }; }
function sumCleared() { return { application:[], type:[], title:[], severity:[], status:[], reported:[], aging:[] }; }
function dpdDefaults() { return { application:'All', severity:'All', owner:'All', status:'Not closed', bucket:'overdue', order:'desc', page:1 }; }
state.sum = { det: sumDefaults(), dpd: dpdDefaults(), page: 1, rev: { key:'total', dir:-1 }, age: { key:'application', dir:1 }, closed: {}, data: null };

function sumFindings() {
  var d = state.dash;
  return state.findings.filter(function (f) { return (!d.app || f.app === d.app) && hasOwner(f, d.owner) && (!d.sev || f.sev === d.sev); });
}
function sumBuild() {
  if (!window.VaptData) return null;
  state.sum.data = VaptData.build(sumFindings(), {
    asOf: AS_OF,
    applicationName: function (f) { return appById(f.app).name; },
    typeOf: function (f) { return f.type === 'Server' ? 'Server' : (appById(f.app).appType || 'Web Application'); }
  });
  return state.sum.data;
}
function sumNum(n) { return n ? String(n) : DASH_EN; }
function sumSum(o) { return VaptData.CHART_ORDER.reduce(function (s, k) { return s + (o[k] || 0); }, 0); }

function renderSummary() {
  var d = state.dash;
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Summary</h1><p class="sub">' + esc(QUARTER) + ' · as of ' + fmt(AS_OF) + '</p></div></div>' +
    '<form class="card filters" aria-label="Summary filters" onsubmit="return false">' +
      '<div class="field"><label for="sfApp">Application</label><select class="input" id="sfApp">' + opt('', 'All applications', !d.app) + APPS.map(function (a) { return opt(a.id, a.name, d.app === a.id); }).join('') + '</select></div>' +
      '<div class="field"><label for="sfOwner">Responsible owner</label><select class="input" id="sfOwner">' + opt('', 'All owners', !d.owner) + ownerOptions().map(function (n) { return opt(n, n, d.owner === n); }).join('') + '</select></div>' +
      '<div class="field"><label for="sfSev">Severity</label><select class="input" id="sfSev">' + opt('', 'All severities', !d.sev) + SEVS.map(function (s) { return opt(s, s, d.sev === s); }).join('') + '</select></div>' +
    '</form><div id="sumBody"></div>';
  renderSumBody();
  loadTrend();   // closed findings from every quarter, for "Closed findings over time"
}

function sumKpis(D) {
  var aged = sumSum(D.agedBySeverity), hi = D.openBySeverity.High, open = D.openVulnerabilities, total = D.totalVulnerabilities;
  var apps = {}; D.details.forEach(function (r) { apps[r.application] = 1; });
  var nApps = Object.keys(apps).length;
  function cell(tone, label, val, note) { return '<li class="kl-cell ' + tone + '"><div class="kl-label">' + esc(label) + '</div><div class="kl-val">' + val + '</div><div class="kl-note">' + esc(note) + '</div></li>'; }
  return '<section class="kl" aria-label="Summary figures"><ul class="kl-row four">' +
    cell('', 'Total vulnerabilities', total, total ? plural(total, 'finding') + ' across ' + plural(nApps, 'application') : 'No findings in this selection') +
    cell(open ? 'amber' : '', 'Open', open, !total ? 'Nothing to show' : !open ? 'Everything is closed' : open === total ? 'None has been closed yet' : open + ' of ' + total + ' still open') +
    cell(aged ? 'amber' : '', 'Aged 90+ days', aged, !aged ? 'No open finding is older than 90 days' : aged + (aged === 1 ? ' open finding is' : ' open findings are') + ' older than 90 days') +
    cell(hi ? 'red' : '', 'High severity open', hi, !hi ? 'No high-severity finding is open' : hi + ' high-severity ' + (hi === 1 ? 'finding' : 'findings') + ' still open') +
  '</ul></section>';
}
/* All findings by severity in one chart: each bar is split into open (solid) and closed (light).
   Click the severity name for all of them, or a part of the bar for just the open or closed ones. */
/* One row of the Summary severity charts (classes spl-*, kept apart from the Dashboard's .sbar).
   len: bar length value; parts: [{n, cls, chart, what}] filling the bar; name click uses nameChart. */
function splRow(k, len, max, parts, value, nameChart, nameLabel) {
  return '<div class="spl-row ' + SEV_CLASS[k] + (len ? '' : ' spl-zero') + '">' +
    '<button type="button" class="spl-name" data-chart="' + nameChart + '" data-sev="' + k + '" aria-label="' + esc(nameLabel) + '">' +
      '<i class="sev-dot" aria-hidden="true"></i>' + k + '</button>' +
    '<span class="spl-area"><span class="spl-bar" style="width:' + (len / max * 100).toFixed(1) + '%">' +
      parts.filter(function (p) { return p.n; }).map(function (p) {
        return '<button type="button" class="spl-seg ' + p.cls + '" style="flex:' + p.n + ' 1 0" data-chart="' + p.chart + '" data-sev="' + k + '" title="' + esc(p.n + ' ' + p.what) + '" aria-label="' + esc(p.n + ' ' + p.what + ' ' + k + '. Show them in the details table.') + '"></button>';
      }).join('') +
    '</span></span><span class="spl-val">' + value + '</span></div>';
}
function splCard(id, title, sub, wide, rowsHtml) {
  return '<section class="sum-card' + (wide ? ' span2' : '') + '" aria-labelledby="' + id + '"><h2 id="' + id + '">' + esc(title) + '</h2>' +
    '<p class="sum-sub">' + sub + '</p><div class="spl-list" role="group" aria-labelledby="' + id + '">' + rowsHtml + '</div></section>';
}
function sumSplitChart(id, title, all, open) {
  var max = Math.max.apply(null, [1].concat(VaptData.CHART_ORDER.map(function (k) { return all[k] || 0; })));
  var key = '<span class="spl-key"><i class="spl-open" aria-hidden="true"></i>Open</span><span class="spl-key"><i class="spl-closed" aria-hidden="true"></i>Closed</span>';
  return splCard(id, title, 'All findings by severity, open and closed. ' + key, true, VaptData.CHART_ORDER.map(function (k) {
    var t = all[k] || 0, o = open[k] || 0;
    return splRow(k, t, max, [{ n:o, cls:'spl-open', chart:'cOpen', what:'open' }, { n:t - o, cls:'spl-closed', chart:'cClosed', what:'closed' }],
      '<b>' + o + '</b> open / ' + t, 'cAll', k + ': ' + t + ' findings, ' + o + ' open. Show all ' + k + ' findings in the details table.');
  }).join(''));
}
/* Aged chart drawn the same way: each bar is the open findings of that severity,
   solid = older than 90 days, light = the other open ones */
function sumAgedChart(id, title, aged, open) {
  var max = Math.max.apply(null, [1].concat(VaptData.CHART_ORDER.map(function (k) { return open[k] || 0; })));
  var key = '<span class="spl-key"><i class="spl-open" aria-hidden="true"></i>Older than 90 days</span><span class="spl-key"><i class="spl-closed" aria-hidden="true"></i>Other open</span>';
  return splCard(id, title, 'Open findings by age. ' + key, false, VaptData.CHART_ORDER.map(function (k) {
    var a = aged[k] || 0, o = open[k] || 0;
    return splRow(k, o, max, [{ n:a, cls:'spl-open', chart:'cAged', what:'older than 90 days' }, { n:o - a, cls:'spl-closed', chart:'cOpen', what:'open' }],
      '<b>' + a + '</b> of ' + o + ' open', 'cAged', k + ': ' + a + ' of ' + o + ' open findings are older than 90 days. Show them in the details table.');
  }).join(''));
}
function sortArrow(t, key) { return t.key === key ? (t.dir > 0 ? '▲' : '▼') : '▲'; }
function sortAttr(t, key) { return t.key === key ? (t.dir > 0 ? 'ascending' : 'descending') : 'none'; }
function thBtn(tbl, key, text, t) {
  return '<th scope="col" aria-sort="' + sortAttr(t, key) + '"><button type="button" class="th-btn" data-sort="' + tbl + '" data-key="' + key + '">' + esc(text) + '<span class="arr" aria-hidden="true">' + sortArrow(t, key) + '</span></button></th>';
}
function cmp(a, b, dir) { return (a < b ? -1 : a > b ? 1 : 0) * dir; }

function sumRevTable(D) {
  var t = state.sum.rev, rows = D.revalidationByApp.rows.slice(), tot = D.revalidationByApp.totals, ord = VaptData.TABLE_ORDER;
  rows.sort(function (a, b) {
    if (t.key === 'application') return cmp(a.application.toLowerCase(), b.application.toLowerCase(), t.dir);
    var av = t.key === 'total' ? a.total : a.counts[t.key], bv = t.key === 'total' ? b.total : b.counts[t.key];
    return cmp(av, bv, t.dir) || cmp(a.application.toLowerCase(), b.application.toLowerCase(), 1);
  });
  var head = thBtn('rev', 'application', 'Application Name', t) + ord.map(function (s) { return thBtn('rev', s, s, t); }).join('') + thBtn('rev', 'total', 'Total', t);
  var body = rows.length ? rows.map(function (r) {
    return '<tr><td>' + esc(r.application) + '</td>' + ord.map(function (s) { return '<td>' + sumNum(r.counts[s]) + '</td>'; }).join('') + '<td><strong>' + r.total + '</strong></td></tr>';
  }).join('') : '<tr><td colspan="6" class="empty">No open findings in this selection.</td></tr>';
  var foot = '<tr><td>Total</td>' + ord.map(function (s) { return '<td>' + tot.counts[s] + '</td>'; }).join('') + '<td>' + tot.total + '</td></tr>';
  return '<section class="tbl-card" aria-labelledby="hRev"><div class="sum-head"><h2 id="hRev">Open Vulnerability Revalidation Summary</h2><p class="sum-sub" style="margin:0">Open findings per application and severity. Click a heading to sort.</p></div>' +
    '<div class="tbl-wrap" tabindex="0" role="region" aria-labelledby="hRev"><table class="sum-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody><tfoot>' + foot + '</tfoot></table></div></section>';
}
function sumAgeTable(D) {
  var t = state.sum.age, G = D.ageingBySeverityAndApp, bk = VaptData.BUCKETS;
  var head = thBtn('age', 'application', 'Severity / Application', t) + bk.map(function (b) { return thBtn('age', b, b, t); }).join('');
  var body = '';
  G.groups.forEach(function (g) {
    if (!g.total) return;
    var open = !state.sum.closed[g.severity];
    body += '<tr class="grp"><td><button type="button" class="grp-btn" data-toggle="' + g.severity + '" aria-expanded="' + open + '" aria-controls="ag-' + g.severity + '">' + CHEVRON +
      '<i class="sev-dot ' + SEV_CLASS[g.severity] + '" aria-hidden="true"></i>' + g.severity + '</button></td>' + bk.map(function (b) { return '<td>' + sumNum(g.buckets[b]) + '</td>'; }).join('') + '</tr>';
    var apps = g.apps.slice().sort(function (a, b) {
      if (t.key === 'application') return cmp(a.application.toLowerCase(), b.application.toLowerCase(), t.dir);
      return cmp(a.buckets[t.key], b.buckets[t.key], t.dir) || cmp(a.application.toLowerCase(), b.application.toLowerCase(), 1);
    });
    apps.forEach(function (a) {
      body += '<tr class="sub" id="ag-' + g.severity + '"' + (open ? '' : ' hidden') + ' data-grp="' + g.severity + '"><td>' + esc(a.application) + '</td>' + bk.map(function (b) { return '<td>' + sumNum(a.buckets[b]) + '</td>'; }).join('') + '</tr>';
    });
  });
  if (!body) body = '<tr><td colspan="5" class="empty">No open findings older than 30 days in this selection.</td></tr>';
  var foot = '<tr><td>Total</td>' + bk.map(function (b) { return '<td>' + G.totals.buckets[b] + '</td>'; }).join('') + '</tr>';
  return '<section class="tbl-card" aria-labelledby="hAge"><div class="sum-head"><h2 id="hAge">Application Vulnerability Ageing Summary</h2><p class="sum-sub" style="margin:0">Open findings by severity, then application, by age.' +
    (G.underThirtyOne ? ' ' + plural(G.underThirtyOne, 'open finding') + ' reported in the last 30 days ' + (G.underThirtyOne === 1 ? 'is' : 'are') + ' not counted here.' : '') + '</p></div>' +
    '<div class="tbl-wrap" tabindex="0" role="region" aria-labelledby="hAge"><table class="sum-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody><tfoot>' + foot + '</tfoot></table></div></section>';
}

function detOptions(D) {
  function uniq(key) { var m = {}; D.details.forEach(function (r) { if (r[key]) m[r[key]] = 1; }); return Object.keys(m).sort(); }
  var months = {}; D.details.forEach(function (r) { if (r.reported) months[VaptData.monthKey(r.reported)] = 1; });
  return { apps: uniq('application'), types: uniq('type'), titles: uniq('title'), months: Object.keys(months).sort().reverse() };
}
function sel(id, label, all, items, cur) {
  return '<div class="field"><label for="' + id + '">' + esc(label) + '</label><select class="input" id="' + id + '">' + opt('All', all, cur === 'All') +
    items.map(function (i) { return opt(i[0], i[1], cur === i[0]); }).join('') + '</select></div>';
}
/* A filter with checkboxes: a <details> dropdown listing every option with a tick box.
   key is the filter name in state.sum.det; items are [value, label] pairs. */
function msel(key, label, items, cur) {
  cur = cur || [];
  var names = items.filter(function (i) { return cur.indexOf(i[0]) !== -1; }).map(function (i) { return i[1]; });
  var shown = !cur.length ? 'All' : cur.length === 1 ? (names[0] || cur[0]) : cur.length + ' selected';
  return '<div class="field"><span class="lbl" id="msl-' + key + '">' + esc(label) + '</span>' +
    '<details class="ms" data-ms="' + key + '"' + (state.sum.openMs === key ? ' open' : '') + '>' +
    '<summary class="input" id="mss-' + key + '" aria-labelledby="msl-' + key + ' mss-' + key + '" title="' + esc(names.join(', ') || 'All') + '"><span class="ms-val">' + esc(shown) + '</span></summary>' +
    '<div class="ms-pop" role="group" aria-labelledby="msl-' + key + '">' +
      '<button type="button" class="ms-all" data-ms-all="' + key + '"' + (cur.length ? '' : ' disabled') + '>All (clear ticks)</button>' +
      items.map(function (i, n) {
        return '<label class="ms-opt"><input type="checkbox" id="msc-' + key + '-' + n + '" data-ms-key="' + key + '" value="' + esc(i[0]) + '"' +
          (cur.indexOf(i[0]) !== -1 ? ' checked' : '') + '><span>' + esc(i[1]) + '</span></label>';
      }).join('') +
    '</div></details></div>';
}
function sumDetails(D) {
  var f = state.sum.det, o = detOptions(D);
  var rows = VaptData.filterDetails(D.details, f).sort(function (a, b) { return (b.open - a.open) || (b.age - a.age) || cmp(a.id, b.id, 1); });
  var pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  if (state.sum.page > pages) state.sum.page = pages;
  var from = (state.sum.page - 1) * PAGE_SIZE, slice = rows.slice(from, from + PAGE_SIZE);
  function pair(a) { return a.map(function (x) { return [x, x]; }); }
  var filters = '<form class="det-filters" aria-label="Vulnerability details filters" onsubmit="return false">' +
    msel('application', 'Application Name', pair(o.apps), f.application) +
    msel('type', 'Type', pair(o.types), f.type) +
    msel('title', 'Vulnerability Name', pair(o.titles), f.title) +
    msel('severity', 'Severity', pair(VaptData.TABLE_ORDER), f.severity) +
    msel('status', 'Revalidation Status', [['Not closed', 'Not closed (all open)']].concat(pair(STATUSES)), f.status) +
    msel('reported', 'Reported Date', o.months.map(function (m) { return [m, VaptData.monthLabel(m)]; }), f.reported) +
    msel('aging', 'Aging', [['>180D', '>180D'], ['91-180D', '91-180D'], ['61-90D', '61-90D'], ['31-60D', '31-60D'], ['0-30D', '0-30D'], ['Closed', 'Closed']], f.aging) +
  '</form>';
  var table = '<div class="tbl-wrap" tabindex="0" role="region" aria-label="Vulnerability details table"><table class="sum-table det-table"><thead><tr>' +
    ['Application Name', 'Environment', 'Type', 'Vulnerability Name', 'Severity', 'Reported Date', 'Age (days)', 'Aging bucket', 'Status'].map(function (h) {
      return '<th scope="col" style="padding:0"><span class="th-static' + (h === 'Age (days)' ? ' num' : '') + '" style="display:block">' + h + '</span></th>'; }).join('') + '</tr></thead><tbody>' +
    (slice.length ? slice.map(function (r) {
      return '<tr class="clickable" tabindex="0" data-open="' + esc(r.id) + '" aria-label="' + esc(r.id + ', ' + r.title + ', ' + r.status) + '">' +
        '<td>' + esc(r.application) + '</td><td>' + (r.environment ? esc(r.environment) : DASH_EN) + '</td><td>' + esc(r.type) + '</td><td class="title-cell">' + esc(r.title) + '</td>' +
        '<td class="nowrap"><span class="hbar-name ' + SEV_CLASS[r.severity] + '"><i class="sev-dot" aria-hidden="true"></i>' + r.severity + '</span></td>' +
        '<td class="nowrap">' + fmt(r.reported) + '</td><td class="num">' + r.age + '</td><td>' + esc(r.bucket) + '</td><td class="nowrap">' + esc(r.status) + '</td></tr>';
    }).join('') : '<tr><td colspan="9" class="empty">No findings match these filters. Choose All, or press Clear filters.</td></tr>') + '</tbody></table></div>';
  var pager = '<div class="pager"><span class="grow">' + (rows.length ? 'Showing ' + (from + 1) + '–' + (from + slice.length) + ' of ' + rows.length : '') + '</span>' +
    '<button type="button" class="btn btn-ghost btn-sm" data-page="-1"' + (state.sum.page <= 1 ? ' disabled' : '') + '>Previous</button>' +
    '<span>Page ' + state.sum.page + ' of ' + pages + '</span>' +
    '<button type="button" class="btn btn-ghost btn-sm" data-page="1"' + (state.sum.page >= pages ? ' disabled' : '') + '>Next</button></div>';
  return '<section class="tbl-card" id="detCard" aria-labelledby="hDet"><div class="sum-head"><h2 id="hDet" tabindex="-1">Vulnerability Details</h2></div>' + filters +
    '<div class="det-bar"><span class="det-count" id="detCount" aria-live="polite">' + plural(rows.length, 'finding') + '</span>' +
    '<button type="button" class="btn btn-ghost btn-sm" id="detClear">Clear filters</button>' +
    '<button type="button" class="btn btn-ghost btn-sm" id="detExport"' + (rows.length ? '' : ' disabled') + '>Export CSV</button></div>' + table + pager + '</section>';
}

/* ---- Findings by Aging Past Target: open findings by days past their target date ---- */
function dpdOf(f) { return f.target ? Math.max(0, diffDays(AS_OF, f.target)) : null; }
function dpdBucketOf(f) {
  if (!isOpen(f)) return '';
  var n = dpdOf(f);
  if (!n) return 'notdue';
  return n > 180 ? '180+' : n > 90 ? '91-180' : n > 60 ? '61-90' : n > 30 ? '31-60' : '1-30';
}
function dpdBase() {
  var q = state.sum.dpd;
  return sumFindings().filter(function (f) {
    if (q.application !== 'All' && f.app !== q.application) return false;
    if (q.severity !== 'All' && f.sev !== q.severity) return false;
    if (q.owner !== 'All' && !hasOwner(f, q.owner)) return false;
    if (q.status === 'Not closed' ? isClosed(f) : f.status !== q.status) return false;
    return true;
  });
}
function dpdMatches(f, bucket) { var b = dpdBucketOf(f); return bucket === 'overdue' ? (b !== '' && b !== 'notdue') : b === bucket; }
function dpdRows(base) {
  var q = state.sum.dpd, dir = q.order === 'asc' ? 1 : -1;
  return base.filter(function (f) { return dpdMatches(f, q.bucket); }).sort(function (a, b) {
    var x = dpdOf(a), y = dpdOf(b);
    if (x === null && y !== null) return 1;
    if (y === null && x !== null) return -1;
    return (x === y ? 0 : (x < y ? -1 : 1) * dir) || cmp(a.id, b.id, 1);
  });
}
function sumDpd() {
  var q = state.sum.dpd, base = dpdBase(), rows = dpdRows(base);
  var pages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  if (q.page > pages) q.page = pages;
  var from = (q.page - 1) * PAGE_SIZE, slice = rows.slice(from, from + PAGE_SIZE);
  var chips = '<div class="dpd-chips" role="group" aria-label="Days past target range">' + DPD_BUCKETS.map(function (b) {
    var n = base.filter(function (f) { return dpdMatches(f, b[0]); }).length;
    return '<button type="button" class="btn btn-sm ' + (q.bucket === b[0] ? 'btn-primary' : 'btn-ghost') + '" data-dpd-bucket="' + b[0] + '" aria-pressed="' + (q.bucket === b[0]) + '">' + esc(b[1]) + '<strong>' + n + '</strong></button>';
  }).join('') + '</div>';
  var appItems = APPS.map(function (a) { return [a.id, a.name]; });
  function pair(a) { return a.map(function (x) { return [x, x]; }); }
  var filters = '<form class="det-filters" aria-label="Aging past target filters" onsubmit="return false">' +
    sel('dpApp', 'Application Name', 'All', appItems, q.application) +
    sel('dpSev', 'Severity', 'All', pair(SEVS), q.severity) +
    sel('dpOwner', 'Responsible owner', 'All', pair(ownerOptions()), q.owner) +
    '<div class="field"><label for="dpStatus">Status</label><select class="input" id="dpStatus">' + opt('Not closed', 'Not closed (all open)', q.status === 'Not closed') +
      STATUSES.filter(function (x) { return x !== 'Closed'; }).map(function (x) { return opt(x, x, q.status === x); }).join('') + '</select></div>' +
  '</form>';
  var th = function (h) { return '<th scope="col" style="padding:0"><span class="th-static" style="display:block">' + h + '</span></th>'; };
  var head = ['Finding ID', 'Application Name', 'Vulnerability Name', 'Severity', 'Responsible owner', 'Target date'].map(th).join('') +
    '<th scope="col" aria-sort="' + (q.order === 'asc' ? 'ascending' : 'descending') + '" style="padding:0"><button type="button" class="th-btn" data-dpd-order="1" style="padding:9px 14px">Days past target<span class="arr" aria-hidden="true">' + (q.order === 'asc' ? '▲' : '▼') + '</span></button></th>' + th('Status');
  var body = slice.length ? slice.map(function (f) {
    var n = dpdOf(f);
    return '<tr class="clickable" tabindex="0" data-open="' + esc(f.id) + '" aria-label="' + esc(f.id + ', ' + f.title + ', ' + (n === null ? 'no target date' : n + ' days past target')) + '">' +
      '<td class="nowrap">' + esc(f.id) + '</td><td>' + esc(appById(f.app).name) + '</td><td class="title-cell">' + esc(f.title) + '</td>' +
      '<td class="nowrap">' + sevDot(f.sev) + '</td><td>' + esc(ownerText(f)) + '</td><td class="nowrap">' + (f.target ? fmt(f.target) : DASH_EN) + '</td>' +
      '<td class="num">' + (n === null ? DASH_EN : n > 60 ? '<span class="overdue"><strong>' + n + '</strong></span>' : '<strong>' + n + '</strong>') + '</td>' +
      '<td class="nowrap">' + esc(f.status) + '</td></tr>';
  }).join('') : '<tr><td colspan="8" class="empty">No findings in this range. Choose another range, or press Clear filters.</td></tr>';
  var pager = '<div class="pager"><span class="grow">' + (rows.length ? 'Showing ' + (from + 1) + '–' + (from + slice.length) + ' of ' + rows.length : '') + '</span>' +
    '<button type="button" class="btn btn-ghost btn-sm" data-dpd-page="-1"' + (q.page <= 1 ? ' disabled' : '') + '>Previous</button>' +
    '<span>Page ' + q.page + ' of ' + pages + '</span>' +
    '<button type="button" class="btn btn-ghost btn-sm" data-dpd-page="1"' + (q.page >= pages ? ' disabled' : '') + '>Next</button></div>';
  return '<section class="tbl-card" id="dpdCard" aria-labelledby="hDpd"><div class="sum-head"><h2 id="hDpd" tabindex="-1">Findings by Aging Past Target</h2>' +
    '<p class="sum-sub" style="margin:0">Open findings whose target date has passed. Days past target is the as-of date minus the target date. Use Sort to put the longest or the shortest first.</p></div>' +
    chips + filters +
    '<div class="det-bar"><span class="det-count" id="dpdCount" aria-live="polite">' + plural(rows.length, 'finding') + '</span>' +
    '<label class="dpd-sortlab" for="dpOrder">Sort by days past target</label>' +
    '<select class="input dpd-sort" id="dpOrder">' + opt('desc', 'Highest first (descending)', q.order === 'desc') + opt('asc', 'Lowest first (ascending)', q.order === 'asc') + '</select>' +
    '<button type="button" class="btn btn-ghost btn-sm" id="dpdClear">Clear filters</button>' +
    '<button type="button" class="btn btn-ghost btn-sm" id="dpdExport"' + (rows.length ? '' : ' disabled') + '>Export CSV</button></div>' +
    '<div class="tbl-wrap" tabindex="0" role="region" aria-label="Findings by aging past target table"><table class="sum-table det-table"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>' + pager + '</section>';
}
function refreshDpd() {
  var old = ROOT.getElementById('dpdCard'); if (!old) return;
  var act = ROOT.activeElement && ROOT.activeElement.id;
  var key = ROOT.activeElement && ROOT.activeElement.getAttribute && (ROOT.activeElement.getAttribute('data-dpd-bucket') || (ROOT.activeElement.hasAttribute('data-dpd-order') ? '#order' : null));
  var tmp = document.createElement('div'); tmp.innerHTML = sumDpd();
  old.parentNode.replaceChild(tmp.firstChild, old);
  var el = act && ROOT.getElementById(act);
  if (!el && key) el = key === '#order' ? view.querySelector('[data-dpd-order]') : view.querySelector('[data-dpd-bucket="' + key + '"]');
  if (el && !el.disabled) el.focus();
}
function dpdCsv(rows) {
  function q(v) { v = String(v == null ? '' : v); return /[",\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
  var head = ['Finding ID', 'Application', 'Vulnerability', 'Severity', 'Responsible owner', 'Target date', 'Days past target', 'Status'];
  return [head.map(q).join(',')].concat(rows.map(function (f) {
    var n = dpdOf(f);
    return [f.id, appById(f.app).name, f.title, f.sev, ownerText(f), f.target || '', n === null ? '' : n, f.status].map(q).join(',');
  })).join('\r\n');
}

/* ---- Closed findings over time: closed findings by closure date, from every quarter.
   The page holds one quarter only, so the rows come from api closed_trend.
   Time range (Last week ... All time) picks the dates; Daily ... Quarterly picks one bar per period. ---- */
var TREND_RANGES = [
  { key:'week', label:'Last week', days:7, groups:['day'], group:'day' },
  { key:'month', label:'Last month', days:30, groups:['day', 'week'], group:'week' },
  { key:'quarter', label:'Last quarter', days:91, groups:['week', 'month'], group:'week' },
  { key:'year', label:'Last 12 months', days:365, groups:['week', 'month', 'quarter'], group:'month' },
  { key:'all', label:'All time', days:0, groups:['month', 'quarter'], group:'quarter' }
];
var TREND_GROUPS = [['day', 'Daily'], ['week', 'Weekly'], ['month', 'Monthly'], ['quarter', 'Quarterly']];
state.sum.trend = { range:'quarter', group:'week', rows:null, error:'', pick:null };

function trendRange(k) { for (var i = 0; i < TREND_RANGES.length; i++) if (TREND_RANGES[i].key === k) return TREND_RANGES[i]; return TREND_RANGES[2]; }
function monthStart(y, m) { y += Math.floor((m - 1) / 12); m = ((m - 1) % 12 + 12) % 12 + 1; return y + '-' + pad(m) + '-01'; }
function fyQuarter(s) {
  var y = +s.slice(0, 4), m = +s.slice(5, 7), fy = m >= 4 ? y : y - 1, q = m >= 4 ? Math.floor((m - 4) / 3) + 1 : 4;
  return 'Q' + q + ' FY' + String(fy).slice(2) + '-' + String(fy + 1).slice(2);
}
function dayMon(s) { return +s.slice(8) + ' ' + MON[+s.slice(5, 7) - 1]; }
// For each period: the date it starts, the next one, the axis label and the full name
var TREND_UNIT = {
  day: { name:'day', start:function (s) { return s; }, next:function (s) { return addDays(s, 1); }, axis:dayMon, full:fmt },
  week: { name:'week', start:function (s) { return addDays(s, -((new Date(toT(s)).getUTCDay() + 6) % 7)); },
    next:function (s) { return addDays(s, 7); }, axis:dayMon, full:function (s) { return 'Week of ' + fmt(s); } },
  month: { name:'month', start:function (s) { return s.slice(0, 8) + '01'; }, next:function (s) { return monthStart(+s.slice(0, 4), +s.slice(5, 7) + 1); },
    axis:function (s) { return MON[+s.slice(5, 7) - 1] + " '" + s.slice(2, 4); }, full:function (s) { return MON[+s.slice(5, 7) - 1] + ' ' + s.slice(0, 4); } },
  quarter: { name:'quarter', start:function (s) { var m = +s.slice(5, 7); return monthStart(+s.slice(0, 4), m >= 4 ? 4 + 3 * Math.floor((m - 4) / 3) : 1); },
    next:function (s) { return monthStart(+s.slice(0, 4), +s.slice(5, 7) + 3); }, axis:fyQuarter, full:fyQuarter }
};
function trendData() {
  var t = state.sum.trend, d = state.dash, R = trendRange(t.range), U = TREND_UNIT[t.group];
  var rows = (t.rows || []).filter(function (r) {
    return r.closed && r.closed <= AS_OF && (!d.app || r.app === d.app) && hasOwner(r, d.owner) && (!d.sev || r.sev === d.sev);
  });
  var first = rows.reduce(function (m, r) { return !m || r.closed < m ? r.closed : m; }, '');
  var from = R.days ? addDays(AS_OF, -(R.days - 1)) : (first || AS_OF);
  rows = rows.filter(function (r) { return r.closed >= from; });
  var buckets = [], idx = {}, s = U.start(from), end = U.start(AS_OF), guard = 0;
  while (s <= end && guard++ < 600) { idx[s] = buckets.length; buckets.push({ key:s, n:0, items:[] }); s = U.next(s); }
  rows.forEach(function (r) { var b = buckets[idx[U.start(r.closed)]]; if (b) { b.n++; b.items.push(r); } });
  return { from:from, rows:rows, buckets:buckets, unit:U, range:R };
}
function trendScale(top) {
  var steps = [2, 4, 5, 6, 8, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 150, 200, 250, 300, 400, 500];
  for (var i = 0; i < steps.length; i++) if (top <= steps[i]) return steps[i];
  return Math.ceil(top / 100) * 100;
}
function trendSvg(T) {
  var b = T.buckets, n = b.length, pick = state.sum.trend.pick, U = T.unit;
  var W = 1100, H = 230, L = 36, R = 8, TOP = 18, B = 26, pw = W - L - R, ph = H - TOP - B, base = TOP + ph;
  var max = trendScale(Math.max.apply(null, [1].concat(b.map(function (x) { return x.n; }))));
  var ticks = max <= 4 ? max : max % 4 === 0 ? 4 : max % 5 === 0 ? 5 : max % 3 === 0 ? 3 : 2;
  var step = pw / n, bw = Math.min(48, step * 0.7);
  if (step - bw < 2) bw = Math.max(1, step - 2);                 // keep a 2px gap between bars
  var every = n > 16 ? Math.ceil(n / 14) : 1, best = -1;
  b.forEach(function (x, i) { if (x.n && (best < 0 || x.n > b[best].n)) best = i; });
  var svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true" focusable="false">';
  for (var t = 0; t <= ticks; t++) {
    var y = base - ph * t / ticks;
    svg += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y + '" y2="' + y + '" stroke="var(--line)" stroke-width="1"' + (t ? ' stroke-dasharray="2 4"' : '') + '/>' +
      '<text x="' + (L - 8) + '" y="' + (y + 4) + '" text-anchor="end" font-size="11" fill="var(--muted)">' + (max * t / ticks) + '</text>';
  }
  b.forEach(function (x, i) {
    var cx = L + step * i + step / 2, h = ph * x.n / max, x0 = cx - bw / 2, y = base - h, r = Math.min(4, bw / 2, h);
    var on = pick === null || pick === x.key;
    if (x.n) svg += '<path data-trend-bar="' + i + '" d="M' + x0 + ',' + base + ' V' + (y + r) + ' Q' + x0 + ',' + y + ' ' + (x0 + r) + ',' + y + ' H' + (x0 + bw - r) +
      ' Q' + (x0 + bw) + ',' + y + ' ' + (x0 + bw) + ',' + (y + r) + ' V' + base + ' Z" fill="var(--blue)" opacity="' + (on ? 1 : 0.35) + '"/>';
    if (x.n && (i === best || i === n - 1)) svg += '<text x="' + cx + '" y="' + (y - 6) + '" text-anchor="middle" font-size="11.5" font-weight="600" fill="var(--text)">' + x.n + '</text>';
    if (i % every === 0 || i === n - 1) svg += '<text x="' + cx + '" y="' + (H - 8) + '" text-anchor="middle" font-size="11" fill="var(--muted)">' + esc(U.axis(x.key)) + '</text>';
    svg += '<rect class="trend-hit" data-trend-i="' + i + '" x="' + (L + step * i) + '" y="' + TOP + '" width="' + step + '" height="' + ph + '" fill="transparent"/>';
  });
  return svg + '</svg>';
}
function trendCard() {
  var t = state.sum.trend, R = trendRange(t.range);
  var ctrl = '<div class="trend-ctrl"><label class="trend-lab" for="trRange">Time range</label><select class="input trend-range" id="trRange">' +
    TREND_RANGES.map(function (r) { return opt(r.key, r.label, r.key === t.range); }).join('') + '</select>' +
    '<div class="trend-seg" role="group" aria-label="One bar per">' + TREND_GROUPS.map(function (g) {
      var ok = R.groups.indexOf(g[0]) !== -1;
      return '<button type="button" data-trend-group="' + g[0] + '" aria-pressed="' + (t.group === g[0]) + '"' +
        (ok ? '' : ' disabled title="' + esc(g[1] + ' is not offered for ' + R.label.toLowerCase()) + '"') + '>' + g[1] + '</button>';
    }).join('') + '</div></div>';
  var sub = 'Findings closed in every quarter, counted by their closure date. The Summary filters above apply.', body;
  if (t.error) {
    body = '<p class="empty">' + esc(t.error) + ' <button type="button" class="btn btn-ghost btn-sm" id="trendRetry">Try again</button></p>';
  } else if (!t.rows) {
    body = '<p class="empty">Loading closed findings…</p>';
  } else {
    var T = trendData(), U = T.unit, total = T.rows.length, n = T.buckets.length, best = null;
    T.buckets.forEach(function (x) { if (x.n && (!best || x.n > best.n)) best = x; });
    sub = 'Findings closed ' + (R.days ? 'from ' + fmt(T.from) + ' to ' + fmt(AS_OF) : 'since ' + fmt(T.from)) + ', one bar per ' + U.name +
      '. Counted by closure date, from every quarter. The Summary filters above apply.';
    if (!total) {
      body = '<p class="empty">No findings were closed in this period. Choose a longer time range.</p>';
    } else {
      var avg = total / n, picked = null;
      T.buckets.forEach(function (x) { if (x.key === t.pick) picked = x; });
      function stat(v, l) { return '<div class="trend-stat"><div class="v">' + v + '</div><div class="l">' + esc(l) + '</div></div>'; }
      body = '<div class="trend-stats">' + stat(total, 'Closed in this period') +
          stat(avg >= 10 ? Math.round(avg) : String(Math.round(avg * 10) / 10), 'Average per ' + U.name) +
          stat(best.n, 'Best ' + U.name + ': ' + U.full(best.key)) + '</div>' +
        '<div class="trend-chart" id="trendChart">' + trendSvg(T) + '<div class="trend-tip" id="trendTip" aria-hidden="true"></div></div>' +
        '<p class="hint" style="margin-top:6px">Hover a bar for its count. Click a bar to list the findings closed in it.</p>';
      if (picked) {
        body += '<div class="trend-pick"><div class="det-bar"><span class="det-count" aria-live="polite"><strong>' + esc(U.full(picked.key)) + '</strong>: ' + plural(picked.n, 'finding') + ' closed</span>' +
          '<button type="button" class="btn btn-ghost btn-sm" id="trendUnpick">Close list</button></div>' +
          '<div class="tbl-wrap" tabindex="0" role="region" aria-label="Findings closed in ' + esc(U.full(picked.key)) + '"><table class="sum-table det-table"><thead><tr>' +
          ['Finding ID', 'Application Name', 'Vulnerability Name', 'Severity', 'Closed on', 'Quarter'].map(function (h) { return '<th scope="col" style="padding:0"><span class="th-static" style="display:block">' + h + '</span></th>'; }).join('') +
          '</tr></thead><tbody>' + picked.items.map(function (r) {
            var here = byId(r.id);
            return '<tr' + (here ? ' class="clickable" tabindex="0" data-open="' + esc(r.id) + '"' : '') + '><td class="nowrap">' + esc(r.id) + '</td><td>' + esc(r.appName) + '</td><td class="title-cell">' + esc(r.title) + '</td>' +
              '<td class="nowrap">' + sevDot(r.sev) + '</td><td class="nowrap">' + fmt(r.closed) + '</td><td class="nowrap">' + esc(r.quarter || DASH_EN) + '</td></tr>';
          }).join('') + '</tbody></table></div></div>';
      }
      body += '<details class="trend-table"><summary>Show as a table</summary><table class="sum-table"><thead><tr><th scope="col">' + esc(U.name.charAt(0).toUpperCase() + U.name.slice(1)) + '</th><th scope="col" class="num">Closed</th></tr></thead><tbody>' +
        T.buckets.map(function (x) { return '<tr><td>' + esc(U.full(x.key)) + '</td><td class="num">' + x.n + '</td></tr>'; }).join('') + '</tbody></table></details>';
    }
  }
  return '<section class="sum-card trend-card" id="trendCard" aria-labelledby="hTrend"><div class="trend-head"><div><h2 id="hTrend">Closed findings over time</h2>' +
    '<p class="sum-sub" style="margin:2px 0 0">' + esc(sub) + '</p></div>' + ctrl + '</div>' + body + '</section>';
}
function refreshTrend() {
  var old = ROOT.getElementById('trendCard'); if (!old) return;
  var act = ROOT.activeElement && ROOT.activeElement.id;
  var grp = ROOT.activeElement && ROOT.activeElement.getAttribute && ROOT.activeElement.getAttribute('data-trend-group');
  var tmp = document.createElement('div'); tmp.innerHTML = trendCard();
  old.parentNode.replaceChild(tmp.firstChild, old);
  var el = (act && ROOT.getElementById(act)) || (grp && view.querySelector('[data-trend-group="' + grp + '"]'));
  if (el && !el.disabled) el.focus();
}
function loadTrend() {
  var t = state.sum.trend; t.error = '';
  return api('closed_trend').then(function (rows) { t.rows = rows || []; }, function (e) { t.error = (e && e.message) || 'Could not load closed findings.'; })
    .then(refreshTrend);
}
function trendTip(i) {
  var tip = ROOT.getElementById('trendTip'), box = ROOT.getElementById('trendChart');
  if (!tip || !box) return;
  if (i === null) { tip.style.opacity = 0; return; }
  var T = trendData(), x = T.buckets[i]; if (!x) return;
  var hit = box.querySelector('[data-trend-i="' + i + '"]'), bar = box.querySelector('[data-trend-bar="' + i + '"]');
  var cb = box.getBoundingClientRect(), hb = hit.getBoundingClientRect(), top = (bar || hit).getBoundingClientRect()[bar ? 'top' : 'bottom'];
  tip.innerHTML = esc(T.unit.full(x.key)) + ': <b>' + x.n + '</b> closed';
  tip.style.left = (hb.left - cb.left + hb.width / 2) + 'px'; tip.style.top = (top - cb.top) + 'px'; tip.style.opacity = 1;
}
view.addEventListener('mouseover', function (e) {
  var h = e.target.closest && e.target.closest('[data-trend-i]');
  trendTip(h ? +h.getAttribute('data-trend-i') : null);
});

function renderSumBody() {
  var host = ROOT.getElementById('sumBody'); if (!host) return;
  var D = sumBuild();
  if (!D) { host.innerHTML = '<p class="empty">The summary script (vaptData.js) did not load. Hard-refresh the page; if this stays, run bench build and restart.</p>'; return; }
  host.innerHTML = sumKpis(D) +
    '<div class="sum-grid3">' +
      sumSplitChart('cAll', 'Vulnerability Summary', D.bySeverity, D.openBySeverity) +
      sumAgedChart('cAged', 'Aged Vulnerabilities', D.agedBySeverity, D.openBySeverity) +
    '</div><p class="hint" style="margin:-8px 0 18px">Critical findings are counted with High. Click a severity name, or the open or closed part of a bar, to list those findings in the details table below.</p>' +
    trendCard() +
    '<div class="sum-tables">' + sumRevTable(D) + sumAgeTable(D) + '</div>' + sumDetails(D);
}
function refreshDetails() {
  var D = state.sum.data; if (!D) return;
  var old = ROOT.getElementById('detCard'); if (!old) return;
  var act = ROOT.activeElement && ROOT.activeElement.id;
  var tmp = document.createElement('div'); tmp.innerHTML = sumDetails(D);
  old.parentNode.replaceChild(tmp.firstChild, old);
  if (act) { var el = ROOT.getElementById(act); if (el && !el.disabled) el.focus(); }
}

var DPD_IDS = { dpApp:'application', dpSev:'severity', dpOwner:'owner', dpStatus:'status', dpOrder:'order' };
view.addEventListener('change', function (e) {
  var id = e.target.id;
  if (id === 'sfApp' || id === 'sfOwner' || id === 'sfSev') {
    var d = state.dash, v = e.target.value;
    if (id === 'sfApp') d.app = v; else if (id === 'sfOwner') d.owner = v; else d.sev = v;
    state.sum.page = 1; state.sum.dpd.page = 1; renderSumBody(); return;
  }
  var msKey = e.target.getAttribute && e.target.getAttribute('data-ms-key');
  if (msKey) {
    // the ticked boxes of this filter, in list order; the dropdown stays open
    state.sum.det[msKey] = Array.prototype.map.call(
      view.querySelectorAll('input[data-ms-key="' + msKey + '"]:checked'), function (c) { return c.value; });
    state.sum.openMs = msKey; state.sum.page = 1; refreshDetails(); return;
  }
  if (id === 'trRange') {
    var tr = state.sum.trend, R = trendRange(e.target.value);
    tr.range = R.key; tr.pick = null;
    if (R.groups.indexOf(tr.group) === -1) tr.group = R.group;
    refreshTrend(); return;
  }
  if (DPD_IDS[id]) { state.sum.dpd[DPD_IDS[id]] = e.target.value; state.sum.dpd.page = 1; refreshDpd(); }
});
view.addEventListener('click', function (e) {
  // checkbox filters: one dropdown open at a time; a click elsewhere closes it
  var msSum = e.target.closest('details.ms > summary');
  var msBox = e.target.closest('details.ms');
  view.querySelectorAll('details.ms[open]').forEach(function (d) { if (d !== msBox) d.open = false; });
  if (msSum) { state.sum.openMs = msBox.open ? null : msBox.getAttribute('data-ms'); return; }
  if (!msBox) state.sum.openMs = null;
  var msAll = e.target.closest('[data-ms-all]');
  if (msAll) {
    var k = msAll.getAttribute('data-ms-all');
    state.sum.det[k] = []; state.sum.openMs = k; state.sum.page = 1; refreshDetails();
    var s0 = ROOT.getElementById('mss-' + k); if (s0) s0.focus();
    return;
  }
  // Closed findings over time: one bar per day/week/month/quarter, click a bar to list it
  var tg0 = e.target.closest('[data-trend-group]');
  if (tg0) { if (!tg0.disabled) { state.sum.trend.group = tg0.getAttribute('data-trend-group'); state.sum.trend.pick = null; refreshTrend(); } return; }
  var tb = e.target.closest('[data-trend-i]');
  if (tb) {
    var tx = trendData().buckets[+tb.getAttribute('data-trend-i')];
    if (tx) { state.sum.trend.pick = state.sum.trend.pick === tx.key || !tx.n ? null : tx.key; refreshTrend(); }
    return;
  }
  if (e.target.closest('#trendUnpick')) { state.sum.trend.pick = null; refreshTrend(); var tr0 = ROOT.getElementById('trRange'); if (tr0) tr0.focus(); return; }
  if (e.target.closest('#trendRetry')) { state.sum.trend.error = ''; refreshTrend(); loadTrend(); return; }
  var db = e.target.closest('[data-dpd-bucket]');
  if (db) { state.sum.dpd.bucket = db.getAttribute('data-dpd-bucket'); state.sum.dpd.page = 1; refreshDpd(); return; }
  if (e.target.closest('[data-dpd-order]')) { state.sum.dpd.order = state.sum.dpd.order === 'asc' ? 'desc' : 'asc'; refreshDpd(); return; }
  var dpg = e.target.closest('[data-dpd-page]');
  if (dpg) { state.sum.dpd.page += +dpg.getAttribute('data-dpd-page'); refreshDpd(); return; }
  if (e.target.closest('#dpdClear')) { state.sum.dpd = dpdDefaults(); refreshDpd(); var c0 = ROOT.getElementById('dpApp'); if (c0) c0.focus(); return; }
  if (e.target.closest('#dpdExport')) {
    var drows = dpdRows(dpdBase());
    var dblob = new Blob(['\ufeff' + dpdCsv(drows)], { type:'text/csv;charset=utf-8' });
    var da = document.createElement('a'); da.href = URL.createObjectURL(dblob);
    da.download = 'vapt-aging-past-target-' + AS_OF + '.csv'; document.body.appendChild(da); da.click();
    setTimeout(function () { URL.revokeObjectURL(da.href); da.remove(); }, 500);
    toast('Exported ' + plural(drows.length, 'finding') + '.');
    return;
  }
  var bar = e.target.closest('[data-chart][data-sev]');
  if (bar) {
    var det = state.sum.det, chart = bar.getAttribute('data-chart');
    det.severity = [bar.getAttribute('data-sev')];
    det.status = chart === 'cOpen' ? ['Not closed'] : chart === 'cClosed' ? ['Closed'] : [];
    det.aging = chart === 'cAged' ? ['91-180D', '>180D'] : [];
    state.sum.page = 1; refreshDetails();
    var h = ROOT.getElementById('hDet'); if (h) { h.scrollIntoView({ block:'start' }); h.focus({ preventScroll:true }); }
    return;
  }
  var sb = e.target.closest('[data-sort]');
  if (sb) {
    var t = state.sum[sb.getAttribute('data-sort')], k = sb.getAttribute('data-key');
    if (t.key === k) t.dir = -t.dir; else { t.key = k; t.dir = k === 'application' ? 1 : -1; }
    var keep = sb.getAttribute('data-sort') + '|' + k;
    renderSumBody();
    var again = view.querySelector('[data-sort="' + keep.split('|')[0] + '"][data-key="' + keep.split('|')[1] + '"]'); if (again) again.focus();
    return;
  }
  var tg = e.target.closest('[data-toggle]');
  if (tg) {
    var g = tg.getAttribute('data-toggle'); state.sum.closed[g] = !state.sum.closed[g];
    var open = !state.sum.closed[g];
    tg.setAttribute('aria-expanded', open ? 'true' : 'false');
    view.querySelectorAll('tr[data-grp="' + g + '"]').forEach(function (r) { r.hidden = !open; });
    return;
  }
  var pg = e.target.closest('[data-page]');
  if (pg) { state.sum.page += +pg.getAttribute('data-page'); refreshDetails(); return; }
  if (e.target.closest('#detClear')) {
    state.sum.det = sumCleared(); state.sum.openMs = null;
    state.sum.page = 1; refreshDetails(); var c = ROOT.getElementById('mss-application'); if (c) c.focus(); return;
  }
  if (e.target.closest('#detExport')) {
    var rows = VaptData.filterDetails(state.sum.data.details, state.sum.det);
    var blob = new Blob(['﻿' + VaptData.toCsv(rows)], { type:'text/csv;charset=utf-8' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob);
    a.download = 'vapt-findings-' + AS_OF + '.csv'; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
    toast('Exported ' + plural(rows.length, 'finding') + '.');
  }
});

/* ======================= Reports and report import ======================= */
state.rep = { list: null, open: null, detail: null, err: '' };
state.imp = { step: 'pick', fileUrl: '', preview: null, err: '', busy: false };
function sevGroupOf(s) { return s === 'Critical' ? 'High' : s === 'Informational' ? 'Info' : s; }
function sevDot(s) { return '<span class="hbar-name ' + (SEV_CLASS[sevGroupOf(s)] || '') + '"><i class="sev-dot" aria-hidden="true"></i>' + esc(s) + '</span>'; }

function renderReports() {
  if (state.rep.open) { renderReportDetail(); return; }
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">Reports</h1><p class="sub">Every vendor report that has been imported, with its findings.</p></div>' +
    (ME.can_write ? '<div class="rep-actions"><button type="button" class="btn btn-primary" id="importBtn">Import report</button></div>' : '') + '</div>' +
    '<div id="repBody"><p class="empty">Loading reports…</p></div>';
  if (state.rep.list) { renderReportList(); return; }
  api('get_reports').then(function (rows) { state.rep.list = rows || []; if (state.route === 'reports' && !state.rep.open) renderReportList(); },
    function (e) { var h = ROOT.getElementById('repBody'); if (h) h.innerHTML = '<p class="empty" role="alert">' + esc(e.message) + '</p>'; });
}
function renderReportList() {
  var host = ROOT.getElementById('repBody'); if (!host) return;
  var rows = state.rep.list;
  if (!rows.length) { host.innerHTML = '<p class="empty">No reports yet.' + (ME.can_write ? ' Use Import report to add one.' : '') + '</p>'; return; }
  host.innerHTML = '<section class="tbl-card" aria-label="Reports"><div class="tbl-wrap" tabindex="0" role="region" aria-label="Reports table"><table class="sum-table"><thead><tr>' +
    ['Application', 'Vendor', 'Type', 'Quarter', 'Report date', 'Findings', 'Open', 'Critical and high open', 'Closed', ''].map(function (h, i) {
      return '<th scope="col" style="padding:9px 14px;' + (i > 4 && i < 9 ? 'text-align:right' : 'text-align:left') + '">' + h + '</th>'; }).join('') + '</tr></thead><tbody>' +
    rows.map(function (r) {
      return '<tr class="clickable" tabindex="0" data-report="' + esc(r.id) + '" aria-label="' + esc(r.application + ', report of ' + r.reportDate) + '">' +
        '<td style="text-align:left"><strong>' + esc(r.application) + '</strong></td><td style="text-align:left">' + esc(r.vendor || '–') + '</td><td style="text-align:left">' + esc(r.type || '–') + '</td>' +
        '<td style="text-align:left" class="nowrap">' + esc(r.quarter || '–') + '</td><td style="text-align:left" class="nowrap">' + fmt(r.reportDate) + '</td>' +
        '<td>' + r.total + '</td><td>' + sumNum(r.open) + '</td><td>' + sumNum(r.critHigh) + '</td><td>' + sumNum(r.closed) + '</td>' +
        '<td style="text-align:right"><button type="button" class="btn btn-ghost btn-sm" data-report="' + esc(r.id) + '">View</button></td></tr>';
    }).join('') + '</tbody></table></div></section>';
}
function openReport(id) {
  state.rep.open = id; state.rep.detail = null;
  renderReportDetail();
  api('get_report', { name: id }).then(function (d) { state.rep.detail = d; if (state.rep.open === id && state.route === 'reports') renderReportDetail(); },
    function (e) { state.rep.err = e.message; var h = ROOT.getElementById('repDetail'); if (h) h.innerHTML = '<p class="empty" role="alert">' + esc(e.message) + '</p>'; });
}
function renderReportDetail() {
  var d = state.rep.detail;
  view.innerHTML =
    '<div class="view-head"><div><h1 id="viewTitle" tabindex="-1">' + (d ? esc(d.application) + ' · report of ' + fmt(d.reportDate) : 'Report') + '</h1>' +
    '<p class="sub">' + (d ? esc(d.id) + (d.vendor ? ' · ' + esc(d.vendor) : '') : 'Loading…') + '</p></div>' +
    '<div class="rep-actions no-print"><button type="button" class="btn btn-ghost" id="repBack">All reports</button>' +
    (d && d.reportFile ? '<a class="btn btn-ghost" href="' + esc(d.reportFile) + '" target="_blank" rel="noopener">Open PDF</a>' : '') +
    (d ? '<button type="button" class="btn btn-primary" id="repPrint">Print report</button>' : '') + '</div></div><div id="repDetail">' + (d ? reportDetailHtml(d) : '<p class="empty">Loading report…</p>') + '</div>';
}
function reportDetailHtml(d) {
  var open = d.findings.filter(function (f) { return f.status !== 'Closed'; }).length;
  var ch = d.findings.filter(function (f) { return f.status !== 'Closed' && (f.severity === 'Critical' || f.severity === 'High'); }).length;
  function cell(tone, label, val, note) { return '<li class="kl-cell ' + tone + '"><div class="kl-label">' + esc(label) + '</div><div class="kl-val">' + val + '</div><div class="kl-note">' + esc(note) + '</div></li>'; }
  var meta = [['Application', d.application], ['Vendor', d.vendor], ['Assessment type', d.type], ['Quarter', d.quarter],
    ['Test period', d.start ? fmt(d.start) + ' to ' + fmt(d.end) : ''], ['Report date', fmt(d.reportDate)], ['Created by', d.createdBy], ['Approved by', d.approvedBy]];
  return '<dl class="card rep-meta">' + meta.map(function (m) { return '<div><dt>' + m[0] + '</dt><dd>' + (m[1] ? esc(m[1]) : '–') + '</dd></div>'; }).join('') + '</dl>' +
    '<section class="kl" aria-label="Report figures"><ul class="kl-row four">' +
      cell('', 'Findings in report', d.findings.length, d.findings.length ? 'Listed below' : 'None recorded') +
      cell(open ? 'amber' : '', 'Open', open, !d.findings.length ? 'Nothing to show' : !open ? 'Everything is closed' : open + ' of ' + d.findings.length + ' still open') +
      cell(ch ? 'red' : '', 'Critical and high open', ch, ch ? plural(ch, 'finding') + ' to fix first' : 'None open') +
      cell('', 'Closed', d.findings.length - open, d.findings.length - open ? 'Verified and finished' : 'Nothing verified yet') + '</ul></section>' +
    '<section class="tbl-card" aria-label="Findings in this report" style="margin-bottom:18px"><div class="tbl-wrap" tabindex="0" role="region" aria-label="Findings table"><table class="sum-table"><thead><tr>' +
    ['ID', 'Finding', 'Severity', 'CVSS', 'Status', 'Responsible owner', 'Target date'].map(function (h) { return '<th scope="col" style="padding:9px 14px;text-align:left">' + h + '</th>'; }).join('') + '</tr></thead><tbody>' +
    (d.findings.length ? d.findings.map(function (f) {
      var can = !!byId(f.id);
      return '<tr' + (can ? ' class="clickable" tabindex="0" data-open="' + esc(f.id) + '"' : '') + '><td style="text-align:left" class="nowrap">' + esc(f.vendorId || f.id) + '</td><td style="text-align:left;white-space:normal;min-width:220px">' + esc(f.title) + '</td>' +
        '<td style="text-align:left" class="nowrap">' + sevDot(f.severity) + '</td><td style="text-align:left">' + (f.cvss === null || f.cvss === undefined ? '–' : esc(f.cvss)) + '</td>' +
        '<td style="text-align:left" class="nowrap">' + esc(f.status) + '</td><td style="text-align:left">' + esc((f.owners && f.owners.length ? f.owners.join(', ') : f.team) || '–') + '</td><td style="text-align:left" class="nowrap">' + fmt(f.target) + '</td></tr>';
    }).join('') : '<tr><td colspan="7" class="empty">No findings are recorded for this report, or none are visible to you.</td></tr>') + '</tbody></table></div></section>' +
    d.findings.map(function (f) {
      return '<article class="rep-finding" aria-label="' + esc(f.title) + '"><h3>' + esc((f.vendorId ? f.vendorId + '. ' : '') + f.title) + '</h3>' +
        '<div class="rep-line"><span>' + sevDot(f.severity) + '</span>' + (f.cvss !== null && f.cvss !== undefined ? '<span>CVSS ' + esc(f.cvss) + (f.vector ? ' (' + esc(f.vector) + ')' : '') + '</span>' : '') +
        '<span>' + esc(f.type) + ' finding</span><span>Status: ' + esc(f.status) + '</span>' + (f.team ? '<span>Responsible owner: ' + esc(f.owners && f.owners.length ? f.owners.join(', ') : f.team) + '</span>' : '') + '</div>' +
        (f.cause || f.impact || f.responsibility || f.difficulty ? '<div class="rep-line">' + [['Cause', f.cause], ['Impact', f.impact], ['Responsibility', f.responsibility], ['Difficulty', f.difficulty]].filter(function (x) { return x[1]; }).map(function (x) { return '<span>' + x[0] + ': ' + esc(x[1]) + '</span>'; }).join('') + '</div>' : '') +
        (f.description ? '<h4>Description</h4><p>' + esc(f.description) + '</p>' : '') +
        (f.recommendation ? '<h4>Recommendation</h4><p>' + esc(f.recommendation) + '</p>' : '') +
        (f.instances.length ? '<h4>Instances</h4><ul>' + f.instances.map(function (i) { return '<li>' + esc(i.url) + (i.parameter ? ' – ' + esc(i.parameter) : '') + '</li>'; }).join('') + '</ul>' : '') +
        (f.references.length ? '<h4>References</h4><ul>' + f.references.map(function (r) { return '<li>' + esc(r.id) + (r.description ? ': ' + esc(r.description) : '') + '</li>'; }).join('') + '</ul>' : '') + '</article>';
    }).join('');
}

/* ---- import dialog ---- */
var importDlg = ROOT.getElementById('importDlg');
function openImport() {
  state.imp = { step: 'pick', fileUrl: '', preview: null, err: '', busy: false };
  renderImport(); importDlg.showModal();
  var t = ROOT.getElementById('impTitle'); if (t) t.focus();
}
function impShell(body) {
  return '<div class="dlg-head"><div><div class="dlg-ids">Security Brigade report</div><h2 id="impTitle" tabindex="-1">Import report</h2></div>' +
    '<button type="button" class="icon-btn" data-close aria-label="Close">' + CLOSE_ICON + '</button></div><div class="dlg-body">' + body + '</div>';
}
function renderImport() {
  var s = state.imp, err = '<p class="field-err" id="impErr" role="alert">' + esc(s.err) + '</p>';
  if (s.step === 'pick') {
    importDlg.innerHTML = impShell('<form id="impPick" novalidate><p class="hint" style="margin:0 0 12px">Choose the report as a PDF. You will see what was found and can check it before anything is saved. Importing the same report twice does not create duplicates.</p>' +
      '<div class="imp-drop"><div class="field" style="margin:0"><label for="impFile">Report file (PDF, up to 25 MB)</label><input class="input" type="file" id="impFile" accept="application/pdf,.pdf" aria-describedby="impErr"></div></div>' + err +
      '<div class="dlg-actions"><button type="button" class="btn btn-ghost" data-close>Cancel</button><button type="submit" class="btn btn-primary"' + (s.busy ? ' disabled' : '') + '>' + (s.busy ? 'Reading…' : 'Read report') + '</button></div></form>');
    return;
  }
  var p = s.preview, h = p.header, a = p.assessment, dup = p.duplicates;
  var warn = p.warnings.length ? '<div class="imp-notice" role="alert"><strong>Check these before importing</strong><ul>' + p.warnings.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') + '</ul></div>' : '';
  var fixedN = p.findings.filter(function (f) { return f.vendor_status && f.vendor_status !== 'Vulnerable'; }).length;
  var retestMsg = fixedN ? '<div class="imp-notice">The vendor lists ' + plural(fixedN, 'finding') + ' as fixed or accepted in this report. They are imported with that status. ' +
    (ME.can_close ? 'Confirmed fixes start as Closed.' : 'Confirmed fixes start as Moved to revalidation, and the application\'s SDL (VAPT Manager) closes them.') + '</div>' : '';
  var dupMsg = dup.assessment ? '<div class="imp-notice">A report for this application dated ' + fmt(h.report_date) + ' is already imported (' + esc(dup.assessment) + '). ' +
    (dup.findings ? plural(dup.findings, 'finding') + ' from it already exist and will be skipped.' : 'Any findings not yet saved will be added to it.') + '</div>' : '';
  var appSel = '<div class="field"><label for="impApp">Import into application</label><select class="input" id="impApp" aria-describedby="impErr">' + opt('', p.matchedApplication ? 'Choose application' : 'Choose application (no match for “' + (h.application || '') + '”)', !p.matchedApplication) +
    p.applications.map(function (x) { return opt(x.id, x.name, x.id === p.matchedApplication); }).join('') + '</select>' +
    (p.applications.length ? '' : '<p class="hint">You do not have an application to import into. Ask a coordinator.</p>') + '</div>';
  importDlg.innerHTML = impShell('<form id="impConfirm" novalidate>' + warn + retestMsg + dupMsg +
    '<dl class="imp-grid"><div><dt>Application</dt><dd>' + esc(h.application || '–') + '</dd></div><div><dt>Vendor</dt><dd>' + esc(h.vendor || '–') + (h.vendor && !p.vendorExists ? ' (will be added)' : '') + '</dd></div>' +
    '<div><dt>Report date</dt><dd>' + fmt(h.report_date) + '</dd></div><div><dt>Test period</dt><dd>' + (a.start_date ? fmt(a.start_date) + ' to ' + fmt(a.completion_date) : '–') + '</dd></div>' +
    '<div><dt>Type</dt><dd>' + esc(a.assessment_type || '–') + '</dd></div><div><dt>Findings</dt><dd>' + p.findings.length + '</dd></div></dl>' + appSel +
    '<p class="hint" style="margin:0 0 6px">Check each finding. Set the type to Server for server-level findings (the team that owns it depends on this).</p>' +
    '<div class="imp-list" tabindex="0" role="region" aria-label="Findings found in the report"><table><thead><tr><th scope="col">ID</th><th scope="col">Finding</th><th scope="col">Severity</th><th scope="col">In report</th><th scope="col">Starts as</th><th scope="col">Type</th></tr></thead><tbody>' +
    p.findings.map(function (f) {
      return '<tr><td class="nowrap">' + esc(f.vendor_id) + '</td><td style="white-space:normal">' + esc(f.title) + '</td><td class="nowrap">' + sevDot(f.severity) + '</td>' +
        '<td class="nowrap">' + esc(f.vendor_status || 'Vulnerable') + '</td><td class="nowrap">' + esc(f.tracker_status || 'Open') + '</td>' +
        '<td><label class="sr-only" for="impT-' + esc(f.vendor_id) + '">Type of ' + esc(f.title) + '</label><select class="input imp-type" id="impT-' + esc(f.vendor_id) + '" data-id="' + esc(f.vendor_id) + '"><option' + (f.finding_type === 'Application' ? ' selected' : '') + '>Application</option><option' + (f.finding_type === 'Server' ? ' selected' : '') + '>Server</option></select></td></tr>';
    }).join('') + '</tbody></table></div>' + err +
    '<div class="dlg-actions"><button type="button" class="btn btn-ghost" id="impBack">Choose another file</button><button type="submit" class="btn btn-primary"' + (s.busy || !p.ok ? ' disabled' : '') + '>' + (s.busy ? 'Importing…' : 'Import ' + plural(p.findings.length, 'finding')) + '</button></div></form>');
}
function uploadReportFile(file) {
  var fd = new FormData(); fd.append('file', file, file.name); fd.append('is_private', '1'); fd.append('folder', 'Home/Attachments');
  return fetch('/api/method/upload_file', { method: 'POST', credentials: 'same-origin', headers: { 'X-Frappe-CSRF-Token': CSRF, 'Accept': 'application/json' }, body: fd })
    .then(function (res) { return res.json().then(function (j) { if (!res.ok || !j.message) throw new Error('The file could not be uploaded.'); return j.message.file_url; }, function () { throw new Error('The file could not be uploaded.'); }); });
}
importDlg.addEventListener('click', function (e) {
  if (e.target === importDlg || e.target.closest('[data-close]')) { importDlg.close(); return; }
  if (e.target.closest('#impBack')) { state.imp = { step: 'pick', fileUrl: '', preview: null, err: '', busy: false }; renderImport(); ROOT.getElementById('impTitle').focus(); }
});
importDlg.addEventListener('submit', function (e) {
  e.preventDefault(); var s = state.imp;
  if (e.target.id === 'impPick') {
    var f = ROOT.getElementById('impFile').files[0];
    if (!f) { s.err = 'Choose a PDF file first.'; renderImport(); ROOT.getElementById('impFile').focus(); return; }
    if (!/\.pdf$/i.test(f.name)) { s.err = 'The report must be a PDF file.'; renderImport(); return; }
    if (f.size > 25 * 1024 * 1024) { s.err = 'The file is larger than 25 MB.'; renderImport(); return; }
    s.busy = true; s.err = ''; renderImport();
    uploadReportFile(f).then(function (url) { s.fileUrl = url; return api('preview_report', { file_url: url }); })
      .then(function (p) { s.preview = p; s.step = 'review'; s.busy = false; s.err = p.ok ? '' : 'No findings were found in this file.'; renderImport(); ROOT.getElementById('impTitle').focus(); },
        function (er) { s.busy = false; s.err = er.message; renderImport(); });
    return;
  }
  if (e.target.id === 'impConfirm') {
    var appId = ROOT.getElementById('impApp').value;
    importDlg.querySelectorAll('.imp-type').forEach(function (x) { s.preview.findings.forEach(function (f) { if (f.vendor_id === x.getAttribute('data-id')) f.finding_type = x.value; }); });
    if (!appId) { s.err = 'Choose the application these findings belong to.'; renderImport(); ROOT.getElementById('impApp').focus(); return; }
    var types = {}; importDlg.querySelectorAll('.imp-type').forEach(function (x) { types[x.getAttribute('data-id')] = x.value; });
    s.preview.matchedApplication = appId; s.busy = true; s.err = ''; renderImport();
    api('import_report', { file_url: s.fileUrl, application: appId, finding_types: JSON.stringify(types) }).then(function (r) {
      importDlg.close(); state.rep.list = null; state.rep.open = null;
      return load(QUARTER).then(function () { toast('Imported ' + plural(r.created, 'finding') + (r.skipped ? ', skipped ' + r.skipped + ' already imported' : '') + '.'); if (state.route === 'reports') renderReports(); else go('reports'); });
    }, function (er) { s.busy = false; s.err = er.message; renderImport(); });
  }
});
view.addEventListener('click', function (e) {
  if (e.target.closest('#importBtn')) { openImport(); return; }
  if (e.target.closest('#repBack')) { state.rep.open = null; state.rep.detail = null; renderReports(); var t = ROOT.getElementById('viewTitle'); if (t) t.focus(); return; }
  if (e.target.closest('#repPrint')) { window.print(); return; }
  var r = e.target.closest('[data-report]');
  if (r) { openReport(r.getAttribute('data-report')); }
});
view.addEventListener('keydown', function (e) {
  if (e.key !== 'Enter') return;
  var r = e.target.closest('tr[data-report]'); if (r && e.target === r) openReport(r.getAttribute('data-report'));
});
// Escape closes an open checkbox filter and puts focus back on it
view.addEventListener('keydown', function (e) {
  if (e.key !== 'Escape') return;
  var d = e.target.closest && e.target.closest('details.ms[open]'); if (!d) return;
  d.open = false; state.sum.openMs = null; e.stopPropagation();
  var s = d.querySelector('summary'); if (s) s.focus();
});

var ROUTES = { dashboard: renderDashboard, summary: renderSummary, reports: renderReports, applications: renderApplications, findings: renderFindings, teams: renderTeams };
var TITLES = { dashboard:'Dashboard', summary:'Summary', reports:'Reports', applications:'Applications', findings:'Findings', teams:'Team workload' };
function renderRoute() {
  ROUTES[state.route]();
  ROOT.querySelectorAll('.nav a').forEach(function (a) {
    if (a.getAttribute('data-route') === state.route) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  document.title = TITLES[state.route] + ' · VAPT Tracker';
}
var firstLoad = true;
function onHash() {
  var name = (frappe.get_route() || [])[1] || '';
  state.route = ROUTES[name] ? name : 'dashboard';
  renderRoute();
  if (!firstLoad) { var h = ROOT.getElementById('viewTitle'); if (h) h.focus(); }
  firstLoad = false;
}

function refresh() {
  var act = ROOT.activeElement, actId = act && act.id;
  if (state.route === 'findings' && ROOT.getElementById('ffBody')) renderFindingsBody();
  else if (state.route === 'dashboard' && ROOT.getElementById('dashBody')) renderDashBody();
  else if (state.route === 'summary' && ROOT.getElementById('sumBody')) renderSumBody();
  else renderRoute();
  if (detailDlg.open) renderDetail();
  if (actId) { var el = ROOT.getElementById(actId); if (el && !el.disabled) el.focus(); else if (detailDlg.open) ROOT.getElementById('dlgTitle').focus(); }
}

/* ======================= Events ======================= */
view.addEventListener('change', function (e) {
  var id = e.target.id, v = e.target.value;
  if (id === 'dfApp') state.dash.app = v; else if (id === 'dfOwner') state.dash.owner = v; else if (id === 'dfSev') state.dash.sev = v;
  else if (id === 'ffApp') state.list.app = v; else if (id === 'ffSev') state.list.sev = v;
  else return;
  if (id.indexOf('df') === 0) { state.sum.dpd.page = 1; renderDashBody(); } else renderFindingsBody();
});
view.addEventListener('input', function (e) {
  if (e.target.id === 'ffQ') { state.list.q = e.target.value; renderFindingsBody(); }
});
view.addEventListener('click', function (e) {
  if (e.target.closest('#addBtn')) { openAdd(); return; }
  var sb = e.target.closest('.sb-btn');
  if (sb) { var s = sb.getAttribute('data-status'); state.list.status = s === 'all' ? '' : s; renderFindingsBody(); return; }
  var o = e.target.closest('[data-open]');
  if (o) { openDetail(o.getAttribute('data-open')); return; }
  var a = e.target.closest('tr[data-app]');
  if (a) { state.list = { app: a.getAttribute('data-app'), sev:'', q:'', status:'' }; go('findings'); }
});
view.addEventListener('keydown', function (e) {
  var tr = e.target.closest && e.target.closest('tr.clickable');
  if (!tr || e.target !== tr || (e.key !== 'Enter' && e.key !== ' ')) return;
  e.preventDefault(); tr.click();
});

detailDlg.addEventListener('click', function (e) {
  if (e.target === detailDlg || e.target.closest('[data-close]')) detailDlg.close();
});
detailDlg.addEventListener('change', function (e) {
  var id = e.target.id, f = byId(state.openId); if (!f) return;
  if (id === 'statusSel') setStatus(f.id, e.target.value);
  else if (id === 'uatState') setEnv(f.id, 'UAT', e.target.value);
  else if (id === 'prodState') setEnv(f.id, 'Prod', e.target.value);
  else if (id === 'uatDate' && e.target.value) setEnv(f.id, 'UAT', 'Fixed', e.target.value);
  else if (id === 'prodDate' && e.target.value) setEnv(f.id, 'Prod', 'Fixed', e.target.value);
});
detailDlg.addEventListener('click', function (e) {
  var f = byId(state.openId); if (!f) return;
  if (e.target.closest('#justEdit')) { state.editJust = true; renderDetail(); var t = ROOT.getElementById('justText'); if (t) t.focus(); }
  else if (e.target.closest('#justCancel')) { state.editJust = false; renderDetail(); }
  else if (e.target.closest('#justClear')) { if (window.confirm('Remove this justification? The removal is recorded in the history.')) clearJustification(f.id); }
});
detailDlg.addEventListener('submit', function (e) {
  e.preventDefault();
  if (e.target.id === 'justForm') {
    var jf = byId(state.openId), cat = ROOT.getElementById('justCat').value, txt = ROOT.getElementById('justText').value.trim(), jerr = ROOT.getElementById('justErr');
    if (!cat) { jerr.textContent = 'Choose a reason category.'; ROOT.getElementById('justCat').focus(); return; }
    if (txt.length < JUST_MIN) { jerr.textContent = 'Explain the reason in at least ' + JUST_MIN + ' characters.'; ROOT.getElementById('justText').focus(); return; }
    saveJustification(jf.id, cat, txt); return;
  }
  if (e.target.id !== 'ownerForm') return;
  var f = byId(state.openId), team = ROOT.getElementById('ownerTeam').value, reason = ROOT.getElementById('ownerReason').value.trim(), err = ROOT.getElementById('ownerErr');
  if (team === f.team) { err.textContent = 'Choose a different team from the current owner.'; ROOT.getElementById('ownerTeam').focus(); return; }
  if (!reason) { err.textContent = 'Enter a reason. Owner changes are recorded in the history.'; ROOT.getElementById('ownerReason').focus(); return; }
  changeOwner(f.id, team, reason);
});
detailDlg.addEventListener('close', function () {
  var id = state.openId; state.openId = null; state.editJust = false;
  var back = id && view.querySelector('[data-open="' + id + '"]');
  if (back) back.focus();
});

addDlg.addEventListener('click', function (e) { if (e.target === addDlg || e.target.closest('[data-close]')) addDlg.close(); });
addDlg.addEventListener('change', function () { if (addDlg.open) updatePreview(); });
addDlg.addEventListener('submit', function (e) {
  e.preventDefault();
  var v = addValues();
  if (!v.title.trim()) { ROOT.getElementById('afErr').textContent = 'Enter a title for the finding.'; ROOT.getElementById('afTitle').focus(); return; }
  if (addFinding(v)) addDlg.close();
});
addDlg.addEventListener('close', function () { var b = ROOT.getElementById('addBtn'); if (b) b.focus(); });

/* ======================= Theme: navy, with a dark-mode switch ======================= */
var MOON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>';
var SUN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
var themeBtn = ROOT.getElementById('themeBtn');
function applyTheme(mode, save) {
  var dark = mode === 'dark';
  HOST.setAttribute('data-palette', dark ? 'dark' : 'navy');
  themeBtn.innerHTML = (dark ? SUN : MOON) + '<span>' + (dark ? 'Light mode' : 'Dark mode') + '</span>';
  themeBtn.setAttribute('aria-pressed', dark ? 'true' : 'false');
  if (save) { try { localStorage.setItem('vapt.palette', dark ? 'dark' : 'navy'); } catch (e) { /* storage unavailable */ } }
}
themeBtn.addEventListener('click', function () {
  applyTheme(HOST.getAttribute('data-palette') === 'dark' ? 'navy' : 'dark', true);
});
applyTheme(HOST.getAttribute('data-palette'), false);
// Follow the device setting until the person presses the switch.
if (window.matchMedia) {
  var mq = matchMedia('(prefers-color-scheme: dark)');
  var follow = function () {
    var saved = null; try { saved = localStorage.getItem('vapt.palette'); } catch (e) { saved = null; }
    if (!saved) applyTheme(mq.matches ? 'dark' : 'navy', false);
  };
  if (mq.addEventListener) mq.addEventListener('change', follow); else if (mq.addListener) mq.addListener(follow);
}

/* For console testing; every call still goes through the same rules. */
window.VAPT = { ownerFor: ownerFor, setStatus: setStatus, setEnv: setEnv, changeOwner: changeOwner, addFinding: addFinding, openDetail: openDetail, _state: state, _tally: tally };


/* ======================= Signed-in person, quarter and sign out ======================= */
function paintUser() {
  var n = ME.full_name || ME.user || '';
  ROOT.getElementById('userName').textContent = n;
  ROOT.getElementById('userRole').textContent = ME.role + (ME.restricted && ME.team ? ' · ' + ME.team : '');
  ROOT.getElementById('userInitials').textContent = n.split(/\s+/).map(function (p) { return p.charAt(0); }).join('').slice(0, 2).toUpperCase();
}
function paintQuarters() {
  var sel = ROOT.getElementById('quarterSel');
  sel.innerHTML = QUARTERS.map(function (q) { return opt(q, q, q === QUARTER); }).join('');
}
ROOT.getElementById('quarterSel').addEventListener('change', function (e) {
  var q = e.target.value;
  view.innerHTML = '<p class="load-state">Loading ' + esc(q) + '…</p>';
  load(q).then(function () { paintQuarters(); renderRoute(); }, function (err) { toast(err.message, true); });
});
function signOut() { frappe.app.logout(); }  // the desk's own sign-out
ROOT.getElementById('signOutBtn').addEventListener('click', signOut);
ROOT.getElementById('signOutBtnTop').addEventListener('click', signOut);

/* ======================= Start ======================= */
function start() {
  view.innerHTML = '<p class="load-state">Loading the tracker…</p>';
  load().then(function () {
    BOOTED = true; paintUser(); paintQuarters(); onHash();
    var h = ROOT.getElementById('viewTitle'); if (h) h.focus();
  }, function (err) {
    view.innerHTML = '<div class="load-state"><p><strong>The tracker could not load.</strong></p><p>' + esc(err.message) + '</p><button type="button" class="btn btn-primary" id="retryBtn">Try again</button></div>';
    ROOT.getElementById('retryBtn').addEventListener('click', start);
  });
}

// Views are routes: /app/vapt-dashboard/<view>
function go(name) {
  if (((frappe.get_route() || [])[1] || '') === name) onHash();
  else frappe.set_route('vapt-dashboard', name);
}
ROOT.addEventListener('click', function (e) {
  var a = e.target.closest && e.target.closest('a[data-route]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  go(a.getAttribute('data-route'));
});

return {
  start: start,
  onRoute: function () { if (BOOTED) onHash(); }
};
}
