import sys

if __name__ == "__main__":
    if "--lessons-mcp" in sys.argv[1:]:
        # MCP-Server der Lessons-Bibliothek (startet PAGER selbst für den Agenten, ohne Fenster)
        from pager.lessons.mcp_server import main as lessons_mcp

        raise SystemExit(lessons_mcp())
    from pager.app import main

    raise SystemExit(main())
