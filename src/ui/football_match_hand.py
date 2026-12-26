"""Both human hands as labeled card groups, plus the active-scheme slot."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import pygame

from src.ui import pixel
from src.ui.style import (
    HAND_CARD_GAP,
    HAND_GROUP_GAP,
    MATCH_CANVAS,
    MATCH_DIM,
    MATCH_FOCUS,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL,
    MATCH_PANEL_EDGE,
    MATCH_PANEL_HIGH,
    MATCH_TEXT,
    RADIUS_4,
    RADIUS_5,
    STROKE_2,
    TEXT_10,
    TEXT_12,
    TEXT_13,
    TEXT_16,
    TEXT_9,
    STROKE_1,
)
from src.ui import frame_clock
from src.engine.football import FootballCardCopy, FootballMatchState
from src.engine.football_coaches import FootballCoachKind
from src.engine.football_head_coaches import head_coaches, near_own_goal, offense_coach_yards, secret_coach_yards
from src.engine.football_enums import (
    FALLBACK_CALL,
    FALLBACK_PLAY,
    DefensiveSchemeAction,
    FootballAwaitedAction,
    FootballBonusCardAction,
    FootballMatchStatus,
    FootballPlayerPerkKind,
    FootballTeamSide,
    RUN_FAMILIES,
)
from src.engine.football_run_state import FootballGameControllerState, FootballHumanDecision
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
)
from src.engine.football_bonus_cards import bonus_card_required
from src.engine.football_card_effects import play_clock_seconds, snap_situation
from src.engine.football_card_upgrades import active_call_copy
from src.engine.football_estimates import (
    calculate_blind_play_estimate,
    calculate_standardized_play_estimate,
    open_big_play_chance,
)
from src.ui.football_card_boxes import CardBox, card_boxes, coach_lines, perk_lines
from src.ui.football_card_faces import (
    bonus_face,
    card_definition,
    card_edge,
    card_rarity,
    draw_card_face,
    play_face,
    scheme_face,
    title_letters,
)
from src.ui.football_card_variants import card_variants
from src.ui.football_card_tags import card_title, play_tag, scheme_tag
from src.ui.football_coach_upgrade_details import call_big_plays, match_call_lines, match_play_lines
from src.ui.football_lead_scene import Looks
from src.ui.football_match_energy import human_energy, refill_flash_start, tooltip_energy_line
from src.ui.football_match_events import whole_yards
from src.ui.football_match_interaction import MatchInteraction
from src.ui.football_rival_coaches import reason_boxes
from src.ui.football_ui_kit import blit_text, fit_wrapped, fitting_font, match_font, plain_font
from src.ui.motion import CardMotion, TitleWaves
from src.ui.text import wrap_text_lines
from src.ui.widgets import Button

GROUP_LABEL_HEIGHT = 20
CARD_TOP_GAP = 4  # between the label row and the cards
RAISE = 3 * pixel.DOT  # a hovered or focused card rises this far
MAX_CARD_WIDTH = 116
MIN_CARD_WIDTH = 72
OFFENSE = "offense"
DEFENSE = "defense"
# The fallback plays the engine's fallback card, drawn from its definition; it never enters a deck.
FALLBACK_DISPLAY_ID = "basic-fallback-display"
# The tooltip's last line: the rival's defense call is secret, so previews
# average over every call the rival owns.
SECRET_DEFENSE_LINE = "Rival call: secret"


@dataclass(frozen=True)
class CardPreview:
    yards: str
    clock: str
    live: bool
    # Compact tooltip lines: expected yards, miss/fumble chance, clock, energy,
    # secret call.
    tooltip: tuple[str, ...] = ()
    # The lead's perks that would work on it as things stand: its title is gold.
    perks_on: frozenset[FootballPlayerPerkKind] = frozenset()


def _percent(probability: float) -> str:
    """'30%', '2%', or '0.5%' for small chances that would otherwise round to zero."""
    value = probability * 100
    if value >= 9.5 or value == 0:
        return f"{value:.0f}%"
    return f"{value:.1f}".rstrip("0").rstrip(".") + "%"


def preview_is_live(match: FootballMatchState) -> bool:
    """A live estimate exists while the human has the ball (or a two-point try) and
    the rival has set its (secret) defense call."""
    if match.current_drive_defensive_scheme is None or match.status.value == "completed":
        return False
    if match.conversion_team is not None:
        return match.conversion_team is FootballTeamSide.TEAM_A
    return match.possession is FootballTeamSide.TEAM_A


def tooltip_lines(
    match: FootballMatchState, estimate, seconds: int | None, energy_line: str | None = None,
    big_play: float | None = None,
) -> tuple[str, ...]:
    """One short line each: expected yards, miss or fumble chance, the chance
    of a big play if the rival leaves the card open (not on a try), clock, then the lead's energy when they have lost any, then the secret call.

    ``estimate`` is the blind estimate: it never says whether the rival's call
    stops the card.
    """
    fumble = estimate.family in RUN_FAMILIES
    risk = (
        f"~{_percent(estimate.turnover_probability)} fumble" if fumble
        else f"~{_percent(estimate.incomplete_probability)} incomplete"
    )
    if seconds is not None:
        clock = f"{seconds}s clock"
    elif match.period >= 3:
        clock = "No clock in overtime"
    else:
        clock = "No clock on a 2-pt try"
    lines = (f"~{whole_yards(estimate.expected_yards)} yds expected", risk)
    if big_play is not None:
        lines += (f"{_percent(big_play)} big play if open",)
    lines += (clock,)
    if energy_line:
        lines += (energy_line,)
    return lines + (SECRET_DEFENSE_LINE,)


@dataclass(frozen=True)
class GroupLayout:
    name: str
    area: pygame.Rect
    card_rects: tuple[pygame.Rect, ...]
    first_visible: int
    active_slot: pygame.Rect | None
    max_scroll: int
    fallback_slot: pygame.Rect | None = None


def active_group(
    state: FootballGameControllerState, *, input_blocked: bool
) -> str | None:
    if input_blocked:
        return None
    decision = state.human_decision
    if decision in (FootballHumanDecision.OFFENSIVE_PLAY, FootballHumanDecision.CONVERSION):
        return OFFENSE
    if decision is FootballHumanDecision.DEFENSIVE_SCHEME:
        return DEFENSE
    return None


def layout_groups(
    rect: pygame.Rect,
    offense_count: int,
    defense_count: int,
    scroll: dict[str, int],
    *,
    offense_fallback: bool = False,
) -> tuple[GroupLayout, GroupLayout]:
    """Place both groups without overlap, shrinking cards and then scrolling.

    The defense group always ends in a fixed active-scheme slot. With
    ``offense_fallback`` the offense group ends in a fixed basic-run slot; fixed
    slots never scroll out of view.
    """
    offense_slots = max(0 if offense_fallback else 1, offense_count)
    defense_slots = max(1, defense_count)
    fixed = 1 + (1 if offense_fallback else 0)
    total_slots = offense_slots + defense_slots + fixed
    available = rect.width - HAND_GROUP_GAP - HAND_CARD_GAP * (total_slots - 2) - 6
    width = min(MAX_CARD_WIDTH, available // total_slots)
    card_top = rect.top + GROUP_LABEL_HEIGHT + CARD_TOP_GAP
    height = min(rect.bottom - card_top - 2, round(MAX_CARD_WIDTH * 1.84))
    if width >= MIN_CARD_WIDTH:
        visible_offense, visible_defense = offense_slots, defense_slots
    else:
        width = MIN_CARD_WIDTH
        fits = (rect.width - HAND_GROUP_GAP - 6 + HAND_CARD_GAP * 2) // (width + HAND_CARD_GAP) - fixed
        minimum_offense = 0 if offense_slots == 0 else 1
        scrollable = offense_slots + defense_slots
        visible_offense = max(minimum_offense, min(offense_slots, round(fits * offense_slots / scrollable)))
        visible_defense = max(1, min(defense_slots, fits - visible_offense))
        visible_offense = max(minimum_offense, min(offense_slots, fits - visible_defense))
    offense_cells = visible_offense + (1 if offense_fallback else 0)
    offense_width = offense_cells * width + HAND_CARD_GAP * (offense_cells - 1)
    defense_width = (visible_defense + 1) * width + HAND_CARD_GAP * visible_defense + 6
    used = offense_width + HAND_GROUP_GAP + defense_width
    left = rect.left + max(0, (rect.width - used) // 2)

    def build(name: str, x: int, count: int, visible: int, *, with_active: bool,
              with_fallback: bool) -> GroupLayout:
        max_scroll = max(0, count - visible)
        first = max(0, min(scroll.get(name, 0), max_scroll))
        rects = tuple(
            pygame.Rect(x + index * (width + HAND_CARD_GAP), card_top, width, height)
            for index in range(min(visible, max(count, 0)))
        )
        group_width = visible * width + HAND_CARD_GAP * (visible - 1)
        active = fallback = None
        if with_fallback:
            fallback = pygame.Rect(x + visible * (width + HAND_CARD_GAP), card_top, width, height)
            group_width = fallback.right - x
        if with_active:
            active = pygame.Rect(x + group_width + HAND_CARD_GAP + 6, card_top, width, height)
            group_width = active.right - x
        area = pygame.Rect(x, rect.top, group_width, rect.bottom - rect.top)
        return GroupLayout(name, area, rects, first, active, max_scroll, fallback)

    offense = build(OFFENSE, left, offense_count, visible_offense,
                    with_active=False, with_fallback=offense_fallback)
    defense = build(DEFENSE, left + offense_width + HAND_GROUP_GAP, defense_count, visible_defense,
                    with_active=True, with_fallback=False)
    return offense, defense


def needs_offense_fallback(state: FootballGameControllerState, *, input_blocked: bool) -> bool:
    """The engine allows the basic inside run when the hand holds no play card and
    no bonus card that could be played now (a bonus-only hand must play a bonus
    card first; Challenge and used copies do not count)."""
    match = state.match
    if input_blocked or match is None or state.human_decision is not FootballHumanDecision.OFFENSIVE_PLAY:
        return False
    deck = match.team_a_offense_deck
    return (
        deck is not None
        and not any(card.card_id in OFFENSIVE_PLAY_CATALOG for card in deck.hand)
        and not bonus_card_required(match, FootballTeamSide.TEAM_A)
    )


# Bars a bonus card gives back to the human's players flash green this long.
REFILL_FLASH_MS = 600


ACTIVE_SLOT_KEY = "active-call"


@dataclass(frozen=True)
class HoverCard:
    """A card on screen that opens hover boxes: hovered, or focused by its button."""

    key: str
    card: FootballCardCopy
    group: str
    rect: pygame.Rect
    button: int | None = None  # its button's index, when it can be chosen
    in_force: bool = False  # the active call slot
    fallback: bool = False


@dataclass
class HandView:
    """Stateless per frame apart from a small estimate cache and the refill flash."""

    _estimate_cache: dict | None = None
    # The refill flash: the bonus event it is for (None until the first frame, so
    # resuming a run never flashes), when it started, and each position's bars
    # before the refill.
    _flash_event: object = None
    _flash_started: int = 0
    _flash_from: dict | None = None
    looks: Looks | None = None  # the human's players, set by the match screen every frame
    _flash: dict | None = None  # this frame's position -> (bars before, strength)
    # Every card shown this frame (the active call slot included) as
    # ``HoverCard``s; the match screen opens a hovered or focused one's boxes.
    hover_cards: tuple["HoverCard", ...] = ()
    # The raised card's easing and the ripple across the hand to choose from.
    motion: CardMotion | None = None
    waves: TitleWaves | None = None  # the letters of its gold titles
    _energy: tuple[FootballMatchState, dict] | None = None  # the shown match's, worked out once

    def draw(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        state: FootballGameControllerState,
        display_match: FootballMatchState,
        interaction: MatchInteraction,
        *,
        input_blocked: bool,
        focus_index: int,
        hover_index: int | None,
        pressed_index: int | None,
        button_offset: int,
        choose_card: Callable[[str], None],
        choose_fallback: Callable[[bool], None],
        now: int | None = None,
        hover_point: tuple[int, int] | None = None,
        ripple: bool = False,
    ) -> list[Button]:
        match = state.match
        assert match is not None
        self._update_flash(display_match, frame_clock.now() if now is None else now)
        offense_deck = match.team_a_offense_deck
        defense_deck = match.team_a_defense_deck
        if offense_deck is None or defense_deck is None:
            raise RuntimeError("The controller did not provide the human's match decks.")
        active = active_group(state, input_blocked=input_blocked)
        hover_cards: list[HoverCard] = []
        offense_fallback = needs_offense_fallback(state, input_blocked=input_blocked)
        offense_layout, defense_layout = layout_groups(
            rect, len(offense_deck.hand), len(defense_deck.hand), interaction.group_scroll,
            offense_fallback=offense_fallback,
        )
        if active is not None and self._reveal_playable(
            state, match, active, offense_layout if active == OFFENSE else defense_layout,
            offense_deck if active == OFFENSE else defense_deck, interaction,
        ):
            offense_layout, defense_layout = layout_groups(
                rect, len(offense_deck.hand), len(defense_deck.hand), interaction.group_scroll,
                offense_fallback=offense_fallback,
            )
        interaction.group_areas = {OFFENSE: offense_layout.area, DEFENSE: defense_layout.area}
        interaction.group_max_scroll = {
            OFFENSE: offense_layout.max_scroll, DEFENSE: defense_layout.max_scroll,
        }
        for layout in (offense_layout, defense_layout):
            interaction.group_scroll[layout.name] = layout.first_visible
        interaction.card_rects = {}
        buttons: list[Button] = []
        dragged_face: tuple[FootballCardCopy, str] | None = None
        if self.motion is not None:
            self.motion.begin(waves=ripple and active is not None and interaction.dragging_card_id is None)

        if self.waves is not None:
            choosing = ripple and active == OFFENSE and not interaction.dragging
            self.waves.begin((len(match.match_events), state.human_decision) if choosing else None)

        for layout, deck in ((offense_layout, offense_deck), (defense_layout, defense_deck)):
            is_active = layout.name == active
            self._draw_group_label(surface, layout, len(deck.hand), is_active)
            visible = deck.hand[layout.first_visible:layout.first_visible + len(layout.card_rects)]
            if not deck.hand and layout.card_rects == () and layout.fallback_slot is None:
                slot = pygame.Rect(layout.area.left, rect.top + GROUP_LABEL_HEIGHT + CARD_TOP_GAP,
                                   (layout.active_slot.left - layout.area.left - HAND_CARD_GAP - 6)
                                   if layout.active_slot else layout.area.width,
                                   rect.bottom - rect.top - GROUP_LABEL_HEIGHT - CARD_TOP_GAP - 2)
                slot.height = min(slot.height, round(MAX_CARD_WIDTH * 1.84))
                fallback = is_active and state.human_decision in (
                    FootballHumanDecision.OFFENSIVE_PLAY, FootballHumanDecision.DEFENSIVE_SCHEME,
                )
                if fallback:
                    index = button_offset + len(buttons)
                    label = "FALLBACK / INSIDE RUN" if layout.name == OFFENSE else "FALLBACK / INSIDE RUN DEFENSE"
                    button = Button(
                        label,
                        lambda offensive=layout.name == OFFENSE: choose_fallback(offensive),
                        slot,
                        variant="hand-fallback",
                    )
                    buttons.append(button)
                    self._draw_fallback(
                        surface, slot, layout.name, display_match,
                        focused=focus_index == index, hovered=hover_index == index,
                        pressed=pressed_index == index,
                    )
                else:
                    self._draw_empty(surface, slot, "EMPTY HAND", "DRAWS NEXT SNAP", focused=False)
            for card, card_rect in zip(visible, layout.card_rects):
                selectable, enabled, reason = self._card_rules(
                    card, layout.name, is_active, state, match
                )
                index = button_offset + len(buttons)
                focused = selectable and focus_index == index
                hovered = selectable and hover_index == index
                pressed = selectable and pressed_index == index
                being_dragged = interaction.dragging_card_id == card.copy_id and interaction.dragging
                raised = (focused or hovered) and enabled and not pressed
                face_rect = card_rect.move(0, -RAISE if raised else 0)
                self._draw_card(
                    surface, self._place(card_rect, card.copy_id, raised) if is_active else face_rect,
                    card, layout.name, display_match,
                    selectable=selectable, enabled=enabled, reason=reason,
                    highlighted=(focused or hovered) and enabled, ghost=being_dragged,
                )
                if being_dragged:
                    dragged_face = (card, layout.name)
                hover_cards.append(HoverCard(card.copy_id, card, layout.name, face_rect,
                                             index if selectable else None))
                if selectable:
                    if enabled:
                        interaction.card_rects[card.copy_id] = card_rect
                    buttons.append(
                        Button(
                            self._card_name(card, layout.name).upper(),
                            lambda copy_id=card.copy_id: choose_card(copy_id),
                            card_rect,
                            enabled=enabled,
                            variant="hand-card",
                        )
                    )
            if layout.fallback_slot is not None:
                index = button_offset + len(buttons)
                hover_cards.append(HoverCard(
                    FALLBACK_DISPLAY_ID, FootballCardCopy(FALLBACK_DISPLAY_ID, FALLBACK_PLAY.value),
                    OFFENSE, layout.fallback_slot, index, fallback=True))
                buttons.append(
                    Button(
                        "FALLBACK / INSIDE RUN",
                        lambda: choose_fallback(True),
                        layout.fallback_slot,
                        variant="hand-fallback",
                    )
                )
                self._draw_fallback(
                    surface, layout.fallback_slot, OFFENSE, display_match,
                    focused=focus_index == index, hovered=hover_index == index,
                    pressed=pressed_index == index,
                )
            if layout.active_slot is not None:
                call = self._active_call(display_match)
                slot = HoverCard(ACTIVE_SLOT_KEY, call, DEFENSE, layout.active_slot, in_force=True) if call else None
                if slot is not None:
                    hover_cards.append(slot)
                self._draw_active_slot(
                    surface, layout.active_slot, display_match, call,
                    lit=slot is not None and hover_point is not None
                    and slot.rect.collidepoint(hover_point))
            if layout.max_scroll:
                buttons.extend(
                    self._scroll_buttons(surface, layout, interaction, button_offset + len(buttons),
                                         focus_index, hover_index)
                )

        if dragged_face is not None and interaction.pointer is not None:
            card, group = dragged_face
            sample = next(iter(offense_layout.card_rects or defense_layout.card_rects))
            ghost = sample.copy()
            ghost.center = interaction.pointer
            self._draw_card(surface, ghost, card, group, display_match, selectable=True,
                            enabled=True, reason=None, highlighted=True, ghost=False)
        self.hover_cards = tuple(hover_cards)
        if self.motion is not None:
            self.motion.end()
        if self.waves is not None:
            self.waves.end(self.motion)
        return buttons

    def _place(self, rect: pygame.Rect, key: str, raised: bool) -> pygame.Rect:
        """Where to draw a card of the hand to choose from: raised when it is the selected
        one, easing up and down, or on the ripple. Its click and hover areas stay put."""
        if self.motion is None:
            return rect.move(0, -RAISE if raised else 0)
        self.motion.add(key, rect)
        return rect.move(0, -self.motion.rise(key, raised))

    def _reveal_playable(
        self,
        state: FootballGameControllerState,
        match: FootballMatchState,
        group: str,
        layout: GroupLayout,
        deck,
        interaction: MatchInteraction,
    ) -> bool:
        """Once per decision, scroll so a playable card is in view if none is."""
        key = (len(match.match_events), state.human_decision, group)
        if interaction.auto_scroll_key == key:
            return False
        interaction.auto_scroll_key = key
        if not layout.max_scroll:
            return False
        enabled = [
            index for index, card in enumerate(deck.hand)
            if self._card_rules(card, group, True, state, match)[1]
        ]
        window = range(layout.first_visible, layout.first_visible + len(layout.card_rects))
        if not enabled or any(index in window for index in enabled):
            return False
        interaction.group_scroll[group] = min(enabled[0], layout.max_scroll)
        return True

    # -- rules -----------------------------------------------------------------

    def _update_flash(self, match: FootballMatchState, now: int) -> None:
        """Start the refill flash when the newest event is a bonus card that gave
        the human's players bars back; fade it out over ``REFILL_FLASH_MS``."""
        events = match.match_events
        last = events[-1] if events else None
        key = (len(events), id(last))
        if self._flash_event is None:
            self._flash_event = key  # the first frame (a resumed run) never flashes
        elif key != self._flash_event:
            self._flash_event = key
            before = refill_flash_start(match)
            if before:
                self._flash_from, self._flash_started = before, now
        elapsed = now - self._flash_started
        if self._flash_from and 0 <= elapsed < REFILL_FLASH_MS:
            frame_clock.keep_drawing()  # the flash fades frame by frame
            strength = 1.0 - elapsed / REFILL_FLASH_MS
            self._flash = {position: (bars, strength) for position, bars in self._flash_from.items()}
        else:
            self._flash_from, self._flash = None, None

    @staticmethod
    def _card_rules(
        card: FootballCardCopy,
        group: str,
        is_active: bool,
        state: FootballGameControllerState,
        match: FootballMatchState,
    ) -> tuple[bool, bool, str | None]:
        """(selectable, enabled, disabled reason) for one card."""
        if not is_active:
            return False, False, None
        if group == DEFENSE:
            return True, True, None
        bonus = BONUS_CARD_CATALOG.get(card.card_id)
        if state.human_decision is FootballHumanDecision.CONVERSION:
            if bonus is not None:
                return True, False, "NOT ON A 2-PT TRY"
            return True, True, None
        if bonus is None:
            return True, True, None
        if bonus.action is FootballBonusCardAction.CHALLENGE:
            if not state.challenge_available:
                return True, False, "AFTER YOUR NEXT PLAY"
            # The engine accepts only the first Challenge copy in hand.
            deck = match.team_a_offense_deck
            first = next(
                (c.copy_id for c in deck.hand if c.card_id == FootballBonusCardAction.CHALLENGE.value),
                None,
            ) if deck is not None else None
            if card.copy_id != first:
                return True, False, "ONE CHALLENGE PER PLAY"
            return True, True, None
        if bonus.action in (
            FootballBonusCardAction.DEFENSIVE_DRAW,
            FootballBonusCardAction.DEFENSIVE_DRAW_DISCARD,
        ) and not bonus_card_required(match, FootballTeamSide.TEAM_A):
            # Advice only: the engine accepts it (the extra draw is a no-op). When
            # the hand holds no play it may be the card that draws one.
            deck = match.team_a_defense_deck
            if deck is None or not (deck.draw_pile or deck.discard_pile):
                return True, False, "NO SCHEME TO DRAW"
        return True, True, None

    @staticmethod
    def _card_name(card: FootballCardCopy, group: str) -> str:
        """The card's name with its tag, on one line."""
        if card.card_id in BONUS_CARD_CATALOG:
            return BONUS_CARD_CATALOG[card.card_id].name
        catalog = OFFENSIVE_PLAY_CATALOG if group == OFFENSE else DEFENSIVE_SCHEME_CATALOG
        return card_title(catalog[card.card_id])

    def card_preview(
        self, match: FootballMatchState, card_id: str, copy: FootballCardCopy | None = None,
    ) -> "CardPreview":
        """Live expected yards and clock for an offensive card, or printed base values.
        ``copy`` is the human's own copy: its Power Upgrade and its own Grows count are
        in the estimate."""
        definition = OFFENSIVE_PLAY_CATALOG[card_id]
        if not preview_is_live(match):
            clock = "—" if match.period >= 3 else f"{definition.clock_seconds}s"  # no clock in OT
            base = calculate_standardized_play_estimate(definition.action).expected_yards
            return CardPreview(str(whole_yards(base)), clock, False)
        upgrades = copy.upgrades if copy is not None else ()
        key = (id(match), match.match_events[-1].sequence if match.match_events else 0, card_id,
               upgrades, copy.copy_id if copy is not None else None)
        if self._estimate_cache is None or len(self._estimate_cache) > 64:
            self._estimate_cache = {}
        cached = self._estimate_cache.get(key)
        # ``id`` values are reused after garbage collection, so the cached entry
        # keeps its match and is used only for that very object.
        if cached is None or cached[0] is not match:
            conversion = match.conversion_team is not None
            # The rival's call is secret: average over every call it owns.
            estimate = calculate_blind_play_estimate(
                match, definition.action, offense_side=FootballTeamSide.TEAM_A,
                is_conversion=conversion, offense_copy=copy,
            )
            # Two-point tries and overtime are untimed.
            untimed = conversion or match.period >= 3
            # The card's clock with coach upgrades, then its effect (two-minute: half).
            seconds = None if untimed else play_clock_seconds(
                definition.action, match.team_a_coach_upgrades,
                snap_situation(match, FootballTeamSide.TEAM_A),
            )
            cached = (match, CardPreview(
                f"{whole_yards(estimate.expected_yards)}",
                "—" if match.period >= 3 else f"{seconds or 0}s", True,
                tooltip=tooltip_lines(
                    match, estimate, seconds,
                    tooltip_energy_line(match, definition.lead),
                    None if conversion else open_big_play_chance(
                        match, definition.action, FootballTeamSide.TEAM_A, offense_copy=copy),
                ),
                # A blind estimate holds only the offense's own.
                perks_on=frozenset(activation.kind for activation in estimate.player_perks),
            ))
            self._estimate_cache[key] = cached
        return cached[1]

    # -- drawing ---------------------------------------------------------------

    @staticmethod
    def _draw_group_label(
        surface: pygame.Surface, layout: GroupLayout, count: int, active: bool
    ) -> None:
        """The mockup's label row: OFFENSE HAND (white when it is your call), the card
        count in a small box, and the yellow YOUR CALL tag."""
        title = "OFFENSE" if layout.name == OFFENSE else "DEFENSE"
        color = MATCH_TEXT if active else MATCH_MUTED
        reserved = 60 if layout.max_scroll else 0  # room for the scroll arrows
        tag_font = fitting_font("YOUR CALL", 10_000, TEXT_16)
        tag_width = tag_font.size("YOUR CALL")[0] + 12
        badge_width = 24
        tag_height = 24
        room = layout.area.width - reserved - 8 - badge_width - (tag_width + 8 if active else 0)
        text = f"{title} HAND"
        font = plain_font(TEXT_16)
        if font.size(text)[0] > room:
            text = title
            font = fitting_font(text, room, TEXT_16)
        y = layout.area.top + GROUP_LABEL_HEIGHT // 2
        label_box = pygame.Rect(layout.area.left, layout.area.top, layout.area.width - reserved,
                                GROUP_LABEL_HEIGHT)
        label_rect = blit_text(surface, font, text, color, label_box,
                               midleft=(layout.area.left + 2, y + 1))
        badge = pygame.Rect(0, 0, badge_width, tag_height)
        badge.midleft = (label_rect.right + 8, y)
        pygame.draw.rect(surface, MATCH_INK, badge)
        pygame.draw.rect(surface, MATCH_PANEL_HIGH if active else MATCH_PANEL, badge.inflate(-4, -4))
        count_font = fitting_font(str(count), badge.width - 4, TEXT_16)
        blit_text(surface, count_font, str(count), MATCH_TEXT if active else MATCH_MUTED,
                  badge.inflate(2, 2), center=(badge.centerx + 1, badge.centery + 1))
        if active:
            tag = pygame.Rect(0, 0, tag_width, tag_height)
            tag.midleft = (badge.right + 8, y)
            if tag.right <= layout.area.right - reserved:
                pygame.draw.rect(surface, MATCH_INK, tag)
                pygame.draw.rect(surface, MATCH_FOCUS, tag.inflate(-4, -4))
                blit_text(surface, tag_font, "YOUR CALL", MATCH_INK, tag,
                          center=(tag.centerx + 1, tag.centery + 1))

    def card_face(self, match: FootballMatchState, card: FootballCardCopy, group: str, *,
                  in_force: bool = False, fallback: bool = False):
        """The hand face of one of the human's cards: its lead's energy, a play's clock,
        and its variants as they stand on this snap. Expected yards are only in the hover
        box."""
        bonus = BONUS_CARD_CATALOG.get(card.card_id) if group == OFFENSE else None
        if bonus is not None:
            return bonus_face(bonus)
        if self._energy is None or self._energy[0] is not match:
            self._energy = (match, human_energy(match))  # the same for every card of a frame
        energy = self._energy[1]
        definition = card_definition(card.card_id, group == OFFENSE)
        shared = dict(
            bars={definition.lead: energy[definition.lead]},
            flash=self._flash,
            tag=None if fallback else self._tag(match, card, group, in_force),
            upgrades=() if fallback else card.upgrades,
            looks=self.looks,
            note="FALLBACK" if fallback else None,
            live=True,
        )
        if group == DEFENSE:
            return scheme_face(definition, **shared)
        preview = self.card_preview(match, card.card_id, None if fallback else card)
        return play_face(definition, clock=preview.clock.upper(), gold=bool(preview.perks_on), **shared)

    @staticmethod
    def _tag(match: FootballMatchState, card: FootballCardCopy, group: str, in_force: bool = False):
        definition = card_definition(card.card_id, group == OFFENSE)
        if group == OFFENSE:
            return play_tag(definition, match, card)
        return scheme_tag(definition, match, in_force=in_force)

    def hover_boxes(self, match: FootballMatchState, hover: HoverCard) -> tuple[CardBox, ...]:
        """The boxes for one of the human's cards. A play's has the live estimate while
        the human has the ball: the blind one, which ends by saying the rival's call is
        secret."""
        card, offense = hover.card, hover.group == OFFENSE
        definition = card_definition(card.card_id, offense)
        if card.card_id in BONUS_CARD_CATALOG and offense:
            return card_boxes(definition, rarity=card_rarity(card.card_id))
        preview = self.card_preview(match, card.card_id, None if hover.fallback else card) if offense else None
        tag = None if hover.fallback else self._tag(match, card, hover.group, hover.in_force)
        live_play = offense and preview.live and match.conversion_team is None
        boxes = card_boxes(definition, card_variants(tag, card.upgrades, live=True),
                          rarity=card_rarity(card.card_id), estimate=preview.tooltip if offense else (),
                          lead=match.team_a.players[definition.lead],
                          perks=perk_lines(match.team_a.players[definition.lead],
                                           preview.perks_on if live_play else None),
                          coach=coach_lines(definition, match.team_a,
                                            self._coach_on(match, definition, hover.in_force)
                                            if live_play or not offense else None),
                          staff=self._staff_lines(match, definition, offense, live_play),
                          big_plays=None if offense else call_big_plays(
                              match.team_a.players[definition.lead], match.team_a_coach_upgrades))
        return (*boxes, *reason_boxes(match)) if offense else boxes

    @staticmethod
    def _staff_lines(match: FootballMatchState, definition, offense: bool, live_play: bool):
        """What the human's assistant coaches add to a card now: a play of theirs they could
        run, or a defense call while the rival has the ball."""
        if offense:
            return match_play_lines(match, definition.action) if live_play else ()
        defending = (match.possession is FootballTeamSide.TEAM_B and match.conversion_team is None
                     and match.status is not FootballMatchStatus.COMPLETED)
        return match_call_lines(match, definition.action) if defending else ()

    @staticmethod
    def _coach_on(match: FootballMatchState, definition, in_force: bool) -> bool | None:
        """Whether the human's own head coach works on a card now. A defense card answers
        only while the human picks a call, or as the call in force; None otherwise."""
        side = FootballTeamSide.TEAM_A
        coach = head_coaches(match, side)[0 if definition.card_id in OFFENSIVE_PLAY_CATALOG else 1]
        if definition.card_id in OFFENSIVE_PLAY_CATALOG:
            if coach is None or coach.kind is FootballCoachKind.BIG_HAND:
                return None  # it changes no play
            return offense_coach_yards(match, side, definition.action) > 0
        if match.possession is side or match.conversion_team is not None or not (
            in_force or match.awaited_action is FootballAwaitedAction.DEFENSIVE_SCHEME
        ):
            return None
        if coach is None or coach.kind is FootballCoachKind.HAND_RAID:
            return None  # it changes no play
        if coach.secret:
            return secret_coach_yards(match, side, definition.action) > 0
        if coach.kind is FootballCoachKind.LAST_LINE:
            return near_own_goal(match, coach)
        return True  # the others help on every rival play of their kind, whatever the call

    def _draw_card(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        card: FootballCardCopy,
        group: str,
        match: FootballMatchState,
        *,
        selectable: bool,
        enabled: bool,
        reason: str | None,
        highlighted: bool,
        ghost: bool,
        active_slot: bool = False,
        fallback: bool = False,
        lit: bool = False,
    ) -> None:
        if not pixel.touches(surface, rect.inflate(20, 40)):
            return
        face = self.card_face(match, card, group, in_force=active_slot, fallback=fallback)
        waving = self.waves is not None and face.gold and selectable and enabled and not ghost
        if waving:
            lifts = self.waves.lifts(card.copy_id, title_letters(face))
            if any(lifts):
                face = replace(face, lifts=lifts)
        # The card's outline is its rarity; hovered, focused, and in force, it is selected.
        layout = draw_card_face(surface, rect, face, edge=card_edge(card.card_id),
                                selected=highlighted or active_slot, lit=highlighted or lit)
        if waving:
            self.waves.place(card.copy_id, layout.name)

        if not selectable and not active_slot:
            veil = pygame.Surface(rect.size, pygame.SRCALPHA)
            veil.fill((*MATCH_CANVAS[:3], 120))
            surface.blit(veil, rect.topleft)
        elif selectable and not enabled:
            veil = pygame.Surface(rect.size, pygame.SRCALPHA)
            veil.fill((*MATCH_CANVAS[:3], 150))
            surface.blit(veil, rect.topleft)
            if reason:
                font, reason_lines = fit_wrapped(reason, rect.width - 16, (TEXT_10, TEXT_9), 4)
                line_height = font.get_height()
                plate = pygame.Rect(0, 0, max(font.size(line)[0] for line in reason_lines) + 8,
                                    line_height * len(reason_lines) + 4)
                plate.center = (rect.centerx, layout.middle.centery)
                pixel.rect(surface, MATCH_INK, plate, border_radius=RADIUS_4)
                for index, line in enumerate(reason_lines):
                    blit_text(surface, font, line, MATCH_TEXT, rect,
                              midtop=(plate.centerx, plate.top + 2 + index * line_height))
        if ghost:
            veil = pygame.Surface(rect.size, pygame.SRCALPHA)
            veil.fill((*MATCH_CANVAS[:3], 170))
            surface.blit(veil, rect.topleft)

    def _draw_fallback(
        self,
        surface: pygame.Surface,
        slot: pygame.Rect,
        group: str,
        match: FootballMatchState,
        *,
        focused: bool,
        hovered: bool,
        pressed: bool,
    ) -> None:
        """The engine's basic action, drawn as a playable card that is not in the deck."""
        card = FootballCardCopy(
            FALLBACK_DISPLAY_ID, (FALLBACK_PLAY if group == OFFENSE else FALLBACK_CALL).value)
        face = self._place(slot, FALLBACK_DISPLAY_ID, (focused or hovered) and not pressed)
        self._draw_card(
            surface, face, card, group, match, selectable=True, enabled=True, reason=None,
            highlighted=focused or hovered, ghost=False, fallback=True,
        )

    @staticmethod
    def _active_call(match: FootballMatchState) -> FootballCardCopy | None:
        """The human's own call in force while the rival has the ball (never the rival's)."""
        scheme = match.current_drive_defensive_scheme
        human_defending = (
            match.possession is FootballTeamSide.TEAM_B
            and match.conversion_team is None
            and match.status.value != "completed"
        )
        if scheme is None or not human_defending or not isinstance(scheme, DefensiveSchemeAction):
            return None
        return active_call_copy(match) or FootballCardCopy("active-scheme-display", scheme.value)

    def _draw_active_slot(
        self, surface: pygame.Surface, rect: pygame.Rect, match: FootballMatchState,
        card: FootballCardCopy | None, *, lit: bool = False,
    ) -> None:
        if card is not None:
            self._draw_card(surface, rect, card, DEFENSE, match, selectable=False, enabled=True,
                            reason=None, highlighted=False, ghost=False, active_slot=True, lit=lit)
            ribbon_fill = MATCH_FOCUS
            ribbon_text = "ACTIVE"
        else:
            self._draw_empty(surface, rect, "ACTIVE", "SET ON DEFENSE", focused=False)
            return
        font = match_font(TEXT_12)
        ribbon = pygame.Rect((0, 0), font.size(ribbon_text)).inflate(16, 2)
        ribbon.midtop = (rect.centerx, rect.top - 12)
        pixel.rect(surface, MATCH_INK, ribbon.inflate(4, 4))
        pixel.rect(surface, ribbon_fill, ribbon)
        blit_text(surface, font, ribbon_text, MATCH_INK, ribbon, center=ribbon.center)

    @staticmethod
    def _draw_empty(
        surface: pygame.Surface,
        rect: pygame.Rect,
        title: str,
        subtitle: str,
        *,
        focused: bool,
    ) -> None:
        pixel.dashed_slot(surface, rect, MATCH_FOCUS if focused else MATCH_DIM)
        title_font = plain_font(TEXT_13)
        lines = wrap_text_lines(title, title_font, rect.width - 10)
        y = rect.centery - 18
        for line in lines[:2]:
            blit_text(surface, title_font, line, MATCH_TEXT if focused else MATCH_MUTED, rect,
                      midtop=(rect.centerx, y))
            y += title_font.get_height()
        sub_font = plain_font(TEXT_10)
        for line in wrap_text_lines(subtitle, sub_font, rect.width - 10)[:2]:
            blit_text(surface, sub_font, line, MATCH_FOCUS if focused else MATCH_MUTED, rect,
                      midtop=(rect.centerx, y + 2))
            y += sub_font.get_height()

    @staticmethod
    def _scroll_buttons(
        surface: pygame.Surface,
        layout: GroupLayout,
        interaction: MatchInteraction,
        first_index: int,
        focus_index: int,
        hover_index: int | None,
    ) -> list[Button]:
        y = layout.area.top
        right = layout.area.right
        size = 20
        title = "OFFENSE" if layout.name == OFFENSE else "DEFENSE"
        buttons = [
            Button(f"SCROLL {title} LEFT", lambda: interaction.scroll_group(layout.name, -1),
                   pygame.Rect(right - size * 2 - 4, y, size, size),
                   enabled=layout.first_visible > 0, variant="hand-scroll"),
            Button(f"SCROLL {title} RIGHT", lambda: interaction.scroll_group(layout.name, 1),
                   pygame.Rect(right - size, y, size, size),
                   enabled=layout.first_visible < layout.max_scroll, variant="hand-scroll"),
        ]
        for offset, button in enumerate(buttons):
            index = first_index + offset
            highlighted = button.enabled and (focus_index == index or hover_index == index)
            fill = MATCH_PANEL_HIGH if highlighted else MATCH_PANEL
            pixel.rect(surface, fill, button.rect, border_radius=RADIUS_5)
            pixel.rect(surface, MATCH_FOCUS if highlighted else MATCH_PANEL_EDGE, button.rect,
                             STROKE_2 if highlighted else STROKE_1, border_radius=RADIUS_5)
            color = MATCH_TEXT if button.enabled else MATCH_DIM
            cx, cy = button.rect.center
            heading = -1 if offset == 0 else 1
            pygame.draw.polygon(surface, color, ((cx + heading * 4, cy), (cx - heading * 3, cy - 5),
                                                 (cx - heading * 3, cy + 5)))
        return buttons
