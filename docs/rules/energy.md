# Tired players and energy

Code: `football_fatigue.py` (`match_energy`, `team_energy`), `football_matchup.py`,
`src/ui/football_match_energy.py`. Specs:
[strategy-proposal.md](../strategy-proposal.md) §7, made stronger by
[card-energy-redesign-proposal.md](../card-energy-redesign-proposal.md) §2. This
replaced team fatigue. Energy is rebuilt from match events and cached; nothing is
saved (no format bump).

## Bars

* Every player on both teams has four bars of energy. Nobody drops below 1 bar or
  goes over 4.
* Each snap: the played card's two contributors lose 1 bar (1½ while a Tires call,
  plan step 22E, is in force: `TIRES_EXTRA_BARS`). The two defenders of the
  call in force lose ¼ bar, whichever call it is (`DEFENSE_BAR_COST`, plan step 22H). Every
  other player on each side gets ½ bar back.
* Every drive, halftime, and each overtime round start everyone at 4 bars.
* Kicks, two-point tries, and Challenge-overturned snaps cost nothing and are not
  rest.
* No-Tire Upgrade (plan step 22G): a play copy with it costs its two contributors
  nothing when played (no Tires extra either); a call copy with it costs its two
  defenders nothing on each rival snap while it is in force (`no_tire_copy_ids`, read
  from the owned decks; the call in force from `active_scheme_copy_id`). Rest is
  unchanged. A rival call's No-Tire shows nowhere: the rival's defenders' bars are
  hidden as always.
* Go-For-It Coach (plan step 22F): a 4th-down play (the down before the snap, from the
  previous event) of the team that owns it costs its two contributors nothing (no
  Tires extra either); everyone else is as usual. Rebuilt from events like the rest.
* Every bonus card played (Challenge's own event and the energy cards included) gives
  every player on both teams +1 bar, since nobody plays during the break
  (`BONUS_CARD_TEAM_BARS`).
* An energy card also gives all 8 players of the team that played it its own bars on
  top (`offense_bars`). The team is the card copy's owner (`bonus_card_owners`).

## Power

* Stamina sets what each lost bar costs: power kept = 1 − bars lost × 0.5 × (1 −
  effective stamina), at least 10% (`power_kept`). A 50-stamina player keeps 75 / 50
  / 25% at 3 / 2 / 1 bars.
* Power is (base + flat perk power) × power kept, before coach modifiers, stop multipliers, and coach-upgrade power multipliers.
  `calculate_matchup_power` takes `offense_energy` / `defense_energy` in bars;
  missing means fresh.
* The coach stamina upgrades raise effective stamina (capped at 1.0).
* Next Man Up (offense) and Deep Rotation (defense), plan step 22F: that side's players
  never keep less than 75% of their power from tiredness (`coach_power_floor`, the
  `floor` of `power_kept`). A player keeps whichever is higher, the floor or the stamina
  formula (stamina upgrades included); teams without one still have the 10%
  `MIN_POWER_KEPT`. The hover box's "N% power" and the AI shop's energy models use it.
* Resolution uses everyone's real energy. The blind estimate (`rested_defense=True`)
  uses the offense's real energy and treats the defenders as fully rested, so Fresh
  Legs and Inspire always count as 3+ bars there.
* Fresh Legs and Inspire read their owner's real bars (3 or more; 2½ is not enough).

## What the human sees

Labels: FRESH at 4 bars, TIRED at 1½ bars or fewer. The human sees only their own
players' energy; a rival defender's is never shown.

The human's bars are always real, so under the rival's secret Tires call they show its
extra ½-bar drain: the one deliberate exception to the secret call
([defense.md](defense.md)). Nothing else hints at it, and with one Tires call per
family it never reveals which play the call stops.

* Four energy pips beside each position on every offense and defense-call hand card. A
  TIRED player's row turns orange.
* A hover-box line, "QB 2 bars: 50% power" (the contributor keeping the least
  power), between the clock and "Rival call: secret", when either has lost energy.
* A bar plus FRESH/TIRED label on each player card of the in-match Depth Chart.
* A rival snap the human's call did not stop gets the WHY reason "THEIR RB TIRED"
  when a rival contributor was TIRED at the snap.
* When a bonus card (either team's) refills the human's bars, the refilled segments
  on their hand cards flash green for 0.6 s (`REFILL_FLASH_MS`).
* The human's own bonus-card strip and Play Log lines add their team's nominal
  stamina ("+1 STA"; Breather / Water Break / Second Wind "+2 / +3 / +4 STA"), even
  when some was capped. A rival's bonus lines never mention stamina.
* Bonus-card text calls a bar "stamina" ("Both teams get 1 stamina back.", "+1
  STA"). The hover box and Depth Chart still say bars.

## AI

* Standard's offense adds 0.35 × (−3 × bars lost) for a card's most tired
  contributor. Hard sees energy in its estimate. Easy and every AI defense have no
  fatigue logic.
* The AI shop values stamina (Hard) from `average_drive_power` (every other snap of a
  six-snap drive) and bars given back from `restored_drive_power` (the rest of that
  drive from its midpoint).
