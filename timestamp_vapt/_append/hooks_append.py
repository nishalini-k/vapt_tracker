

# =====================================================
# VAPT TRACKER (appended; nothing above was changed)
# =====================================================

# Engineers only see findings owned by their own team (a User Group)
permission_query_conditions = globals().get("permission_query_conditions", {})
permission_query_conditions["VAPT Finding"] = "timestamp.timestamp.doctype.vapt_finding.vapt_finding.get_permission_query_conditions"

has_permission = globals().get("has_permission", {})
has_permission["VAPT Finding"] = "timestamp.timestamp.doctype.vapt_finding.vapt_finding.has_permission"

# Daily jobs: refresh overdue/escalation flags, then e-mail the overdue digest.
# Added to the existing schedule; the jobs already listed above are kept.
scheduler_events.setdefault("daily", [])
scheduler_events["daily"] += [
    "timestamp.timestamp.vapt.tasks.refresh_flags",
    "timestamp.timestamp.vapt.tasks.send_overdue_digest",
]
