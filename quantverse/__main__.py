"""Developer commands: load data, measure the services, run the API."""
import argparse
import getpass
import logging

import uvicorn


def load(sources: list[str], sample: bool = False) -> None:
    from . import ingest
    from .ai import retrieval
    from .ingest import filings, macro, options, prices, results
    loaders = {"prices": prices.load, "options": options.load, "macro": macro.load, "filings": filings.load,
               "results": results.load,
               "embeddings": retrieval.embed_missing}
    ingest.prepare()
    if sample:
        from .ingest import sample as shipped
        ingest.tracked("sample", shipped.load)
        return
    failed = []
    for name in sources or list(loaders):
        try:
            ingest.tracked(name, loaders[name])
        except Exception as e:  # keep loading the other sources, then report
            logging.error("%s failed: %s", name, e)
            failed.append(name)
    if failed:
        raise SystemExit(f"Not loaded: {', '.join(failed)}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(prog="quantverse", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("load", help="load all sources, or the named ones")
    p.add_argument("sources", nargs="*", choices=["prices", "options", "macro", "filings", "results", "embeddings", []])
    p.add_argument("--sample", action="store_true", help="load only the small sample that ships with the repo")
    p = commands.add_parser("evaluate", help="measure the services against history")
    p.add_argument("services", nargs="*", choices=["options", "moves", "gaps", "risk", "volatility", "search", []])
    p = commands.add_parser("worker", help="refresh the data after each session and write the brief")
    p.add_argument("--once", action="store_true", help="work through what is due, then stop")
    p = commands.add_parser("password", help="set a new password for an account, and sign it out everywhere")
    p.add_argument("email")
    p = commands.add_parser("serve", help="run the API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.command == "load":
        load(args.sources, args.sample)
    elif args.command == "evaluate":
        from .evaluate import run
        run(args.services)
    elif args.command == "worker":
        from . import worker
        worker.run(once=args.once)
    elif args.command == "password":
        from . import accounts
        try:
            accounts.reset(args.email, getpass.getpass("New password: "))
        except accounts.Refused as e:
            raise SystemExit(e.reason) from None
        print("Password changed.")
    else:
        uvicorn.run("quantverse.api.app:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
