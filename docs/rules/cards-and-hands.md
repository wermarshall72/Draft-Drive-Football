# Hands and bonus cards

Code: `football_hands.py`, `football_bonus_cards.py`, `football_perk_context.py`
(`used_bonus_copies`), `football_ai_offense.py` (`choose_bonus_card`). Energy-card
bars: [energy.md](energy.md). Challenge: [kicks.md](kicks.md).

## Decks

* Offensive plays and defensive schemes come from separate run-owned decks. The
  opening playbook holds the six basic actions per side.
* The shop adds catalog cards or permanently removes a selected owned copy, keeping a
  four-card minimum per deck.
* UI calls use copy IDs, two-point selections included.

## Hands

* Each deal gives every team three offensive cards and two defensive schemes. The two
  hands are independent and never share space. Only the human's current hand is
  selectable on the match screen.
* Every played card (plays, schemes, bonus cards) goes to discard and replaces itself
  from its own draw pile, which reshuffles the discard pile when empty. Challenge
  keeps its own replacement rules.
* There is no hand-size cap during a drive.
* A drive ends on a score, turnover, punt, field goal attempt, turnover on downs,
  safety, or a period ending; a two-point try belongs to its scoring drive. Then the
  offense's offensive hand is trimmed to three and the defense's defensive hand to
  two. Extras are discarded at random with that deck's own RNG.
* Exception: when the human's own drive ends on a play it may Challenge (a turnover, a
  turnover on downs, a missed or blocked kick), the trim keeps one Challenge card, so
  the prompt is never lost (`_normalize_hand`'s `keep_challenge`).
* A hand below its size is never topped up. A discarded defense call (Opponent
  Discard, the discard half of the Draw & Discard cards) or a card lost without
  replacement (Bracket) stays gone until the redeal. The strip says only "<TEAM>
  DISCARDED A DEFENSE CALL", never which.
* All four decks are reshuffled and redealt to three and two at halftime and at the
  start of every overtime round.
* Draw bonus cards and card-keeping perks help for the rest of that drive only.

## Empty hands

* An empty defensive hand uses the basic run-fit (Inside Run stop) fallback, which
  draws one card into the hand. An empty offensive hand's basic-run snap does the
  same.
* A hand holding bonus cards but no play is not empty. At an offensive play decision
  the basic-run fallback is allowed only when the hand has no play card and no
  playable bonus card; the engine raises if the fallback is asked for while one is
  held (`bonus_card_required`). Nothing is saved.
* Playable (`playable_bonus_copy_ids`) means: in the offensive hand, not Challenge,
  not used this half, at the owner's own OFFENSIVE_PLAY decision with clock left.
* The human then sees only the bonus cards (no fallback slot; a Defensive Draw with no
  scheme to draw stays enabled) and the prompt "PLAY A BONUS CARD TO DRAW A PLAY".
  Each card replaces itself as usual, so the rule repeats until a play is drawn or
  nothing playable is left.
* The 10 s cost stands even with 10 s or less left (the user's decision).
* Challenge-only or used-only hands, two-point tries, and fourth-down choices keep the
  fallback. GO FOR IT's play decision follows the rule.

## Bonus cards: once per half per copy

* The cards: Offensive Draw, Defensive Draw, Opponent Discard, Offensive Draw &
  Discard, Defensive Draw & Discard, Challenge, and the energy cards Breather, Water
  Break, Second Wind.
* Each copy can be played once per half. A second copy is its own use, so two
  Offensive Draws are two plays a half. Each overtime round is its own half. The
  rival's uses never block the human's.
* A played copy stays in the discard pile, tagged "USED · BACK AT HALFTIME" in the
  human's discard-pile list (`USED_TAG` in `football_match_popups.py`), and is left
  out of every draw and reshuffle until the halftime or overtime-round redeal. So a
  played copy never returns to the hand and nothing is greyed out.
* Bonus copies discarded without being played (the end-of-drive trim) reshuffle as
  usual.
* Uses are rebuilt from match events (`used_bonus_copies`, keyed by the card copy's
  owner; nothing is saved). Every bonus event counts, a Challenge's own event
  included, and a bonus card played before a later-challenged play is not refunded.
* There is no hand floor.
* A "Draw" effect adds one extra card on top of the replacement: Offensive Draw and
  Offensive Draw & Discard add an offensive card, Defensive Draw and Defensive Draw &
  Discard a defensive scheme. Opponent Discard only replaces itself.
* A bonus card never draws its own copy back as its replacement or extra card. A draw
  with nothing drawable is a no-op.
* Every bonus card also gives both teams +1 bar.

## Energy cards

* Ids `breather`, `water_break`, `second_wind`: +1 / +2 / +3 bars on top for all 8
  players of the team that played it (that team +2 / +3 / +4, the other +1, capped at
  4).
* Uncommon / Rare / Very Rare, 2 AP like every bonus card, in the Plays & Schemes
  section.
* Like the other bonus cards they cost 10 s, are played before a snap, replace
  themselves, and never draw their own copy back. The human may play one with a full
  team (only the rival's refill changes anything).

## Bonus card text

Each bonus card's middle box shows its short effect with its stamina
(`bonus_box_text`): "+1 EXTRA PLAY · BOTH +1 STA", "YOU +2 STA · RIVAL +1 STA". The
full text is its catalog description (shop and inspect panels).

## When the AI plays them (`FootballAI.choose_bonus_card`)

* Only non-Challenge cards, before a snap at its offensive decisions while more than
  10 s remain; at most one per snap, each copy once per half, and none when trailing
  late. `resolve_bonus_card` is side-aware; Challenge is human-only, and a Team B deck
  may hold bonus cards but never Challenge.
* Order: discards first, then energy cards (biggest first), then Draws.
* A discard: as early in the half as possible while the opponent holds a defense call.
* An energy card: when the bars it would actually restore to its 4 offensive players
  (each player's min(card bars incl. the +1, 4 − bars); `energy_card_restores`) are at
  least its own bars + 1; or, once the late-half spend window opens
  (`AI_BONUS_HOLD_UNTIL_SECONDS`, always in overtime), when any offensive player is
  below 4 bars. Never at a drive's first snap.
* Offensive Draw: on 3rd down or inside the rival's 40. Defensive Draw: when its own
  defense hand is short. Any held Draw: once 240 s or less remain in the half (always
  in overtime).
* With no play in hand but a playable bonus card it must play one before its snap
  (`_forced_bonus_card`), overriding every hold (trailing late, the last 10 s, one per
  snap, a drive's first snap, the timing): a discard while the rival holds a call,
  energy cards biggest first, offensive then defensive draws, then any playable copy.
  Only its end-of-half field goal comes first.
