# Data model

```
Responsible Team (+ Responsible Team Member)        VAPT Vendor
        ^                                                ^
VAPT Application (+ URLs, Servers)                       |
        ^                                                |
VAPT Assessment  (one per application per quarter) ------+
        ^
VAPT Finding (+ Instances, References, Evidence, Status Log)
```

| DocType | Purpose |
|---|---|
| Responsible Team / Member | Teams and the users in them. Membership limits what engineers can see. |
| VAPT Settings (single) | Cloud Team, target days per severity, escalation days, financial-year start month, rules switches. |
| VAPT Vendor | The testing company (Security Brigade). |
| VAPT Application | Application, owner, team, scope URLs, servers, "Cloud Team owns application findings too" flag. |
| VAPT Assessment | One test cycle: vendor, dates, report, quarter, counts, delayed flag. |
| VAPT Finding | The finding: details, risk (CVSS score and vector, cause, impact, responsibility, difficulty), remediation (owner, engineer, status, UAT, Prod, vendor status), history. |
| Finding Instance / Reference / Evidence | Where it was found, CWE/CVE/documents, proof of fix. |
| VAPT Status Log | One row for every change: who, when, from, to, remark. |

Whitelisted methods used by the tracker page are in `vapt_tracker/api.py`:
`bootstrap`, `set_status`, `set_environment`, `change_owner`, `add_remark`, `add_finding`,
`import_findings`, `explain_ownership`, `get_quarters`, `get_review_data`.

## Justification for not closing (added)

Vapt Finding has four extra fields in the Remediation tab: `justification_category`, `justification`, `justification_by`, `justification_on`. Writing, changing or removing a justification adds a row to the finding's Status Log ("Justification added", "Justification updated", "Justification removed"). Coordinators and the owning team's engineers can write one; the Manager role is read-only. It does not change the status or the closing rule.

## Summary page fields (added)

- VAPT Application: `application_type` (Web Application or Mobile Application, default Web Application). Server findings are always shown as type Server.
- VAPT Finding: `tested_environment` (blank, UAT or Production). Left blank unless someone sets it; the Summary shows an en dash.
- Age is counted from Date Identified to today for open findings (to the closure date for closed ones). Open means any status except Closed.


## Reports and report import

- **Reports page** lists every VAPT Assessment (application, vendor, type, quarter, report date, finding counts). Opening one shows its findings and a printable layout (Print report). Restricted users only see reports containing findings visible to them.
- **Import** (Coordinators, and team engineers for their own team's applications; Cloud Team engineers also for applications flagged "Cloud Team owns application findings too"): upload a Security Brigade PDF, review the findings found, choose the application, set each finding to Application or Server, then confirm. Nothing is saved at preview.
- Repeat imports are skipped: an assessment is matched by (application, report date) and a finding by (assessment, vendor finding ID).
- The importer cannot create applications; pick an existing one. Install `poppler-utils` on the server for the best PDF text extraction.
- API: `preview_report`, `import_report`, `get_reports`, `get_report` in `vapt_tracker/api.py`; parser in `vapt_tracker/report_parser.py`.

### Report layouts the importer reads
- **Older template** (numbered findings, "Proof-Of-Concept", Responsibility/Difficulty).
- **Newer "Export ID" layout** (`#912072 HIGH VULNERABLE` headers, Remediation owner, Effort, per-URL status). The importer detects which one a PDF uses.
- In the newer layout each finding keeps the vendor's own status (Vulnerable, Confirmed Fixed, Fixed, Accepted Risk), and so does each affected URL. Tracker status on import: Vulnerable and Accepted Risk start as Open; Fixed starts as Moved to revalidation; Confirmed Fixed starts as Closed when a coordinator imports and as Addressed when an engineer does.
- Added vocabulary: cause "Brute Force Susceptibility", impacts "Access Compromised" and "Database Compromise", responsibility "System Administrator" (run `bench migrate`). The vendor's "Patch Management" is stored as "Insufficient Patch Management".
