# VAPT Tracker (Frappe v15 app)

Quarterly VAPT assessment, finding and remediation tracker for Svatantra Microfin.
Every change is saved in the Frappe database (MariaDB) with a history line saying who did what and when.

## What is inside

| Piece | Where | What it does |
|---|---|---|
| Circuit sign-in page | `/login` | Your animated sign-in. Frappe checks the password. Wrong password: red chip, vibration, "Access denied", lock after 3 tries. Right password: green, padlock opens, bars rise, the chip zooms into the tracker. |
| Tracker | `/vapt` | Your tracker (Dashboard, Applications, Findings, Team workload, 7 themes) reading and writing real data. A quarter picker sits in the top bar. |
| Desk forms | `/app` | Standard Frappe forms and lists for VAPT Finding, Assessment, Application, Team, Vendor, Settings. Use these for bulk edits, imports, reports and permissions. |
| Rules | `vapt_tracker/rules.py` | The business rules in plain Python: who owns a finding, CVSS bands, overdue and escalation, quarters. |
| Sample data | `vapt_tracker/seed_data/` | The Security Brigade report for Transact Explorer: all 16 findings with CVSS vectors, cause, impact, instances, CWE/CVE. |

### The rules the app enforces

* **Owner:** server findings go to the Cloud Team. Application findings go to the application's team. Applications ticked "Cloud Team owns application findings too" (Temenos LMS style) go to the Cloud Team for both. A coordinator can override an owner but must write a reason; it is logged.
* **Statuses:** Open, Addressed, Moved to revalidation, Reconfirmation, Reopened, Closed. UAT and Prod each are Pending / Fixed / N/A with a date.
* **Closing** needs Prod = Fixed or N/A. **Reopening** puts UAT and Prod back to Pending.
* **Roles**
  * VAPT Coordinator: everything. Only role that can set Reconfirmation, Reopened, Closed, change owners and add findings.
  * VAPT Team Engineer: sees and updates only their own team's findings (they cannot set the three coordinator statuses, change owners or add findings).
  * VAPT Manager: read-only, sees everything.
  * System Manager is treated as a coordinator.
* **Severity** includes Informational. Default targets: Critical 15, High 30, Medium 60, Low 90, Informational 180 days (change them in VAPT Settings).

## Install (Ubuntu 24.04, Frappe v15 production bench)

Run these on the server as the bench user (usually `ubuntu`). Replace the bench folder and site if yours differ.

```bash
# 1. Get the app into the bench. Pick ONE:
cd ~/frappe-bench
bench get-app https://github.com/nishalini-k/vapt_tracker.git      # from GitHub (private repo: use a token in the URL)
# bench get-app /home/ubuntu/vapt_tracker                          # or from an unzipped folder on the server

# 2. Install on the site
bench --site vapt.local install-app vapt_tracker
bench --site vapt.local migrate
bench build --app vapt_tracker
bench --site vapt.local clear-cache

# 3. Restart (production)
sudo supervisorctl restart all

# 4. Load the real report (safe to run twice)
bench --site vapt.local execute vapt_tracker.seed.load_security_brigade_report
```

Open `http://<server-ip>/login`. Sign in as Administrator first.

If a previous test copy of an app with this name exists: `bench --site vapt.local uninstall-app vapt_tracker`, then `bench remove-app vapt_tracker`, then start again.

### Push the zip contents to GitHub

```bash
unzip vapt_tracker_frappe_app.zip && cd vapt_tracker
git init && git add . && git commit -m "VAPT Tracker Frappe app"
git branch -M main
git remote add origin https://github.com/nishalini-k/vapt_tracker.git
git push -u origin main
```

## First-run checklist

1. **Users:** Desk > User > add each person, give one VAPT role (Coordinator, Team Engineer or Manager).
2. **Teams:** Desk > Responsible Team. "Cloud Team" already exists. Add the others and list each team's members (this is what limits engineers to their team's findings).
3. **Applications:** Desk > VAPT Application. Set owner, application team, URLs and servers. Tick "Cloud Team owns application findings too" where that applies. Transact Explorer is created by the sample data with that box ticked.
4. **Settings:** Desk > VAPT Settings. Check the target days, the financial-year start month (4 = April) and the email options.
5. **Assessments and findings:** create an assessment per application per quarter, then add findings by hand, by CSV import (button on the assessment) or by the tracker's Add finding button.

The sample report is dated Jan 2026, so the tracker opens on its quarter (Q3 FY25-26) when the current quarter is empty. Use the quarter picker in the top bar to switch. Its findings show as overdue because their target dates have passed. That is the real position, not a bug.

## Where the data lives

* Records: MariaDB tables named `tabVAPT Finding`, `tabVAPT Assessment`, `tabVAPT Application`, and so on.
* History: the **Status Log** table on each finding (status, UAT, Prod, owner and vendor-status changes, with the user and time) plus Frappe's own Version history (Track Changes is on).
* Backups: `bench --site vapt.local backup --with-files` (put it in cron). Copy the files in `sites/vapt.local/private/backups/` off the server.

## Tests

```bash
# Rules only, no site needed (run from the folder that contains this README)
python3 -m unittest vapt_tracker.tests.test_rules
# Full flow on a site
bench --site vapt.local run-tests --app vapt_tracker
```

## Honest status

* The rule tests pass offline, and every Python, JSON and JavaScript file passes a syntax check.
* The tracker page and the sign-in page were exercised in a headless browser against a mock of the server (all four screens, detail dialog, error toast, wrong and right password flows).
* **The app has not been installed on a live Frappe site yet.** The first install is the real test. If `install-app` or `migrate` stops with an error, send the last 30 lines. The likely places are DocType JSON details and the `/login` route rule in `hooks.py`.
* Not built (by choice): the summary page.

## Server notes

* Unstyled pages or 404 on `/assets/...`: `bench build`, `bench --site vapt.local clear-cache`, and `chmod o+x /home/ubuntu` so nginx can read the bench.
* `node-socketio` stuck in BACKOFF: `sudo ln -s "$(which node)" /usr/local/bin/node` then `sudo supervisorctl restart all`.
* The public IP changes when the instance restarts unless you attach an Elastic IP (EC2 > Elastic IPs > Allocate > Associate).
* Narrow the security group: allow 80/443 only from the office IPs you need and SSH (22) only from your own IP.
* Use HTTPS before real use: passwords cross the network when people sign in.
