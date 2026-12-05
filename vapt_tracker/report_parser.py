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
	"Insecure Coding", "Design and Logic Flaw", "Application Misconfiguration",
)
IMPACTS = (
	"Integrity Compromise", "Information Disclosure", "User Account Compromise",
	"Application Process Bypass", "Application Compromise", "Encryption Compromise",
	"Denial Of Service", "Other",
)
RESPONSIBILITIES = ("Developer", "Network Administrator", "Database Administrator", "Other")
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
