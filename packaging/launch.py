"""PyInstaller entry point: the app's command line (packaging-and-release.md PK1).

Opened while it already runs, the app says so to the open copy before it loads
anything heavy, so its window shows at once (docs/review-reminder.md F6).
"""

import sys

from realtime_subtitles.app.one_copy import shown_by_the_open_copy

if shown_by_the_open_copy(sys.argv[1:]):
    raise SystemExit(0)

from realtime_subtitles.app.main import main  # noqa: E402 -- only now: it takes seconds

raise SystemExit(main())
