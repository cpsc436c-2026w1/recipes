"""Lakehouse first, end to end. From the recipe folder:

    uv run python scripts/run_lakehouse_first.py                      # offline
    PREFIX=recipe-yourname uv run python scripts/run_lakehouse_first.py --target aws
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in (HERE.parent, HERE.parent / "src"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from skeleton.cli import load, parser  # noqa: E402
from skeleton.config import account_id, names, session  # noqa: E402
from skeleton.events import iso  # noqa: E402
from skeleton.lake_local import LOCAL_ROOT, now  # noqa: E402
from skeleton.number import window  # noqa: E402
from skeleton.page import write_page  # noqa: E402

import lakehouse  # noqa: E402


def main():
    args = parser("Updates -> Kinesis -> Firehose -> S3 (Parquet) -> Athena -> one number").parse_args()
    events, as_of = load(args)
    start, end = window(as_of)
    print(f"1. {len(events)} updates to send (keys: {len({e['entity_id'] for e in events})})")
    if args.target == "local":
        root = LOCAL_ROOT / "lakehouse"
        n = lakehouse.run_local(events, root, start, end, arrived=now())
        files = sorted(root.glob("updates/dt=*/*.parquet"))
        print(f"2. stream and buffer: {len(files)} Parquet files under {root}/updates/")
        print(f"3. DuckDB over the files (stands in for Athena), window {iso(start)} to {iso(end)}")
    else:
        sess = session()
        acct = account_id(sess)
        n_ = names(account=acct)
        out = lakehouse.setup(sess, n_, acct)
        print(f"2. stream {out['stream_arn']}, Firehose {n_['firehose']}, bucket {n_['bucket']}")
        sent = lakehouse.send(sess.client("kinesis"), n_["stream"], events)
        print(f"3. sent {sent} records; waiting for Firehose to write Parquet (about a minute)")
        keys = lakehouse.wait_for_lake(sess.client("s3"), n_["bucket"])
        print(f"4. {len(keys)} Parquet files under s3://{n_['bucket']}/updates/")
        n, scanned = lakehouse.number_aws(sess, n_, start, end)
        print(f"5. Athena, window {iso(start)} to {iso(end)}: Data scanned {scanned} bytes")
    page = write_page(n, "lakehouse-first", "the lake (Athena)" if args.target == "aws" else "the local lake (DuckDB)")
    print(f"updates in the last hour: {n}   (page for users: {page})")


if __name__ == "__main__":
    main()
