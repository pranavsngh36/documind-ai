"""Transaction-scoped workspace quotas. All writers use the same advisory lock."""


class QuotaExceeded(Exception):
    pass


def lock_workspace(conn, workspace_id):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 719))", (str(workspace_id),))
