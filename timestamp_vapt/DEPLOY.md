# VAPT Tracker inside the timestamp app — deploy steps

Everything here is **additive**. No existing timestamp file is deleted or overwritten:

- New files only, all with `vapt` in their path (listed at the bottom).
- `hooks.py` gets a block **appended** at the end.
- `patches.txt` gets two lines **inserted** (one in each section).

## What it adds

| Kind | Name | Notes |
|---|---|---|
| DocType | VAPT Application | Application, owner, team, URLs and servers (as text), cloud-owns flag |
| DocType | VAPT Assessment | One test cycle; vendor is a text field |
| DocType | VAPT Finding | Instances, references and history are JSON fields; evidence = file attachments |
| Desk Page | `/app/vapt-dashboard` | The dashboard (Dashboard, Summary, Applications, Findings, Reports, Team workload) |
| Roles | VAPT Coordinator, VAPT Team Engineer, VAPT Manager | Created by a patch |
| Teams | Frappe's built-in **User Group** | One group per team; the Cloud Team group is created by a patch |
| Settings | site config key `vapt` | Optional; code defaults are used when absent |
| Jobs | 2 daily jobs | Added to timestamp's existing `scheduler_events["daily"]` |

The old standalone app had 13 doctypes; this has 3.

## 1. Back up first (on the server)

```bash
cd ~/frappe-bench
bench --site site1.local backup --with-files
tar czf ~/timestamp_backup_$(date +%F).tgz -C apps timestamp
```

## 2. Copy this folder to the server

From the Windows machine (PuTTY's pscp or OpenSSH scp), run in the folder that contains `timestamp_vapt`:

```powershell
scp -r timestamp_vapt frappe@UASENT2143:~/
```

## 3. Check nothing would be overwritten, then copy (no-clobber)

```bash
cd ~/timestamp_vapt
# Must print nothing. If it prints a path, stop: that file already exists in timestamp.
( cd timestamp && find . -type f ) | while read f; do [ -e ~/frappe-bench/apps/timestamp/timestamp/"$f" ] && echo "EXISTS: $f"; done

# -n = never overwrite an existing file
cp -rn timestamp/. ~/frappe-bench/apps/timestamp/timestamp/
```

## 4. Append to hooks.py and patches.txt

```bash
cd ~/frappe-bench/apps/timestamp/timestamp
cp hooks.py hooks.py.before_vapt
cp patches.txt patches.txt.before_vapt

cat ~/timestamp_vapt/_append/hooks_append.py >> hooks.py

# roles patch goes in [pre_model_sync] (inserted just above [post_model_sync]); cloud team patch at the end
sed -i '/^\[post_model_sync\]/i timestamp.patches.v1_0.create_vapt_roles\n' patches.txt
cat ~/timestamp_vapt/_append/patches_post_model_sync.txt >> patches.txt

# check: only additions
diff hooks.py.before_vapt hooks.py
diff patches.txt.before_vapt patches.txt
python3 -c "import ast,sys; ast.parse(open('hooks.py').read()); print('hooks.py OK')"
```

## 5. Migrate, build, restart

```bash
cd ~/frappe-bench
bench --site site1.local migrate
bench build --app timestamp
bench --site site1.local clear-cache
bench restart          # or: sudo supervisorctl restart all
```

## 6. Optional settings (site config)

Defaults: Cloud Team = "Cloud Team", target days Critical 15 / High 30 / Medium 60 / Low 90 / Informational 180,
escalation after 7 days, financial year starts in April, overdue e-mails off. To change any of them:

```bash
bench --site site1.local set-config -p vapt '{"cloud_team": "Cloud Team", "send_overdue_emails": 1, "reminder_days_before": 5, "target_days": {"Critical": 15, "High": 30}}'
```

Other keys: `escalation_after_days`, `fy_start_month`, `require_evidence_for_revalidation`,
`require_prod_fixed_to_close`, `comment_required_on_status_change`.

## 7. Set up people and teams

1. **User Group** list → create one group per team (e.g. "Cloud Team" already exists, add "LMS Team", …) and add members.
2. Give users a role: VAPT Coordinator, VAPT Team Engineer or VAPT Manager.
3. Coordinators who change a finding's owner pick a User Group: give **VAPT Coordinator** *read* on **User Group**
   in Role Permissions Manager if they are not System Managers.
4. Create VAPT Applications, then open **/app/vapt-dashboard**.

Optional sample data (16 findings from the Security Brigade report):

```bash
bench --site site1.local execute timestamp.timestamp.vapt.seed.load_security_brigade_report
```

## 8. Smoke test

```bash
bench --site site1.local execute timestamp.timestamp.vapt.api.bootstrap
```

Then in the browser: open `/app/vapt-dashboard`, switch views, open a finding, change a status, import a PDF report.

## Status workflow (Frappe Workflow "VAPT Finding Status")

The status flow (states, who may make each move, and the Prod condition for closing) is a Frappe Workflow, created by `vapt/workflow.py`. Create it once after copying the files:

```bash
bench --site site1.local execute timestamp.timestamp.vapt.workflow.run
```

Running it again leaves an existing workflow as it is. Each status and each move is one row: the row's role is All, and the row's condition says which roles may make the move. To rebuild it from the file (this replaces changes made in Desk): `--kwargs "{'reset': 1}"`. Change the flow without code in Desk at **/app/workflow/VAPT Finding Status**. If the workflow is switched off, the built-in rules in the finding controller apply instead.

## Undo (if needed)

```bash
cd ~/frappe-bench/apps/timestamp/timestamp
mv hooks.py.before_vapt hooks.py
mv patches.txt.before_vapt patches.txt
rm -r vapt doctype/vapt_application doctype/vapt_assessment doctype/vapt_finding page/vapt_dashboard public/css/vapt public/js/vapt patches/v1_0/create_vapt_roles.py patches/v1_0/create_vapt_cloud_team.py
cd ~/frappe-bench && bench --site site1.local migrate && bench restart
```
(The three VAPT doctypes then remain in the database as orphans; delete them from the DocType list if wanted.)

## Files added

```
timestamp/timestamp/vapt/                      api, queries, rules, report_parser, utils, tasks, setup, seed (+ seed_data)
timestamp/timestamp/doctype/vapt_application/
timestamp/timestamp/doctype/vapt_assessment/
timestamp/timestamp/doctype/vapt_finding/
timestamp/timestamp/page/vapt_dashboard/
timestamp/public/css/vapt/vapt_dashboard.css
timestamp/public/js/vapt/vaptData.js
timestamp/patches/v1_0/create_vapt_roles.py
timestamp/patches/v1_0/create_vapt_cloud_team.py
```
