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
