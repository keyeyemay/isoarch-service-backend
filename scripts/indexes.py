"""Create/drop the δ¹³C index and compare query plans (PostgreSQL).

    python -m scripts.indexes create
    python -m scripts.indexes drop
    python -m scripts.indexes status
    python -m scripts.indexes explain [--c13-max -24.5]

`explain` runs EXPLAIN ANALYZE for the same two queries GET /services executes
with the c13_max filter: COUNT(*) for total and one page with LIMIT/OFFSET.
"""
import argparse

from sqlalchemy import text

from db.session import engine

INDEX = "idx_isotopic_signatures_delta_c13"
TABLE = "isotopic_signatures"
CREATE = f"CREATE INDEX IF NOT EXISTS {INDEX} ON {TABLE}(delta_c13)"
DROP = f"DROP INDEX IF EXISTS {INDEX}"
WHERE = "status = 'published' AND delta_c13 <= :c13"
QUERIES = {
    "total (COUNT)": f"SELECT count(*) FROM {TABLE} WHERE {WHERE}",
    "page (LIMIT 12 OFFSET 0)": f"SELECT * FROM {TABLE} WHERE {WHERE} ORDER BY id LIMIT 12 OFFSET 0",
}


def exists(conn) -> bool:
    return conn.execute(text("SELECT 1 FROM pg_indexes WHERE indexname = :name"), {"name": INDEX}).first() is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["create", "drop", "status", "explain"])
    parser.add_argument("--c13-max", type=float, default=-24.5, help="порог δ¹³C для explain")
    args = parser.parse_args()

    with engine.begin() as conn:
        if args.command == "create":
            conn.execute(text(CREATE))
            conn.execute(text(f"ANALYZE {TABLE}"))
            print(CREATE)
        elif args.command == "drop":
            conn.execute(text(DROP))
            print(DROP)
        elif args.command == "status":
            print(f"{INDEX}: {'есть' if exists(conn) else 'нет'}")
        else:
            print(f"{INDEX}: {'есть' if exists(conn) else 'нет'}; δ¹³C <= {args.c13_max}\n")
            for name, sql in QUERIES.items():
                print(f"-- {name}\nEXPLAIN ANALYZE {sql.replace(':c13', str(args.c13_max))};")
                for (line,) in conn.execute(text("EXPLAIN ANALYZE " + sql), {"c13": args.c13_max}):
                    print("  " + line)
                print()


if __name__ == "__main__":
    main()
