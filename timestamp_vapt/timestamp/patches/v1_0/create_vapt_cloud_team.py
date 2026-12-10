# Creates the Cloud Team User Group (name from site config vapt.cloud_team,
# default "Cloud Team") if it does not exist. Nothing existing is changed.
from timestamp.timestamp.vapt.setup import ensure_cloud_team


def execute():
	ensure_cloud_team()
