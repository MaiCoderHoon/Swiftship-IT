"""Part B report: python -m api.report   (rebuilds the exceptions table first, then prints)."""
from api.db import get_connection
from api.reconcile import read_as_of, reconcile

FIX_TEXT = {  # what a person would do about each reason
    "late_delivered": "Cut SLA penalties on late deliveries",
    "late_undelivered": "Deliver the shipments already past their promise",
    "above_contract": "Dispute invoices above the contracted rate",
    "billed_twice": "Reject duplicate invoices",
    "billed_cancelled": "Reject invoices for cancelled orders",
    "no_update_48h": "Get a status from carriers on stalled shipments",
    "status_conflict": "Fix the contradictory ERP / tracking status",
    "orphan_invoice": "Find the order behind unmatched invoices",
    "orphan_tracking": "Find the order behind unmatched tracking events",
}

NO_DISPUTE_DATA_CENTS = 0  # disputed and credited: nothing records them yet


def usd(cents):
    return f"${cents / 100:,.2f}"  # display only; the cents were summed in SQL


def fetch(conn, sql):
    return conn.execute(sql).fetchall()


def build_report(conn):
    by_type = fetch(conn, """SELECT exception_type, count(*), count(DISTINCT order_id), sum(exposure_cents), sum(counted_cents)
                             FROM exceptions GROUP BY 1 ORDER BY 5 DESC, 4 DESC, 1""")
    by_carrier = fetch(conn, """SELECT carrier, count(*), sum(exposure_cents), sum(counted_cents)
                                FROM exceptions GROUP BY 1 ORDER BY 4 DESC, 1""")
    # Ranked by counted dollars only. Value exposed plays no part.
    top3 = fetch(conn, """SELECT exception_type, reason, count(DISTINCT order_id) FILTER (WHERE counted_cents > 0),
                                 sum(counted_cents)
                          FROM exceptions GROUP BY 1, 2 HAVING sum(counted_cents) > 0 ORDER BY 4 DESC, 2 LIMIT 3""")
    total = fetch(conn, "SELECT coalesce(sum(exposure_cents),0), coalesce(sum(counted_cents),0) FROM exceptions")[0]
    return by_type, by_carrier, top3, total


def money_columns(exposed, at_risk):
    return (f"{usd(exposed):>16}{usd(at_risk):>12}"
            f"{usd(NO_DISPUTE_DATA_CENTS):>10}{usd(NO_DISPUTE_DATA_CENTS):>10}")


def main():
    with get_connection() as conn:
        n = reconcile(conn)
        by_type, by_carrier, top3, total = build_report(conn)
    money_head = f"{'Value exposed':>16}{'At risk':>12}{'Disputed':>10}{'Credited':>10}"
    print(f"As of {read_as_of():%Y-%m-%d %H:%M} UTC. {n} exception rows.\n")
    print(f"{'Exception type':20}{'Rows':>5}{'Orders':>7}{money_head}")
    for t, rows, orders, exp, cnt in by_type:
        print(f"{t:20}{rows:5}{orders:7}{money_columns(exp, cnt)}")
    print(f"{'TOTAL':32}{money_columns(*total)}\n")
    print(f"{'Carrier':20}{'Rows':>5}{'':7}{money_head}")
    for c, rows, exp, cnt in by_carrier:
        print(f"{c:20}{rows:5}{'':7}{money_columns(exp, cnt)}")
    print("\nValue exposed: order value for stalled and status conflicts; invoice amount for orphan invoices;")
    print("same as at risk for SLA penalties and billing. Disputed and credited: no dispute data yet.")
    print("\nTop 3 fixes by money at risk")
    for rank, (t, reason, orders, cnt) in enumerate(top3, 1):
        print(f"{rank}. {FIX_TEXT[reason]} [{t}/{reason}]: {usd(cnt)} across {orders} orders")


if __name__ == "__main__":
    main()
