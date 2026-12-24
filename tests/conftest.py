"""Keep every test away from the real home and app-data folders.

Also the suite's own options (see AGENTS.md "Development and Tests"):

* ``--find-slow`` lists tests that took longer than ``--slow-threshold``
  seconds (setup + call + teardown) but are not marked ``slow``. Use it on one
  core so timings are not inflated by the other workers:
  ``python -m pytest -n0 -m "not slow" --find-slow``.
* ``--shuffle=SEED`` runs the tests in a seeded random order (``--shuffle=reverse``
  reverses it) to catch tests that depend on order.
* ``-n auto`` (from pyproject addopts) is sized by ``pytest_xdist_auto_num_workers``
  below: one file or single tests run in-process, the whole suite on every core.
"""

import os
import random
from pathlib import Path

import pytest

from src.persistence.paths import DATA_DIR_ENV

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

SLOW_THRESHOLD_SECONDS = 0.3


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("cfb suite")
    group.addoption("--find-slow", action="store_true",
                    help="list tests over --slow-threshold seconds that are not marked slow")
    group.addoption("--slow-threshold", type=float, default=SLOW_THRESHOLD_SECONDS,
                    help="seconds for --find-slow (default %(default)s)")
    group.addoption("--shuffle", default=None,
                    help="run tests in a seeded random order (an int seed, or 'reverse')")


def pytest_xdist_auto_num_workers(config: pytest.Config) -> int | None:
    """Size ``-n auto`` (from addopts) to what was asked for.

    Starting a worker costs about 2-3 s, so a run naming one file or single tests
    stays in-process, a few files get one worker each, and the whole suite (no
    paths, or a folder) gets one worker per core. ``-n 8`` forces workers.
    """
    paths = {arg.split("::")[0] for arg in config.args}
    if not paths or any(Path(path).is_dir() for path in paths):
        return None  # xdist's own default: one worker per core
    if len(paths) == 1:
        return 0
    return min(len(paths), os.cpu_count() or 1)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    shuffle = config.getoption("--shuffle")
    if shuffle is None:
        return
    if shuffle == "reverse":
        items.reverse()
    else:
        random.Random(int(shuffle)).shuffle(items)


_durations: dict[str, float] = {}
_slow_marked: dict[str, bool] = {}


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    _durations[report.nodeid] = _durations.get(report.nodeid, 0.0) + report.duration
    if report.when == "call" or report.nodeid not in _slow_marked:
        _slow_marked[report.nodeid] = "slow" in report.keywords


def pytest_terminal_summary(terminalreporter, exitstatus, config: pytest.Config) -> None:
    if not config.getoption("--find-slow"):
        return
    threshold = config.getoption("--slow-threshold")
    unmarked = sorted(
        ((seconds, nodeid) for nodeid, seconds in _durations.items()
         if seconds > threshold and not _slow_marked.get(nodeid, False)),
        reverse=True,
    )
    terminalreporter.section(f"tests over {threshold:g}s not marked slow")
    if not unmarked:
        terminalreporter.write_line("none")
    for seconds, nodeid in unmarked:
        terminalreporter.write_line(f"{seconds:7.2f}s  {nodeid}")


@pytest.fixture(autouse=True)
def isolated_data_folders(tmp_path_factory: pytest.TempPathFactory,
                          monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the data folder, home, and OS app-data variables at temp folders."""
    root = tmp_path_factory.mktemp("isolated-home")
    data_dir = root / "app-data"
    monkeypatch.setenv(DATA_DIR_ENV, str(data_dir))
    monkeypatch.setenv("HOME", str(root / "home"))
    monkeypatch.setenv("USERPROFILE", str(root / "home"))
    monkeypatch.setenv("APPDATA", str(root / "appdata"))
    monkeypatch.setenv("XDG_DATA_HOME", str(root / "xdg"))
    return data_dir


@pytest.fixture(autouse=True)
def no_leftover_uniform():
    """The user's jersey colors are a drawing setting of the running desktop: start each
    test without the last one's."""
    from src.ui.team_colors import use_team_color

    use_team_color(None)


@pytest.fixture
def tips_seen(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start desktops with every one-time tip already seen.

    For tests that drive Esc: a visible tip takes Esc before the pause menu does
    (see test_first_time_help.py). Clicks never need this; tips don't block them.
    """
    from src.ui import application, football_tips

    class SeenTips(football_tips.TipState):
        def __init__(self, seen=(), on_seen=lambda _tip_id: None) -> None:
            super().__init__(football_tips.TIP_IDS, on_seen)

    monkeypatch.setattr(application, "TipState", SeenTips)


@pytest.fixture(autouse=True, scope="session")
def fresh_kit_fonts():
    """Drop cached kit fonts whenever pygame quits, as ``DesktopApplication.run`` does.

    Some tests call ``pygame.quit()`` themselves; a font cached before that is dead
    afterwards, and the next screen drawn with kit fonts would fail on it. Clearing
    only then (not after every test) keeps fonts loaded across tests in a worker.
    """
    import pygame

    from src.ui.football_ui_kit import match_font, plain_font

    def clearing(quit_function):
        def quit_and_clear() -> None:
            quit_function()
            match_font.cache_clear()
            plain_font.cache_clear()
        return quit_and_clear

    real_quit, real_font_quit = pygame.quit, pygame.font.quit
    pygame.quit, pygame.font.quit = clearing(real_quit), clearing(real_font_quit)
    yield
    pygame.quit, pygame.font.quit = real_quit, real_font_quit


@pytest.fixture(autouse=True)
def fonts_ready():
    """Start every test with pygame's font module initialized.

    A test that calls ``pygame.quit()`` leaves it uninitialized, so a later test
    that draws text without initializing pygame itself failed only in some orders
    (found with ``--shuffle``).
    """
    import pygame

    if not pygame.font.get_init():
        pygame.font.init()


@pytest.fixture
def player_perks_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Player perks as they will be from plan step 25 (``football_pauses``)."""
    monkeypatch.setattr("src.engine.football_pauses.PLAYER_PERKS_ON", True)


@pytest.fixture
def coach_perks_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Head coach perks as they will be from plan step 26 (``football_pauses``)."""
    monkeypatch.setattr("src.engine.football_pauses.HEAD_COACH_PERKS_ON", True)
