"""Opening the app: by the user, by Windows at sign-in, and while it already runs (docs/review-reminder.md F5-F8)."""

import subprocess
import sys
import threading

from realtime_subtitles.app import gui, main
from realtime_subtitles.app.one_copy import OneCopy
from realtime_subtitles.infra.told import FILE, Told
from tests.app.test_controller import app, settle, shown_item  # noqa: F401 (a fixture)

ANOTHER = "import sys; from realtime_subtitles.app.one_copy import OneCopy; c = OneCopy(sys.argv[1]); print(c.first); c.tell()"


def test_a_copy_opened_later_finds_the_first_and_each_one_tells_it():
    from realtime_subtitles.app import one_copy

    first, told = OneCopy(), threading.Semaphore(0)
    first.listen(told.release)
    for _ in range(2):
        later = subprocess.run([sys.executable, "-c", ANOTHER, one_copy.NAME], capture_output=True, text=True, timeout=30)
        assert later.stdout.strip() == "False"
        assert told.acquire(timeout=5)
    first.close()
    assert not told.acquire(timeout=0.1)  # closing asks for nothing
    after = OneCopy()
    assert after.first
    after.close()


def test_opened_a_second_time_the_app_starts_nothing_and_asks_the_first_to_show_itself(monkeypatch):
    opened, told = [], threading.Semaphore(0)
    monkeypatch.setattr(gui, "run_app", lambda **how: opened.append(how) or 0)
    first = OneCopy()
    first.listen(told.release)
    assert main.main([]) == 0 and opened == [] and told.acquire(timeout=5)
    assert main.main(["--with-windows"]) == 0 and opened == [] and not told.acquire(timeout=0.2)  # nobody asked to see it
    first.close()
    assert main.main(["--with-windows"]) == 0 and opened[0]["by_windows"] is True
    assert main.main([]) == 0 and opened[1]["by_windows"] is False


def test_restart_now_finds_the_name_free(monkeypatch):
    free = []

    def restarted(command, **options):
        copy = OneCopy()
        free.append(copy.first)
        copy.close()

    monkeypatch.setattr(gui, "run_app", lambda **how: gui.RESTART)
    monkeypatch.setattr(main.subprocess, "Popen", restarted)
    assert main.main([]) == 0 and free == [True]


def test_started_by_windows_only_the_tray_shows_and_no_session_starts(app, qapp):
    app.settings["session"]["start_at_launch"] = True
    app.launch(by_windows=True)
    settle(app, qapp)
    assert app.tray.icon.isVisible() and not app.window.isVisible() and not shown_item(app).isChecked()
    assert not app.running and app.sessions.log == []
    app.opened_again()
    assert app.window.isVisible() and shown_item(app).isChecked() and app.sessions.log == []
    app.tray.icon.hide()


def test_opened_again_while_it_quits_the_app_opens_once_it_has_finished(app, qapp):
    app.quit()
    app.opened_again()
    settle(app, qapp)
    assert app.restarting and not app.window.isVisible()


def test_hide_hides_the_window_and_a_session_goes_on(app, qapp):
    app.window.show()
    app.start()
    settle(app, qapp)
    app.window.hide_button.click()
    assert not app.window.isVisible() and not shown_item(app).isChecked()
    assert app.running and app.sessions.log == [("start", 1)]
    app.hotkeys.pressed.emit("show_hide_window")
    assert app.window.isVisible()


def test_what_the_app_told_is_remembered_and_a_damaged_file_only_means_once_more(tmp_path):
    from datetime import date

    told = Told(tmp_path)
    assert told.card_day() is None and told.explain_hide() and not told.explain_hide()
    told.set_card_day(date(2026, 12, 31))
    again = Told(tmp_path)
    assert again.card_day() == date(2026, 12, 31) and not again.explain_hide()
    for damaged in ("{", "[]", '{"last_card_day": 5}'):
        (tmp_path / FILE).write_text(damaged, encoding="utf-8")
        assert Told(tmp_path).card_day() is None


def test_the_built_app_finds_an_open_copy_before_it_loads_the_rest():
    """packaging/launch.py's first step: asked by the user, by Windows, and for a command."""
    from realtime_subtitles.app.one_copy import WITH_WINDOWS, shown_by_the_open_copy
    from realtime_subtitles.infra.windows_startup import FLAG

    assert FLAG == WITH_WINDOWS and not shown_by_the_open_copy([])
    first, told = OneCopy(), threading.Semaphore(0)
    first.listen(told.release)
    assert not shown_by_the_open_copy(["--read-picture", "a.png"]) and not told.acquire(timeout=0.2)
    assert shown_by_the_open_copy([FLAG]) and not told.acquire(timeout=0.2)
    assert shown_by_the_open_copy([]) and told.acquire(timeout=5)
    first.close()
    light = "import sys, realtime_subtitles.app.one_copy; print('numpy' in sys.modules or 'PySide6' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", light], capture_output=True, text=True, timeout=30).stdout.strip() == "False"
