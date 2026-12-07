"""Read a Security Brigade VAPT report and turn it into findings.

Pure Python (no Frappe imports) so it can be tested on its own:

    text = extract_text("report.pdf")
    result = parse_security_brigade(text)

The parser follows the layout of Security Brigade's report template. It never
guesses silently: anything it could not read is listed in result["warnings"], and
the tracker shows a preview for the person to check before anything is saved.
"""

import re
import shutil
import subprocess

SEVERITY_WORDS = ("Critical", "High", "Medium", "Low", "Informational")
RISK_LINE = re.compile(r"^(Critical|High|Medium|Low|Informational) Risk( Vulnerable)?$")
PAGE_LINE = re.compile(r"^P a g e \| \d+$")
SEV_ONLY = re.compile(r"^(Critical|High|Medium|Low|Informational)(Vulnerable)?$")

CAUSES = (
	"Insufficient Authorization", "Insufficient Patch Management", "Insufficient Encryption",
	"Insufficient Input Validation", "Insecure Configuration", "Insufficient Transport Layer Protection",
	"Insecure Coding", "Design and Logic Flaw", "Application Misconfiguration", "Brute Force Susceptibility",
)
IMPACTS = (
	"Integrity Compromise", "Information Disclosure", "User Account Compromise",
	"Application Process Bypass", "Application Compromise", "Encryption Compromise",
	"Denial Of Service", "Access Compromised", "Database Compromise", "Other",
)
RESPONSIBILITIES = ("Developer", "Network Administrator", "Database Administrator", "System Administrator", "Other")
DIFFICULTIES = ("Easy", "Medium", "Difficult")

# Findings about the server (TLS, ciphers, patch levels) rather than application code
CUT_WIDTH = 34  # width of the URL column in the report; longer pieces were cut mid-word
SERVER_HINTS = re.compile(r"\b(tls|ssl|cipher|lucky ?13|ssh|smb|rdp|operating system|os version|open port|server version|banner)\b", re.I)

CWE_NAMES = {
	"CWE-20": "Improper Input Validation", "CWE-116": "Improper Encoding or Escaping of Output",
	"CWE-200": "Exposure of Sensitive Information to an Unauthorized Actor", "CWE-269": "Improper Privilege Management",
	"CWE-284": "Improper Access Control", "CWE-285": "Improper Authorization",
	"CWE-326": "Inadequate Encryption Strength", "CWE-327": "Use of a Broken or Risky Cryptographic Algorithm",
	"CWE-345": "Insufficient Verification of Data Authenticity", "CWE-346": "Origin Validation Error",
	"CWE-352": "Cross-Site Request Forgery (CSRF)", "CWE-434": "Unrestricted Upload of File with Dangerous Type",
	"CWE-523": "Unprotected Transport of Credentials", "CWE-614": "Sensitive Cookie in HTTPS Session Without 'Secure' Attribute",
	"CWE-639": "Authorization Bypass Through User-Controlled Key", "CWE-693": "Protection Mechanism Failure",
	"CWE-759": "Use of a One-Way Hash without a Salt", "CWE-1004": "Sensitive Cookie Without 'HttpOnly' Flag",
	"CWE-1104": "Use of Unmaintained Third Party Components", "CWE-1275": "Sensitive Cookie with Improper SameSite Attribute",
}


# ---------------------------------------------------------------- text
def extract_text(pdf_path):
	"""PDF to text. Prefers poppler's pdftotext (what the parser was built on), falls back to pypdf."""
	exe = shutil.which("pdftotext")
	if exe:
		try:
			out = subprocess.run([exe, pdf_path, "-"], capture_output=True, timeout=120, check=True)
			text = out.stdout.decode("utf-8", errors="replace")
			if text.strip():
				return text
		except Exception:
			pass
	try:
		from pypdf import PdfReader
	except ImportError as e:  # pragma: no cover
		raise RuntimeError("No PDF reader is installed. Run: sudo apt install poppler-utils") from e
	reader = PdfReader(pdf_path)
	return "\n".join((p.extract_text() or "") for p in reader.pages)


def _norm(s):
	return re.sub(r"[^a-z0-9]", "", s.lower())


def _fix_dashes(s):
	"""Some PDF readers turn dashes into '?'. Put a spaced dash back when it sits between words."""
	return re.sub(r"(\w)\?(\w)", r"\1 - \2", s).replace("  ", " ").strip()


def _lines(text):
	return [l.rstrip() for l in text.replace("\r", "").split("\n")]


# ---------------------------------------------------------------- header
def _header(T, warnings):
	head = T[:60]
	joined = " ".join(l.strip() for l in head[:8])
	m = re.search(r"Testing of\s+(.+?)\s+for\s+(.+?)(?:\s+\d+\b|\s+Contents)", joined)
	application = m.group(1).strip() if m else ""
	customer = m.group(2).strip() if m else ""
	if not application:
		warnings.append("Could not read the application name from the cover page.")

	def after(label):
		for i, l in enumerate(head):
			if l.strip() == label and i + 1 < len(head):
				return head[i + 1].strip()
		return ""

	created, approved, date = after("CREATED BY"), after("APPROVED BY"), after("DATE")
	if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
		warnings.append("Could not read the report date from the cover page.")
		date = ""
	vendor, address = "", []
	if date:
		i = next((k for k, l in enumerate(head) if l.strip() == date), None)
		if i is not None:
			rest = [l.strip() for l in head[i + 1:] if l.strip()]
			if rest and rest[0].isupper():
				vendor = rest[0].title().replace("Infosec", "Infosec")
				for l in rest[1:]:
					if PAGE_LINE.match(l):
						break
					address.append(l)
	return dict(application=application, customer=customer, created_by=created, approved_by=approved,
	            report_date=date, vendor=vendor, address=" ".join(a.strip().rstrip(",") + "," for a in address).rstrip(","))


def _timeline(text):
	m = re.search(r"was started on (\d{4}-\d{2}-\d{2}) and completed on (\d{4}-\d{2}-\d{2})", text)
	return (m.group(1), m.group(2)) if m else ("", "")


def _assessment_type(text):
	m = re.search(r"\b(Grey|Black|White)-Box (Web Application|Mobile Application)", text)
	return "%s-Box %s" % (m.group(1), m.group(2)) if m and m.group(2) == "Web Application" else (
		"Mobile Application" if m else "")


# ---------------------------------------------------------------- findings
def _index_titles(T):
	"""Titles from the 'Vulnerabilities' table near the start (hyphens are kept there)."""
	for i in range(len(T) - 3):
		if T[i].strip() == "Vulnerabilities" and T[i + 1].strip() == "Title" and T[i + 2].strip() == "Risk":
			j = i + 4 if T[i + 3].strip() == "Status" else i + 3
			titles = []
			while j < len(T) and not SEV_ONLY.match(T[j].strip()):
				if T[j].strip():
					titles.append(T[j].strip())
				j += 1
			sev_count = 0
			while j < len(T) and (SEV_ONLY.match(T[j].strip()) or not T[j].strip()):
				if SEV_ONLY.match(T[j].strip()):
					sev_count += 1
				j += 1
			return titles, sev_count
	return [], 0


def _block_starts(T):
	starts = []
	cand = [i for i, l in enumerate(T) if RISK_LINE.match(l.strip())]
	for n, i in enumerate(cand):
		end = cand[n + 1] if n + 1 < len(cand) else len(T)
		body = [x.strip() for x in T[i:end]]
		# A real finding has these labels; the cover-page summary does not
		if "Description" in body and "Responsibility" in body:
			starts.append(i)
	return starts


def _title_lines(T, i):
	"""Title lines wrap over several lines and sit after the risk line (when it says
	Vulnerable) or before it (when it does not)."""
	if T[i].strip().endswith("Vulnerable"):
		out, j = [], i + 1
		while j < len(T) and T[j].strip() not in ("Proof-Of-Concept", "Description", "Proof of Concept"):
			if T[j].strip():
				out.append(T[j].strip())
			j += 1
			if len(out) > 6:
				break
		return out
	out, j = [], i - 1
	while j >= 0 and not PAGE_LINE.match(T[j].strip()):
		if T[j].strip():
			out.insert(0, T[j].strip())
		j -= 1
		if len(out) > 6:
			break
	return out


def _pick_in(value, allowed, sec, idx):
	"""Value printed above its label; look a couple of lines higher if a wrap got in the way."""
	for back in (1, 2, 3):
		if idx - back < 0:
			break
		v = sec[idx - back].strip()
		for a in allowed:
			if v == a:
				return a
	return ""


def _block(sec, start_label, stop_pattern):
	ia = next((i for i, l in enumerate(sec) if l.strip() == start_label), None)
	if ia is None:
		return ""
	ib = next((i for i in range(ia + 1, len(sec)) if re.match(stop_pattern, sec[i].strip())), len(sec))
	return " ".join(x.strip() for x in sec[ia + 1:ib] if x.strip() and not PAGE_LINE.match(x.strip()))


def _instances(sec):
	ii = next((i for i, l in enumerate(sec) if l.strip() == "Instances"), None)
	if ii is None:
		return [], ""
	ie = next((i for i in range(ii, len(sec)) if sec[i].startswith("Common Weakness") or sec[i].startswith("Reference Documents")), len(sec))
	host = ""
	out, cur = [], []
	for l in sec[ii + 1:ie]:
		l = l.strip()
		if not l or PAGE_LINE.match(l) or l.startswith("URL Parameters") or l in ("URL", "Parameters", "Status", "POC"):
			continue
		if re.match(r"^https?://[^/\s]+/?$", l):
			host = l.rstrip("/")
			continue
		done = l.endswith("Vulnerable")
		if done:
			l = l[: -len("Vulnerable")].strip().rstrip("*").strip()
		if l:
			cur.append(l)
		if done:
			out.append(" ".join(cur))
			cur = []
	rows = []
	if not out:
		# Some findings print the table as two columns: all the URLs, then all the parameters
		seg = [x.strip() for x in sec[ii + 1:ie] if x.strip() and not PAGE_LINE.match(x.strip())]
		if "URL" in seg and "Parameters" in seg:
			a, b = seg.index("URL"), seg.index("Parameters")
			urls = [x for x in seg[a + 1:b] if x.startswith("/")]
			params = []
			for x in seg[b + 1:]:
				if x in ("Status", "POC") or x.startswith(("Common Weakness", "Reference")):
					break
				params.append(x)
			for n, u in enumerate(urls):
				rows.append(dict(url=u, parameter=params[n] if n < len(params) else ""))
			return rows, host
	for t in out:
		t = re.sub(r"\s+POC\b", "", t).strip()
		toks = t.split(" ")
		url = toks[0]
		rest = toks[1:]
		piece = url
		# The PDF wraps long paths and drops the hyphen at the break: '/tb' + 'server/api/...'
		if rest and re.fullmatch(r"/[A-Za-z0-9]{1,4}", url) and "/" in rest[0] and rest[0][:1].islower():
			piece = rest.pop(0)
			url += "-" + piece
		# A piece ending in '/' is the tail of a wrapped path ('transactionRe' + 'quests/')
		while rest and re.fullmatch(r"[a-z0-9]+/", rest[0]):
			piece = rest.pop(0)
			url += piece
		# The column is about CUT_WIDTH characters wide: a path piece that fills it was cut mid-word
		if rest and len(piece) >= CUT_WIDTH and re.fullmatch(r"[a-z][A-Za-z]{0,11}/?", rest[0]):
			url += rest.pop(0)
			while rest and re.fullmatch(r"[a-z0-9]+/", rest[0]):
				url += rest.pop(0)
		param = " ".join(rest).strip()
		if param and re.fullmatch(r"[A-Za-z0-9_.,\- ]+", param) and ("." in param or "_" in param) and ">>" not in param:
			param = param.replace(" ", "")
		rows.append(dict(url=url, parameter=param))
	return rows, host


def _references(sec):
	refs, seen = [], set()
	for l in sec:
		l = l.strip()
		m = re.match(r"^(CWE-\d+)(?::\s*(.*))?$", l)
		if m:
			refs.append(dict(type="CWE", id=m.group(1), description=m.group(2) or ""))
		m = re.match(r"^(CVE-\d+-\d+)\s*:\s*(.*)$", l)
		if m:
			refs.append(dict(type="CVE", id=m.group(1), description=m.group(2)[:240]))
		if re.match(r"^https?://\S+$", l) and not re.match(r"^https?://[^/\s]+/?$", l):
			refs.append(dict(type="Document", id=l[:140], description=""))
	out = []
	for r in refs:
		key = (r["type"], r["id"])
		if key in seen:
			continue
		seen.add(key)
		if r["type"] == "CWE" and not r["description"]:
			r["description"] = CWE_NAMES.get(r["id"], "")
		out.append(r)
	return out


def parse_security_brigade(text, id_prefix="SB"):
	"""Read either layout of Security Brigade's report (the older numbered template or the
	newer 'Export ID' layout) and return the same result shape."""
	if re.search(r"^\s*AFFECTED INSTANCES \(\d+\)\s*$", text, re.M) and "REMEDIATION OWNER" in text:
		return parse_security_brigade_v2(text)
	return _parse_v1(text, id_prefix)


def _parse_v1(text, id_prefix="SB"):
	warnings = []
	T = _lines(text)
	if not any("Penetration Testing" in l for l in T[:30]):
		warnings.append("This does not look like a Security Brigade report (no 'Penetration Testing' cover page).")
	header = _header(T, warnings)
	start_date, end_date = _timeline(text)
	index_titles, index_count = _index_titles(T)
	starts = _block_starts(T)
	if not starts:
		return dict(ok=False, header=header, assessment={}, findings=[],
		            warnings=warnings + ["No findings were found in this file."])
	if index_count and index_count != len(starts):
		warnings.append("The report's summary table lists %d findings but %d were read." % (index_count, len(starts)))

	# Match each body title to the summary table, which keeps hyphens
	pool = list(index_titles)
	bounds = starts + [next((i for i in range(starts[-1], len(T)) if T[i].strip() in ("Recommendation", "Appendix")), len(T))]
	findings = []
	for k, i in enumerate(starts):
		sec = T[i:bounds[k + 1]]
		sev = RISK_LINE.match(T[i].strip()).group(1)
		cand = _title_lines(T, i)
		title = " ".join(cand)
		target = _norm(title)
		got, used = [], 0
		for n in range(1, min(4, len(pool)) + 1):
			joined = "".join(pool[:n])
			if _norm(joined) == target:
				got = pool[:n]
				used = n
				break
		if got:
			title = " ".join(got)
			pool = pool[used:]
		else:
			warnings.append("Finding %d: could not match the title with the summary table, using the page text." % (k + 1))
		title = _fix_dashes(title)

		txt = "\n".join(sec)
		m = re.search(r"CVSS Base Score: ([\d.]+)\s*\n\s*(CVSS:3\.\d/\S+)", txt)
		score = float(m.group(1)) if m else None
		vector = m.group(2) if m else ""
		if not m:
			warnings.append("Finding %d (%s): no CVSS score found." % (k + 1, title[:40]))

		def val(label, allowed, fallback, _sec=sec, _k=k):
			idx = next((n for n, l in enumerate(_sec) if l.strip() == label), None)
			if idx is None:
				return fallback
			got_val = _pick_in(None, allowed, _sec, idx)
			if not got_val:
				warnings.append("Finding %d: %s was not recognised, set to %s." % (_k + 1, label, fallback or "blank"))
				return fallback
			return got_val

		cause = val("Cause", CAUSES, "")
		impact = val("Impact", IMPACTS, "Other")
		resp = val("Responsibility", RESPONSIBILITIES, "Other")
		diff = val("Difficulty", DIFFICULTIES, "")

		desc = _fix_dashes(_block(sec, "Description", r"^(Step 1|As can be seen|Recommendations?$|Instances|Proof)"))
		rec = _block(sec, "Recommendations", r"^Instances") or _block(sec, "Recommendation", r"^Instances")
		rec = re.sub(r"^(It is recommended to (?:do|implement) the following mitigations:|To mitigate this risk, implement the steps listed below:)\s*", "", rec)
		rec = _fix_dashes(rec)[:1800]
		inst, host = _instances(sec)
		inst = [dict(url=(host + r["url"]) if host and r["url"].startswith("/") else r["url"], parameter=r["parameter"]) for r in inst]
		findings.append(dict(
			vendor_id="%s-%02d" % (id_prefix, k + 1), title=title, severity=sev,
			finding_type="Server" if SERVER_HINTS.search(title) else "Application",
			cvss_score=score, cvss_vector=vector, cause=cause, impact=impact, responsibility=resp, difficulty=diff,
			description=desc, recommendation=rec, instances=inst, references=_references(sec),
		))

	assessment = dict(
		assessment_type=_assessment_type(text), start_date=start_date, completion_date=end_date,
		report_date=header["report_date"], created_by_consultant=header["created_by"],
		approved_by_consultant=header["approved_by"],
	)
	return dict(ok=True, header=header, assessment=assessment, findings=findings, warnings=warnings)



# ====================================================================
# Newer layout: "Export ID" reports, one #id header per finding
# ====================================================================
import datetime as _dt

V2_SEVERITY = {"CRITICAL": "Critical", "HIGH": "High", "MEDIUM": "Medium", "LOW": "Low", "INFORMATIONAL": "Informational"}
V2_STATUS = {"VULNERABLE": "Vulnerable", "CONFIRMED FIX": "Confirmed Fixed", "FIXED - NOT YET VERIFIED": "Fixed",
             "FIXED": "Fixed", "ACCEPTED RISK": "Accepted Risk"}
V2_HEAD = re.compile(r"^#(\d+)\s+(CRITICAL|HIGH|MEDIUM|LOW|INFORMATIONAL)\s+(VULNERABLE|CONFIRMED FIX|FIXED - NOT YET VERIFIED|ACCEPTED RISK)$")
V2_NOISE = (
	re.compile(r"^GREY-BOX WEB APPLICATION PENETRATION TESTING\s+[\u2014-]"),
	re.compile(r"^Confidential\s+\u00b7\s+Page \d+ of \d+$"),
	re.compile(r"^SB-[A-Z0-9]{3,}-[A-Z0-9]{3,}$"),
	re.compile(r"^Export ID\b"),
	re.compile(r"^3\. Findings$"),
	re.compile(r"^3\.\d\s+\w+ findings \(\d+\)$"),
)
V2_LABELS = {
	"SUMMARY", "DESCRIPTION", "STEPS TO REPRODUCE", "RECOMMENDATION", "CWE", "CVE", "COMPLIANCE", "REFERENCES",
	"CVSS V3.1 SCORE", "CVSS V3.1 METRICS", "IMPACT", "CAUSE", "REMEDIATION OWNER", "EFFORT", "CVSS V3.1 VECTOR",
}
V2_INSTANCES = re.compile(r"^AFFECTED INSTANCES \((\d+)\)$")
V2_STATUS_TAIL = re.compile(r"\s+(Vulnerable|Confirmed Fix|Fixed - Not Yet Verified|Accepted Risk)$", re.I)
# What the vendor prints -> what the tracker offers
V2_CAUSE_MAP = {"patch management": "Insufficient Patch Management", "brute force susceptibility": "Brute Force Susceptibility"}
V2_END = re.compile(r"^(4\. All in-scope assets|Application \(\d+\)|5\. Remediation and prioritisation)")


def _v2_date(s):
	try:
		return _dt.datetime.strptime(s.strip(), "%d %B %Y").date().isoformat()
	except Exception:
		return ""


def _v2_clean(text):
	out = []
	for raw in text.replace("\r", "").split("\n"):
		l = raw.strip()
		if not l or any(p.match(l) for p in V2_NOISE):
			continue
		out.append(l)
	return out


def _v2_after(L, label, n=1, limit=60):
	for i, l in enumerate(L[:limit]):
		if l == label and i + n < len(L):
			return L[i + 1:i + 1 + n]
	return []


def _v2_header(L, text, warnings):
	app = ""
	for i, l in enumerate(L[:12]):
		if re.sub(r"\s", "", l).startswith("TECHNICALREPORT") and i + 1 < len(L):
			app = L[i + 1]
			break
	if not app:
		warnings.append("Could not read the application name from the cover page.")
	customer = next((l[len("Prepared for "):] for l in L[:12] if l.startswith("Prepared for ")), "")
	issued = _v2_after(L, "ISSUED", limit=60)
	report_date = _v2_date(issued[0]) if issued else ""
	if not report_date:
		warnings.append("Could not read the issue date from the cover page.")
	window = _v2_after(L, "ASSESSMENT WINDOW", limit=60)
	start = end = ""
	if window:
		parts = re.split(r"\s+[\u2013-]\s+", window[0])
		if len(parts) == 2:
			start, end = _v2_date(parts[0]), _v2_date(parts[1])
	report_id = (_v2_after(L, "REPORT ID", limit=60) or [""])[0]
	vendor, address = "", []
	if "ASSESSOR" in L:
		i = L.index("ASSESSOR")
		name = []
		for l in L[i + 1:i + 5]:
			if "@" in l:
				break
			name.append(l)
		vendor = " ".join(name).strip()
	if "Head Office" in L:
		i = L.index("Head Office")
		for l in L[i + 1:i + 8]:
			if l == "Branch Office":
				break
			address.append(l.rstrip(","))
	asset = ""
	for i, l in enumerate(L):
		if l.startswith("Application ") and re.match(r"^Application [\w.-]+\.[a-z]{2,}$", l):
			asset = l.split(" ", 1)[1]
			break
	m = re.search(r"\b(Grey|Black|White)-Box (Web Application|Mobile Application)\b", text)
	atype = "%s-Box %s" % (m.group(1), m.group(2)) if m and m.group(2) == "Web Application" else (
		"Mobile Application" if m else "")
	return dict(application=app, customer=customer, created_by="", approved_by="", report_date=report_date,
	            vendor=vendor, address=", ".join(address), report_id=report_id, asset=asset), start, end, atype


def _v2_pick(lines, allowed, mapping=None):
	"""A value that may have wrapped over two lines: match it against what the tracker allows."""
	mapping = mapping or {}
	for n in (1, 2, 3):
		cand = " ".join(lines[:n]).strip()
		key = cand.lower()
		if key in mapping:
			return mapping[key]
		for a in allowed:
			if a.lower() == key:
				return a
	return ""


def _v2_sections(block):
	"""{label: [lines]} for one finding. A label may appear in any order and the value can sit after
	later labels in some text extractions, so values are read per label."""
	sec, cur, order = {}, None, []
	for l in block:
		m = V2_INSTANCES.match(l)
		if m:
			cur = "INSTANCES"
			sec[cur] = []
			continue
		if l in V2_LABELS:
			cur = l
			sec.setdefault(cur, [])
			continue
		if cur is not None:
			sec[cur].append(l)
	return sec


def _v2_text(lines, newline_on_caps=True):
	out = []
	for l in lines:
		if newline_on_caps and re.fullmatch(r"[A-Z][A-Z \-/&]{3,}", l):
			out.append("\n" + l + "\n")
		else:
			out.append(l)
	return re.sub(r"\s*\n\s*", "\n", " ".join(out)).strip()


def _v2_instances(lines, status_default):
	entries = []
	for l in lines:
		if l.lower().startswith("http") or not entries:
			entries.append(l)
		else:
			entries[-1] += " " + l
	rows = []
	for raw in entries:
		raw = raw.strip()
		st = status_default
		m = V2_STATUS_TAIL.search(raw)
		if m:
			st = V2_STATUS[m.group(1).upper()]
			raw = raw[:m.start()].strip()
		param = ""
		mp = re.match(r"^(\S+)\s+\((.*)\)$", raw)
		if mp:
			raw, param = mp.group(1), mp.group(2).strip()
		raw = re.sub(r"(\.(?:com|in|org|net|co\.in))(api/)", r"\1/\2", raw)  # the report drops a slash now and then
		rows.append(dict(url=raw, parameter=param, status=st))
	return rows


def parse_security_brigade_v2(text):
	warnings = []
	L = _v2_clean(text)
	header, start, end, atype = _v2_header(L, text, warnings)
	if not header["vendor"]:
		warnings.append("Could not read the assessor name; the vendor will be left blank.")
	starts = [i for i, l in enumerate(L) if V2_HEAD.match(l)]
	if not starts:
		return dict(ok=False, header=header, assessment={}, findings=[],
		            warnings=warnings + ["No findings were found in this file."])
	stop = next((i for i in range(starts[-1] + 1, len(L)) if V2_END.match(L[i])), len(L))
	bounds = starts + [stop]
	findings = []
	for k, i in enumerate(starts):
		block = L[i + 1:bounds[k + 1]]
		m = V2_HEAD.match(L[i])
		vid, sev, vstatus = "#" + m.group(1), V2_SEVERITY[m.group(2)], V2_STATUS[m.group(3)]
		cwe_at = next((n for n, l in enumerate(block) if re.match(r"^CWE-\d+", l)), None)
		title = " ".join(block[:cwe_at]) if cwe_at else (block[0] if block else "")
		title = title.strip()
		if cwe_at is None:
			warnings.append("Finding %s: no CWE line found under the title." % vid)
		sec = _v2_sections(block[cwe_at + 1:] if cwe_at is not None else block[1:])
		joined = "\n".join(block)
		sm = next((x for x in sec.get("CVSS V3.1 SCORE", []) if re.fullmatch(r"\d+(\.\d+)?", x)), None)
		score = float(sm) if sm is not None else None
		vm = re.search(r"^(CVSS:3\.\d/\S+)$", joined, re.M)
		vector = vm.group(1) if vm else ""
		if score is None:
			warnings.append("Finding %s (%s): no CVSS score found." % (vid, title[:40]))

		def one(label, allowed, mapping=None, _sec=sec, _vid=vid, blank=""):
			got = _v2_pick(_sec.get(label, []), allowed, mapping)
			if not got:
				warnings.append("Finding %s: %s %s was not recognised%s." % (
					_vid, label.title(), "(%s)" % " ".join(_sec.get(label, [])[:2]) if _sec.get(label) else "(missing)",
					", set to %s" % blank if blank else ""))
			return got or blank

		cause = one("CAUSE", CAUSES, V2_CAUSE_MAP)
		impact = one("IMPACT", IMPACTS, blank="Other")
		resp = one("REMEDIATION OWNER", RESPONSIBILITIES, blank="Other")
		diff = one("EFFORT", DIFFICULTIES)

		refs, seen = [], set()

		def add_ref(t, i, d=""):
			if (t, i) not in seen:
				seen.add((t, i))
				refs.append(dict(type=t, id=i, description=d))

		cw = re.match(r"^(CWE-\d+)\s*\u00b7\s*(.*)$", block[cwe_at]) if cwe_at is not None else None
		if cw:
			add_ref("CWE", cw.group(1), cw.group(2).split(" A0")[0].strip())
		if cwe_at is not None:
			o = re.search(r"\bA\d{2}\s+(A\d{2}:\d{4})\s+(.+)$", block[cwe_at])
			if o:
				add_ref("OWASP", o.group(1), o.group(2).strip())
		for l in sec.get("CWE", []):
			c = re.match(r"^(CWE-\d+)\s*\u00b7\s*(.*)$", l)
			if c:
				add_ref("CWE", c.group(1), c.group(2).strip())
		for l in sec.get("COMPLIANCE", []):
			for o in re.finditer(r"(A\d{2}:\d{4})\s+([A-Za-z ]+?)(?=\s+PCI DSS|\s*$|\s+A\d{2}\b)", l):
				add_ref("OWASP", o.group(1), o.group(2).strip())
		cur = None
		for l in sec.get("CVE", []):
			c = re.match(r"^(CVE-\d+-\d+)\s*\u00b7\s*(.*)$", l)
			if c:
				cur = [c.group(1), c.group(2)]
				refs.append(dict(type="CVE", id=c.group(1), description=""))
				seen.add(("CVE", c.group(1)))
				refs[-1]["_buf"] = c.group(2)
				cur = refs[-1]
			elif cur is not None:
				cur["_buf"] += " " + l
		for r in refs:
			if "_buf" in r:
				r["description"] = r.pop("_buf")[:240]
		for l in sec.get("REFERENCES", []):
			if re.match(r"^https?://\S+$", l):
				add_ref("Document", l[:140])

		inst = _v2_instances(sec.get("INSTANCES", []), vstatus)
		want = next((int(V2_INSTANCES.match(l).group(1)) for l in block if V2_INSTANCES.match(l)), None)
		if want is not None and want != len(inst):
			warnings.append("Finding %s: the report lists %d affected instances but %d were read." % (vid, want, len(inst)))

		rec = _v2_text(sec.get("RECOMMENDATION", []))
		if not rec:
			rec = _v2_text(sec.get("SUMMARY", []), False)
		findings.append(dict(
			vendor_id=vid, title=title, severity=sev, vendor_status=vstatus,
			finding_type="Server" if SERVER_HINTS.search(title) else "Application",
			cvss_score=score, cvss_vector=vector, cause=cause, impact=impact, responsibility=resp, difficulty=diff,
			description=_v2_text(sec.get("DESCRIPTION", []), False), recommendation=rec[:3000],
			instances=inst, references=refs,
		))

	declared = re.search(r"^All findings \((\d+)\)$", "\n".join(L), re.M)
	if declared and int(declared.group(1)) != len(findings):
		warnings.append("The report's summary table lists %s findings but %d were read." % (declared.group(1), len(findings)))
	assessment = dict(
		assessment_type=atype, start_date=start, completion_date=end, report_date=header["report_date"],
		created_by_consultant="", approved_by_consultant="",
	)
	return dict(ok=True, header=header, assessment=assessment, findings=findings, warnings=warnings)
