"""Part B report: python -m api.report   (rebuilds the exceptions table first, then prints)."""
from api.db import get_connection
from api.reconcile import read_as_of, reconcile

FIX_TEXT = {  # what a person would do about each reason
    "late_delivered": "Claim SLA credits on late deliveries",
    "late_undelivered": "Chase carriers on shipments past the promise",
    "above_contract": "Dispute invoices above the contracted rate",
    "billed_twice": "Reject duplicate invoices",
    "billed_cancelled": "Reject invoices for cancelled orders",
    "no_update_48h": "Get a status from carriers on stalled shipments",
    "status_conflict": "Fix the contradictory ERP / tracking status",
    "orphan_invoice": "Find the order behind unmatched invoices",
    "orphan_tracking": "Find the order behind unmatched tracking events",
}

def usd(cents):
    return f"${cents / 100:,.2f}"  # display only; the cents were summed in SQL


def fetch(conn, sql):
    return conn.execute(sql).fetchall()


def build_report(conn):
    by_type = fetch(conn, """SELECT exception_type, count(*), count(DISTINCT order_id) FILTER (WHERE counted_cents > 0), sum(exposure_cents), sum(counted_cents)
                             FROM exceptions GROUP BY 1 ORDER BY 5 DESC, 1""")
    by_carrier = fetch(conn, """SELECT carrier, count(*), sum(exposure_cents), sum(counted_cents)
                                FROM exceptions GROUP BY 1 ORDER BY 4 DESC, 1""")
    top3 = fetch(conn, """SELECT exception_type, reason, count(DISTINCT order_id) FILTER (WHERE counted_cents > 0), sum(exposure_cents), sum(counted_cents)
                          FROM exceptions GROUP BY 1, 2 HAVING sum(counted_cents) > 0 ORDER BY 5 DESC, 2 LIMIT 3""")
    total = fetch(conn, "SELECT coalesce(sum(exposure_cents),0), coalesce(sum(counted_cents),0) FROM exceptions")[0]
    return by_type, by_carrier, top3, total


def main():
    with get_connection() as conn:
        n = reconcile(conn)
        by_type, by_carrier, top3, total = build_report(conn)
    print(f"As of {read_as_of():%Y-%m-%d %H:%M} UTC. {n} exception rows.\n")
    print(f"{'Exception type':22}{'Rows':>5}{'Orders':>7}{'Exposure':>15}{'Counted (at risk)':>20}")
    for t, rows, orders, exp, cnt in by_type:
        print(f"{t:22}{rows:5}{orders:7}{usd(exp):>15}{usd(cnt):>20}")
    print(f"{'TOTAL':22}{'':12}{usd(total[0]):>15}{usd(total[1]):>20}\n")
    print(f"{'Carrier':22}{'Rows':>5}{'Exposure':>22}{'Counted (at risk)':>20}")
    for c, rows, exp, cnt in by_carrier:
        print(f"{c:22}{rows:5}{usd(exp):>22}{usd(cnt):>20}")
    print("\nTop 3 fixes by dollars")
    for rank, (t, reason, orders, exp, cnt) in enumerate(top3, 1):
        print(f"{rank}. {FIX_TEXT[reason]} [{t}/{reason}]: {usd(cnt)} across {orders} orders")


if __name__ == "__main__":
    main()
