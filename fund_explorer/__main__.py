from fund_explorer.app import create_app


def main() -> None:
    # Warm EDGAR reference cache at startup (one download, then local)
    from fund_explorer.edgar import _reference

    print("Loading SEC fund reference data…")
    _reference()
    print("Ready.")

    app = create_app()
    app.run(debug=True, use_reloader=False)


if __name__ == "__main__":
    main()
