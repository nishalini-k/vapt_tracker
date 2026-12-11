#!/usr/bin/env bash
# Builds the VAPT Desk Page from the original standalone page (www/vapt.html).
# Usage: build_vapt_page.sh <path to vapt.html> <timestamp_vapt/timestamp folder>
set -euo pipefail
SRC="$1"
OUT="$2"
PAGE="$OUT/timestamp/page/vapt_dashboard"
CSS_OUT="$OUT/public/css/vapt"
mkdir -p "$PAGE" "$CSS_OUT"

# Find each block by its marker, so any version of vapt.html works
L() { grep -n -m1 -x -F "$1" "$SRC" | cut -d: -f1; }
CSS_START=$(( $(L "<style>") + 1 )); CSS_END=$(( $(L "</style>") - 1 ))
MK_START=$(L "<div class=\"app\">"); MK_END=$(( $(grep -n -m1 "vaptData.js\"></script>" "$SRC" | cut -d: -f1) - 1 ))
JS_START=$(( $(L "(function () {") + 1 )); JS_END=$(( $(L "start();") - 1 ))
for v in CSS_START CSS_END MK_START MK_END JS_START JS_END; do [ "${!v}" -gt 1 ] || { echo "marker for $v not found"; exit 1; }; done
echo "css $CSS_START-$CSS_END  markup $MK_START-$MK_END  script $JS_START-$JS_END"

# ---------------------------------------------------------------- CSS (shadow DOM)
{
  echo "/* VAPT Dashboard styles. Loaded inside the page's Shadow DOM only, so nothing here reaches the rest of the desk."
  echo "   Generated from the original www/vapt.html; :root/html/body selectors are mapped to the shadow host. */"
  sed -n "${CSS_START},${CSS_END}p" "$SRC" | sed \
    -e 's/^:root{/:host{/' \
    -e 's/^html\[data-palette="dark"\]{/:host([data-palette="dark"]){/' \
    -e 's/^html,body{margin:0}/:host{display:block;--vapt-top:var(--navbar-height,48px)}/' \
    -e 's/^body{$/.vapt-body{/' \
    -e 's/^  body{background:#fff!important;color:#000!important}/  .vapt-body{background:#fff!important;color:#000!important}/' \
    -e 's/min-height:100vh;min-height:100dvh;/min-height:calc(100vh - var(--vapt-top));/' \
    -e 's/position:sticky;top:0;height:100vh;height:100dvh;/position:sticky;top:var(--vapt-top);height:calc(100vh - var(--vapt-top));/' \
    -e 's/position:sticky;top:0;z-index:10;height:auto;/position:sticky;top:var(--vapt-top);z-index:10;height:auto;/'
} > "$CSS_OUT/vapt_dashboard.css"

# ---------------------------------------------------------------- Page JS
MARKUP=$(sed -n "${MK_START},${MK_END}p" "$SRC" | sed -E 's#href="\#(dashboard|summary|applications|findings|reports|teams)"#href="/app/vapt-dashboard/\1"#')

APP=$(sed -n "${JS_START},${JS_END}p" "$SRC" | sed \
  -e 's/document\.getElementById(/ROOT.getElementById(/g' \
  -e 's/document\.querySelectorAll(/ROOT.querySelectorAll(/g' \
  -e 's/document\.querySelector(/ROOT.querySelector(/g' \
  -e 's/document\.activeElement/ROOT.activeElement/g' \
  -e 's/document\.documentElement/HOST/g' \
  -e "s#^var CSRF = BOOT.csrf_token || '';#var CSRF = frappe.csrf_token || BOOT.csrf_token || '';\nvar BOOTED = false;#" \
  -e "s#'/api/method/vapt_tracker.api.'#'/api/method/timestamp.timestamp.vapt.api.'#" \
  -e "s#location.replace('/login?redirect-to=/vapt')#location.replace('/login?redirect-to=/app/vapt-dashboard')#" \
  -e "s#location.hash = '\#reports'#go('reports')#" \
  -e "s#location.hash = '\#findings'#go('findings')#" \
  -e "s#var name = (location.hash || '').replace(/^\#/, '');#var name = (frappe.get_route() || [])[1] || '';#" \
  -e "/^window.addEventListener('hashchange', onHash);$/d" \
  -e "/^function signOut() {$/,/^}$/c\\
function signOut() { frappe.app.logout(); }  // the desk's own sign-out" \
  -e "s#paintUser(); paintQuarters(); onHash();#BOOTED = true; paintUser(); paintQuarters(); onHash();#")

cat > "$PAGE/vapt_dashboard.js" <<EOF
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
const VAPT_ASSET_VERSION = "2026.12.11-1";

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
	\$(wrapper).empty().append(host);
	const root = host.attachShadow({ mode: "open" });

	// Saved theme, otherwise follow the desk's light/dark setting
	let palette = null;
	try { palette = localStorage.getItem("vapt.palette"); } catch (e) { palette = null; }
	if (palette !== "dark" && palette !== "navy") {
		palette = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "navy";
	}
	host.setAttribute("data-palette", palette);

	root.innerHTML =
		\`<link rel="stylesheet" href="/assets/timestamp/css/vapt/vapt_dashboard.css?v=\${VAPT_ASSET_VERSION}">\` +
		\`<div class="vapt-body">\${VAPT_MARKUP}</div>\`;

	// Typing in the dashboard's fields must not trigger desk keyboard shortcuts
	host.addEventListener("keydown", (e) => {
		const t = e.composedPath()[0];
		if (t && /^(INPUT|TEXTAREA|SELECT)\$/.test(t.tagName)) e.stopPropagation();
	});

	const ready = window.VaptData
		? Promise.resolve()
		: vapt_load_script(\`/assets/timestamp/js/vapt/vaptData.js?v=\${VAPT_ASSET_VERSION}\`);
	ready.then(
		() => {
			window.vapt_dashboard_ctl = vapt_dashboard_app(root, host);
			window.vapt_dashboard_ctl.start();
		},
		(err) => frappe.msgprint(err.message)
	);
}

const VAPT_MARKUP = \`
${MARKUP}
\`;

// ---------------------------------------------------------------------------
// The dashboard itself (unchanged logic from the standalone page; DOM lookups
// go through the shadow root ROOT, theme through the shadow host HOST).
// ---------------------------------------------------------------------------
function vapt_dashboard_app(ROOT, HOST) {
${APP}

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
EOF

# Light-DOM styles: the host box, and printing a report without the desk around it
cat > "$PAGE/vapt_dashboard.css" <<'EOF'
/* VAPT Dashboard: only the host box lives in the desk's DOM; everything else is in its Shadow DOM. */
.vapt-host { display: block; width: 100%; min-width: 0; }
@media print {
	body[data-route^="vapt-dashboard"] .navbar,
	body[data-route^="vapt-dashboard"] .page-head,
	body[data-route^="vapt-dashboard"] .desk-sidebar { display: none !important; }
	body[data-route^="vapt-dashboard"] .page-container,
	body[data-route^="vapt-dashboard"] .container { margin: 0 !important; padding: 0 !important; max-width: none !important; }
}
EOF

cat > "$PAGE/vapt_dashboard.py" <<'EOF'
# Copyright (c) 2026, Sentinel and contributors
# For license information, please see license.txt

# The VAPT Dashboard page loads its data from timestamp.timestamp.vapt.api
# (bootstrap, set_status, import_report, ...). Nothing is needed here.
EOF

cat > "$PAGE/vapt_dashboard.json" <<'EOF'
{
 "content": null,
 "creation": "2026-12-10 10:00:00.000000",
 "docstatus": 0,
 "doctype": "Page",
 "idx": 0,
 "modified": "2026-12-10 10:00:00.000000",
 "modified_by": "Administrator",
 "module": "Timestamp",
 "name": "vapt-dashboard",
 "owner": "Administrator",
 "page_name": "vapt-dashboard",
 "roles": [
  {
   "role": "VAPT Coordinator"
  },
  {
   "role": "VAPT Team Engineer"
  },
  {
   "role": "VAPT Manager"
  },
  {
   "role": "System Manager"
  }
 ],
 "script": null,
 "standard": "Yes",
 "style": null,
 "system_page": 0,
 "title": "VAPT Dashboard"
}
EOF
echo "built: $PAGE and $CSS_OUT"
