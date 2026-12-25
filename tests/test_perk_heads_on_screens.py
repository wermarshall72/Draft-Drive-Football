"""Every screen draws my players with their own perk's head, and only Transfers in helmets
(plan step 30). The pictures themselves are tested in tests/test_player_art.py."""

from __future__ import annotations

from dataclasses import replace

import pygame
import pytest

from src.engine.football import FootballPerkActivation
from src.engine.football_appearance import POSITION_ART, FootballPlayerAppearance
from src.engine.football_enums import FootballPosition, FootballTeamSide, FootballTransferTier
from src.engine.football_player_catalog import PLAYER_PERKS, FootballPlayerPerk
from src.ui import player_art
from src.ui.collection_items import all_items
from src.ui.collection_pictures import CollectionArt
from src.ui.football_ai_team_colors import NEUTRAL_OPPONENT
from src.ui.football_lead_scene import team_looks
from src.ui.football_match_badges import _badge
from src.ui.football_result import ResultVariant
from src.ui.player_art import Headwear, worn_by
from src.ui.style import SKIN_TONES
from src.ui.theme import Theme
from tests.test_champion_screen import _draw as _draw_champion
from tests.test_football_desktop import _hire_staff, _new_desktop, _start_run, _surface
from tests.test_football_result_screen import _variants, finished  # noqa: F401  (fixture)
from tests.test_football_shop_screens import _activate, _draw, _key, _shop_desktop

P = FootballPosition
OFFENSE_PERKS = [kind for kind, perk in PLAYER_PERKS.items() if perk.offense]
DEFENSE_PERKS = [kind for kind, perk in PLAYER_PERKS.items() if not perk.offense]


@pytest.fixture
def drawn(monkeypatch) -> list[tuple[str, Headwear]]:
    """Every player picture asked for: (sprite, what he wears)."""
    seen: list[tuple[str, Headwear]] = []
    whole, head = player_art._draft_player, player_art._player_head
    monkeypatch.setattr(player_art, "_draft_player", lambda *args: seen.append(args[3:5]) or whole(*args))
    monkeypatch.setattr(player_art, "_player_head", lambda *args: seen.append((args[3], args[5])) or head(*args))
    return seen


def _roster(players, shift: int, transfers: bool):
    """Eight players with other perks, and maybe a Rare QB and a Very Rare D-line."""
    new = {}
    for index, (position, player) in enumerate(players.items()):
        kinds = OFFENSE_PERKS if index < 4 else DEFENSE_PERKS
        first, second = kinds[(index + shift) % 10], kinds[(index + shift + 1) % 10]
        new[position] = replace(player, perks=(first,), transfer=None)
        if transfers and position is P.QB:
            new[position] = replace(player, perks=(first,), transfer=FootballTransferTier.RARE)
        if transfers and position is P.D_LINE:
            new[position] = replace(player, perks=(first, second), transfer=FootballTransferTier.VERY_RARE)
    return new


def _set_roster(desktop, shift: int, transfers: bool):
    screen = desktop.run_screen
    shop = screen.state.shop
    players = _roster(shop.roster.players, shift, transfers)
    screen.state = replace(screen.state, shop=replace(shop, roster=replace(shop.roster, players=players)))
    return {POSITION_ART[position]: worn_by(player) for position, player in players.items()}


def test_the_draft_shows_each_candidates_perk(tmp_path, drawn) -> None:
    desktop = _new_desktop(tmp_path)
    _start_run(desktop)
    _hire_staff(desktop)
    for _pick in range(8):
        drawn.clear()
        desktop.router.draw(_surface())
        offers = desktop.run_screen.state.team_builder.current_offer
        assert [wear for _key, wear in drawn] == [Headwear(offer.player.perks[0]) for offer in offers]
        _activate(desktop, f"DRAFT {offers[0].position.value}")


@pytest.mark.slow
def test_the_shop_popup_and_depth_chart_follow_the_roster_at_once(tmp_path, drawn) -> None:
    desktop = _shop_desktop(tmp_path)
    for shift, transfers in ((0, False), (3, False), (5, True)):  # changed under an open screen
        wanted = _set_roster(desktop, shift, transfers)
        drawn.clear()
        _draw(desktop)
        tiles = drawn[-8:]
        assert dict(tiles) == wanted
        for position in (P.QB, P.D_LINE, P.SAFETIES):
            desktop.run_screen._shop_view().open_player_popup(position)
            drawn.clear()
            _draw(desktop)
            assert drawn[-1] == (POSITION_ART[position], wanted[POSITION_ART[position]])
            _key(desktop, pygame.K_ESCAPE)
    _activate(desktop, "DEPTH CHART")
    assert desktop.run_screen.shop_review.mode == "depth"
    for shift, transfers in ((1, False), (2, True)):
        wanted = _set_roster(desktop, shift, transfers)
        drawn.clear()
        _draw(desktop)
        assert dict(drawn) == wanted


def test_match_cards_plates_and_badges_follow_the_roster(tmp_path, drawn) -> None:
    """The hand, piles, popups, Playbook, and callouts all draw ``team_looks``."""
    state = _shop_desktop(tmp_path).run_screen.state
    for shift, transfers in ((0, False), (4, True)):
        players = _roster(state.shop.roster.players, shift, transfers)
        looks = team_looks(players, state.player_appearances)
        assert {position: look.wear for position, look in looks.items()} == {
            position: worn_by(player) for position, player in players.items()}

        class Match:  # all a badge reads
            team_a = team_b = type("Team", (), {"players": players})

        for position, player in players.items():
            drawn.clear()
            fired = FootballPerkActivation(player.perks[0], FootballTeamSide.TEAM_A, position, 2.0)
            _badge(fired, Match, state.player_appearances, NEUTRAL_OPPONENT)
            assert drawn[0] == (POSITION_ART[position], worn_by(player))


def test_the_collection_shows_each_perk_with_its_own_head(drawn) -> None:
    pygame.font.init()
    art = CollectionArt(Theme.from_profile(None))
    items = [item for item in all_items() if isinstance(item.subject, FootballPlayerPerk)]
    assert len(items) == 20
    for index, item in enumerate(items):
        drawn.clear()
        art.large(pygame.Surface((400, 300)), pygame.Rect(0, 0, 400, 300), item, index)
        assert [wear for _key, wear in drawn] == [Headwear(item.subject.kind)]


def test_the_champion_screen_shows_the_eight_players(finished, drawn) -> None:  # noqa: F811
    state = _variants(finished)[ResultVariant.CHAMPION]
    players = state.match.team_a.players
    looks = {position: FootballPlayerAppearance(POSITION_ART[position], SKIN_TONES[0], (1, 2, 3), (200, 200, 200))
             for position in players}
    _draw_champion(replace(state, player_appearances=looks))
    assert dict(drawn) == {POSITION_ART[position]: worn_by(player) for position, player in players.items()}
    assert len(drawn) == 8
