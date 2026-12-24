"""Read-only shop reviews and the explicit owned-card removal presentation."""

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

import pygame

from src.engine.football import FootballCardCopy
from src.engine.football_appearance import FootballPlayerAppearance
from src.engine.football_card_upgrades import upgradable
from src.engine.football_enums import FootballCardFamily, FootballPosition
from src.engine.football_run_state import FootballGameControllerState
from src.engine.football_decks import (
    BONUS_CARD_CATALOG,
    DEFENSIVE_SCHEME_CATALOG,
    OFFENSIVE_PLAY_CATALOG,
    FootballBonusCardDefinition,
    FootballPlayDefinition,
    FootballSchemeDefinition,
)
from src.engine.football_shop_catalog import PLAYBOOK_CARD_RARITIES
from src.engine.football_shop_models import (
    FootballShopRarity,
    FootballShopState,
    MIN_PLAYBOOK_DECK_SIZE,
)
from src.ui import pixel
from src.ui.football_card_boxes import card_boxes, coach_lines, lead_of, perk_lines, shop_facts
from src.ui.football_card_faces import draw_play_card_face
from src.ui.football_card_tags import card_title, plain_tag
from src.ui.football_card_variants import card_variants
from src.ui.football_lead_scene import Looks, team_looks
from src.ui.football_ui_kit import (
    fitted,
    blit_text,
    blit_title,
    draw_message_banner,
    kit_button,
    PaintedButton,
    plain_font,
    rarity_color,
    draw_button_label,
)
from src.ui.motion import TitleFlip
from src.ui.style import (
    MATCH_FOCUS,
    STROKE_2,
    YEL_DK,
    MATCH_DANGER,
    MATCH_INK,
    MATCH_MUTED,
    MATCH_PANEL_DEEP,
    MATCH_PANEL_EDGE,
    MATCH_TEXT,
    RADIUS_7,
    RADIUS_10,
    TEXT_11,
    TEXT_12,
    TEXT_13,
    TEXT_20,
    TEXT_30,
    BUTTON_OFF_TEXT,
    BUTTON_TEXT,
    TEXT_16,
    TURF_BACK_TEXT,
)
from src.ui.football_depth_chart import draw_depth_chart
from src.ui.football_shop_card_paint import RAISE, hit_rect
from src.ui.football_display import _POSITION_LABELS
from src.ui.football_shop_review import ShopReviewInteraction
from src.ui.theme import Theme
from src.ui.widgets import Button

_RARITY_LABELS = {
    None: "ALL RARITIES",
    FootballShopRarity.COMMON: "COMMON",
    FootballShopRarity.UNCOMMON: "UNCOMMON",
    FootballShopRarity.RARE: "RARE",
    FootballShopRarity.VERY_RARE: "VERY RARE",
}
_CATEGORY_LABELS = {
    "all": "ALL CATEGORIES",
    "offense": "OFFENSE",
    "defense": "DEFENSE",
    "special": "SPECIAL",
}


@dataclass(frozen=True)
class _PlaybookEntry:
    copy: FootballCardCopy
    category: Literal["offense", "defense", "special"]
    definition: FootballPlayDefinition | FootballSchemeDefinition | FootballBonusCardDefinition
    lead: FootballPosition | None  # None for a bonus card
    rarity: FootballShopRarity


def _playbook_entries(shop: FootballShopState) -> list[_PlaybookEntry]:
    """Every owned copy, grouped by play type: plays, then defense calls, each family's
    plain card first and then its versions in catalog order, then bonus cards."""
    offense_entries: list[_PlaybookEntry] = []
    for card in shop.offensive_deck:
        if card.card_id in BONUS_CARD_CATALOG:
            definition = BONUS_CARD_CATALOG[card.card_id]
            category: Literal["offense", "defense", "special"] = "special"
            lead: FootballPosition | None = None
        else:
            definition = OFFENSIVE_PLAY_CATALOG[card.card_id]
            category = "offense"
            lead = definition.lead
        offense_entries.append(
            _PlaybookEntry(
                card,
                category,
                definition,
                lead,
                PLAYBOOK_CARD_RARITIES[card.card_id],
            )
        )
    defense_entries: list[_PlaybookEntry] = []
    for card in shop.defensive_deck:
        definition = DEFENSIVE_SCHEME_CATALOG[card.card_id]
        defense_entries.append(
            _PlaybookEntry(
                card,
                "defense",
                definition,
                definition.lead,
                PLAYBOOK_CARD_RARITIES[card.card_id],
            )
        )

    groups = {"offense": tuple(OFFENSIVE_PLAY_CATALOG), "defense": tuple(DEFENSIVE_SCHEME_CATALOG),
              "special": tuple(BONUS_CARD_CATALOG)}
    families = tuple(FootballCardFamily)

    def order(entry: _PlaybookEntry) -> tuple:
        family = getattr(entry.definition, "family", None)
        return (
            tuple(groups).index(entry.category),
            families.index(family) if family is not None else 0,
            getattr(entry.definition, "effect", None) is not None,
            groups[entry.category].index(entry.copy.card_id),
        )

    return sorted(offense_entries + defense_entries, key=order)  # copies keep deck order


class FootballReviewView:
    def __init__(
        self, theme: Theme, small_font: pygame.font.Font, label_font: pygame.font.Font,
        interaction: ShopReviewInteraction, leave: Callable[[], None],
        remove: Callable[[str], None],
        error: str | None = None,
        flip: TitleFlip | None = None,
    ) -> None:
        self.theme = theme
        self._small_font = small_font
        self._label_font = label_font
        self.interaction = interaction
        self.leave = leave
        self.remove = remove
        self.error = error
        self.flip = flip
        self._looks: Looks = {}  # the players on the Playbook's cards

    def draw_depth_chart(
        self, surface: pygame.Surface, content: pygame.Rect,
        state: FootballGameControllerState,
    ) -> list[Button]:
        return draw_depth_chart(
            surface, content, state, self.theme, self._small_font,
            self.interaction, self.leave, error=self.error, flip=self.flip,
        )

    def draw_playbook(
        self,
        surface: pygame.Surface,
        content: pygame.Rect,
        shop: FootballShopState | None,
        *,
        hover_key: object | None = None,
        focus_key: object | None = None,
        appearances: Mapping[FootballPosition, FootballPlayerAppearance] | None = None,
    ) -> list[Button]:
        if shop is None:
            raise RuntimeError("The controller did not provide the active shop state.")
        removal = shop.pending_removal
        pending = removal is not None
        # Plan step 22G: a pending card upgrade picks a copy the same way.
        upgrade = removal.card_upgrade if removal is not None else None
        self._looks = team_looks(shop.roster.players, appearances or {})
        entries = _playbook_entries(shop)
        filtered = [
            entry
            for entry in entries
            if (
                self.interaction.playbook_category == "all"
                or entry.category == self.interaction.playbook_category
            )
            and (
                self.interaction.playbook_position is None
                or self.interaction.playbook_position is entry.lead
            )
            and (
                self.interaction.playbook_rarity is None
                or entry.rarity is self.interaction.playbook_rarity
            )
        ]
        title = blit_title(surface, plain_font(TEXT_30), (("PLAYBOOK", MATCH_FOCUS),), content,
                           content.topleft, self.flip)
        pixel.rect(surface, YEL_DK, (content.left, title.bottom, title.width - 4, 4))
        deck_sizes = {
            "offense": len(shop.offensive_deck),
            "special": len(shop.offensive_deck),
            "defense": len(shop.defensive_deck),
        }
        chip_x = content.left
        for text in (f"OFFENSE {len(shop.offensive_deck)}", f"DEFENSE {len(shop.defensive_deck)}",
                     f"MIN {MIN_PLAYBOOK_DECK_SIZE} EACH"):
            font = plain_font(TEXT_12)
            chip = pygame.Rect(chip_x, content.top + 40, font.size(text)[0] + 16, 20)
            pixel.rect(surface, MATCH_PANEL_DEEP, chip, border_radius=RADIUS_10)
            pixel.rect(surface, MATCH_PANEL_EDGE, chip, STROKE_2)
            blit_text(surface, font, text, MATCH_MUTED if text.startswith("MIN") else MATCH_TEXT,
                      chip.inflate(2, 2), center=chip.center)
            chip_x = chip.right + 6
        if removal is not None:
            # Leave the top-right 120px slot (plus a gap) for the run screen's PAUSE button.
            banner = pygame.Rect(content.left + 420, content.top + 2, content.width - 420 - 130, 50)
            draw_message_banner(
                surface, banner,
                f"UPGRADE MODE · PICK THE COPY TO UPGRADE · {removal.cost} AP WHEN CONFIRMED"
                if upgrade is not None else
                f"REMOVAL MODE · PICK THE COPY TO REMOVE · {removal.cost} AP WHEN CONFIRMED",
            )

        toolbar_top = content.top + 68
        filter_actions = (
            (f"CATEGORY · {_CATEGORY_LABELS[self.interaction.playbook_category]}",
             self.interaction.cycle_playbook_category, self.interaction.playbook_category != "all"),
            ("POSITION · ALL POSITIONS" if self.interaction.playbook_position is None
             else f"POSITION · {_POSITION_LABELS[self.interaction.playbook_position]}",
             self.interaction.cycle_playbook_position, self.interaction.playbook_position is not None),
            (f"RARITY · {_RARITY_LABELS[self.interaction.playbook_rarity]}",
             self.interaction.cycle_playbook_rarity, self.interaction.playbook_rarity is not None),
        )
        filter_buttons: list[Button] = []
        for index, (label, action, active) in enumerate(filter_actions):
            filter_buttons.append(kit_button(
                label, action, pygame.Rect(content.left + index * 262, toolbar_top, 252, 38),
                variant="kit-toggle-on" if active else "kit",
            ))

        # Cards come first in focus order; filters and Back follow.
        buttons: list[Button] = []
        list_top = toolbar_top + 60  # room for the selected card's arrow above the first row
        footer_top = content.bottom - 42
        list_bottom = footer_top - 12
        list_height = max(1, list_bottom - list_top)
        columns = 6
        card_gap_x = 10
        card_gap_y = 22  # a second-row card's arrow sits in the gap
        card_width = (content.width - card_gap_x * (columns - 1)) // columns
        card_height = min(262, max(220, (list_height - card_gap_y) // 2))
        visible_rows = max(1, (list_height + card_gap_y) // (card_height + card_gap_y))
        total_rows = (len(filtered) + columns - 1) // columns
        self.interaction.playbook_page_size = visible_rows
        self.interaction.playbook_max_scroll = max(0, total_rows - visible_rows)
        self.interaction.playbook_scroll = min(
            self.interaction.playbook_scroll, self.interaction.playbook_max_scroll,
        )
        visible_start = self.interaction.playbook_scroll * columns
        visible_entries = filtered[visible_start: visible_start + visible_rows * columns]
        counts = Counter((entry.category, entry.copy.card_id) for entry in entries)
        copy_numbers: dict[str, int] = {}
        seen: Counter[tuple[str, str]] = Counter()
        for entry in entries:
            copy_key = (entry.category, entry.copy.card_id)
            seen[copy_key] += 1
            copy_numbers[entry.copy.copy_id] = seen[copy_key]
        blit_text(
            surface, plain_font(TEXT_12),
            f"{len(filtered)} OWNED COPIES" + (
                f"  ·  ROWS {self.interaction.playbook_scroll + 1}-"
                f"{min(total_rows, self.interaction.playbook_scroll + visible_rows)} OF {total_rows}"
                if self.interaction.playbook_max_scroll else ""
            ),
            TURF_BACK_TEXT, content, midright=(content.right, toolbar_top + 19),
        )

        contents: dict[object, tuple] = {}
        for index, entry in enumerate(visible_entries):
            row_index, column = divmod(index, columns)
            rect = pygame.Rect(
                content.left + column * (card_width + card_gap_x),
                list_top + row_index * (card_height + card_gap_y),
                card_width, card_height,
            )
            if upgrade is not None:
                can_remove = upgradable(entry.copy, upgrade)
            else:
                can_remove = pending and deck_sizes[entry.category] > MIN_PLAYBOOK_DECK_SIZE
            key = ("playbook", entry.copy.copy_id)
            copy_text = f"Copy {copy_numbers[entry.copy.copy_id]} of {counts[(entry.category, entry.copy.card_id)]}"
            variants = card_variants(plain_tag(entry.definition), entry.copy.upgrades)
            contents[key] = (card_boxes(entry.definition, variants, rarity=entry.rarity,
                                        **shop_facts(entry.definition, shop, copy_text),
                                        lead=lead_of(entry.definition, shop.roster.players),
                                        perks=perk_lines(lead_of(entry.definition, shop.roster.players)),
                                        coach=coach_lines(entry.definition, shop.roster)), rect)
            remove_rect = hit_rect(pygame.Rect(rect.left + 8, rect.bottom - 38, rect.width - 16, 30))
            buttons.append(PaintedButton(
                ("UPGRADE" if upgrade is not None else "REMOVE") if pending
                else card_title(entry.definition).upper(),
                (lambda copy_id=entry.copy.copy_id, allowed=can_remove:
                 self.remove(copy_id) if allowed else None),
                hit_rect(rect),
                variant="playbook-card",
                click_rect=remove_rect if pending else pygame.Rect(rect.left, rect.top, 0, 0),
                painter=(lambda target, button, hovered, pressed, e=entry, removable=can_remove,
                         number=copy_numbers[entry.copy.copy_id],
                         total=counts[(entry.category, entry.copy.card_id)]:
                         self._paint_card(target, button, e, hovered, pressed, pending=pending,
                                          removable=removable, number=number, total=total,
                                          upgrade=upgrade)),
            ))
            buttons[-1].inspect_key = key
            buttons[-1].card_rect = rect
            buttons[-1].removable = can_remove
            buttons[-1].copy_id = entry.copy.copy_id
            buttons[-1].card_id = entry.copy.card_id

        if not filtered:
            empty_rect = pygame.Rect(content.left, list_top, content.width, list_height)
            pixel.dashed_slot(surface, empty_rect)
            blit_text(surface, plain_font(TEXT_20), "NO CARDS MATCH THESE FILTERS", MATCH_TEXT, empty_rect,
                      center=(empty_rect.centerx, empty_rect.centery - 12))
            blit_text(surface, plain_font(TEXT_13, False), "Try another category, position, or rarity.",
                      MATCH_MUTED, empty_rect, center=(empty_rect.centerx, empty_rect.centery + 16))

        buttons.extend(filter_buttons)
        buttons.append(kit_button(
            "CANCEL SELECTION" if pending else "BACK TO SHOP", self.leave,
            pygame.Rect(content.right - 212, footer_top, 212, 42), role="back",
        ))
        hint = "WHEEL / PAGE UP / PAGE DOWN TO BROWSE  ·  HOVER FOR DETAILS"
        if upgrade is not None:
            hint += "  ·  ANY PLAY OR DEFENSE CALL, ONCE PER COPY"
        elif pending:
            hint += "  ·  EACH DECK KEEPS AT LEAST 4 CARDS"
        hint_box = pygame.Rect(content.left, footer_top, content.width - 228, 42)
        hint_font = plain_font(TEXT_12)
        if self.error:
            hint, hint_color = f"CHECK: {self.error}", MATCH_DANGER
        else:
            hint_color = TURF_BACK_TEXT
        blit_text(surface, *fitted(hint_font, hint, hint_box.width), hint_color, hint_box,
                  midleft=(hint_box.left + 2, hint_box.centery))
        self.interaction.inspect.prepare(contents, hover_key, focus_key)
        return buttons

    def _paint_card(self, surface: pygame.Surface, button: PaintedButton, entry: "_PlaybookEntry",
                    hovered: bool, pressed: bool, *, pending: bool, removable: bool,
                    number: int, total: int, upgrade=None) -> None:
        # The hovered or keyboard-focused card is raised in yellow with the still arrow,
        # as in the shop.
        highlighted = hovered or (button.focused and self.interaction.inspect.keyboard)
        rect = button.card_rect.move(0, -RAISE) if highlighted else pygame.Rect(button.card_rect)
        draw_play_card_face(surface, rect, entry.definition, entry.rarity, bottom_gap=44, selected=highlighted,
                            upgrades=entry.copy.upgrades, looks=self._looks)
        if highlighted:
            pixel.selection_arrow(surface, rect)
        footer = pygame.Rect(rect.left + 8, rect.bottom - 38, rect.width - 16, 30)
        if total > 1:
            badge_font = plain_font(TEXT_11)
            text = f"{number}/{total}"
            badge = pygame.Rect(0, 0, badge_font.size(text)[0] + 12, 18)
            badge.midright = (rect.right - 10, rect.top + 1)  # on the card's edge, clear of its title
            pixel.rect(surface, MATCH_INK, badge, border_radius=RADIUS_7)
            blit_text(surface, badge_font, text, MATCH_TEXT, badge.inflate(2, 2), center=badge.center)
        if not pending:
            label_font = plain_font(TEXT_13)
            blit_text(surface, label_font, _RARITY_LABELS[entry.rarity], rarity_color(entry.rarity), footer,
                      midleft=(footer.left + 2, footer.centery))
            copy_font = plain_font(TEXT_11, False)
            blit_text(surface, copy_font, f"COPY {number} OF {total}", MATCH_MUTED, footer,
                      midright=(footer.right - 2, footer.centery))
            return
        # An upgrade spends AP; a removal deletes the card.
        face = pixel.button_face(surface, footer, "spend" if upgrade is not None else "danger",
                                 enabled=removable, lit=highlighted, pressed=pressed and removable)
        if upgrade is not None:
            # A bonus or energy card can't take an upgrade; a copy takes each once.
            label = "UPGRADE" if removable else (
                "UPGRADED" if upgrade in entry.copy.upgrades else "PLAYS ONLY")
        else:
            label = "REMOVE" if removable else "DECK AT MIN"
        draw_button_label(surface, face, label, BUTTON_TEXT if removable else BUTTON_OFF_TEXT, TEXT_16,
                          container=footer)
