from __future__ import annotations

import argparse
import json

from . import engine
from .db import connect, init
from .seed import seed as seed_demo


def _conn():
    conn = connect()
    init(conn)
    return conn


def cmd_seed(args):
    conn = _conn()
    print(json.dumps(seed_demo(conn), indent=2))
    print(json.dumps(engine.run_all(conn)["overcharge"], indent=2))


def cmd_audit(args):
    conn = _conn()
    result = engine.run_all(conn)
    print(f"audits: {result['audits']}  overcharge found: ${result['overcharge']:,.2f}")
    for r in sorted(result["results"], key=lambda x: -x["overcharge"])[:10]:
        print(f"  {r['tenant']:<20} {r['year']}  billed ${r['billed']:>10,.2f}  expected ${r['expected']:>10,.2f}  over ${r['overcharge']:>9,.2f}")


def cmd_serve(args):
    import uvicorn

    uvicorn.run("overbill.api:app", host=args.host, port=args.port)


def main(argv=None):
    p = argparse.ArgumentParser(prog="overbill")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("seed"); s.set_defaults(func=cmd_seed)
    s = sub.add_parser("audit"); s.set_defaults(func=cmd_audit)
    s = sub.add_parser("serve"); s.add_argument("--host", default="127.0.0.1"); s.add_argument("--port", type=int, default=8000); s.set_defaults(func=cmd_serve)
    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
