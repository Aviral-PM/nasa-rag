import argparse
import json

from nasa.index import build
from nasa.search import Engine
from nasa.server import serve


def main():
    parser = argparse.ArgumentParser(
        description="Search NASA technical reports locally"
    )
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("index", help="Download verified assets and rebuild the index")
    query = subs.add_parser("ask", help="Return a page excerpt or abstain")
    query.add_argument("question")
    query.add_argument("--json", action="store_true")
    server = subs.add_parser("serve", help="Open the local HTTP service")
    server.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.command == "index":
            return build()
        engine = Engine()
        if args.command == "serve":
            return serve(engine, args.port)
        result = engine.ask(args.question)
        cite = result["citation"]
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        elif cite:
            print(result["answer"])
            print(engine.docs[cite["report"]]["title"], "· PDF page", cite["page"])
            print(cite["url"])
        else:
            print("I couldn't find enough evidence in these reports to answer.")
    except FileNotFoundError as exc:
        parser.error(f"Missing {exc.filename}. Run python -m nasa index.")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
