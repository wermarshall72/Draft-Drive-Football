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
* Each snap: the played card's lead loses 1 bar (1½ while a Tires call,
  plan step 22E, is in force: `TIRES_EXTRA_BARS`). The lead of the
  call in force loses ¼ bar, whichever call it is (`DEFENSE_BAR_COST`, plan step 22H). Every
  other player on each side gets ½ bar back.
* Every drive, halftime, and each overtime round start everyone at 4 bars.
* Kicks, two-point tries, and Challenge-overturned snaps cost nothing and are not
  rest.
* Perks (plan step 25): an **Iron Man** leading the play loses nothing, whatever else is in force.
  A **Bruiser** leading the call takes 1 more bar from the lead of each rival play (it adds to
  Tires).
* A **Wear Down** head coach (plan step 28) takes 1 more bar from the lead of every rival play. It adds to
  Bruiser and Tires; Iron Man, a No-Tire card, and Go-For-It Coach still lose nothing.
* **Run It Back** (plan step 29): a play of the same type as the team's last play this drive costs its lead
  nothing, whoever leads it and whatever else is in force (Tires, Bruiser, Wear Down). It starts over
  every drive; tries and overturned plays don't count.
* No-Tire Upgrade (plan step 22G): a play copy with it costs its lead
  nothing when played (no Tires or Bruiser extra either); a call copy with it costs its
  lead nothing on each rival snap while it is in force (`no_tire_copy_ids`, read
  from the owned decks; the call in force from `active_scheme_copy_id`). Rest is
  unchanged. A rival call's No-Tire shows nowhere: the rival's defenders' bars are
  hidden as always.
* Go-For-It Coach (plan step 22F): a 4th-down play (the down before the snap, from the
  previous event) of the team that owns it costs its lead nothing (no
  Tires or Bruiser extra either); everyone else is as usual. Rebuilt from events like the rest.
* Every bonus card played (Challenge's own event and the energy cards included) gives
  every player on both teams +1 bar, since nobody plays during the break
  (`BONUS_CARD_TEAM_BARS`).
* An energy card also gives all 8 players of the team that played it its own bars on
  top (`offense_bars`). The team is the card copy's owner (`bonus_card_owners`).

## Power

* Stamina sets what each lost bar costs: power kept = 1 − bars lost × 0.5 × (1 −
  effective stamina), at least 10% (`power_kept`). A 50-stamina player keeps 75 / 50
  / 25% at 3 / 2 / 1 bars.
* Power is (base + flat power from cards and coaches) × power kept, before coach modifiers and coach-upgrade power multipliers.
  `calculate_matchup_power` takes `offense_energy` / `defense_energy` in bars;
  missing means fresh.
* Big Play never changes with energy (plan step 29).
* The coach stamina upgrades raise effective stamina (capped at 1.0).
* Next Man Up (offense) and Deep Rotation (defense), plan step 22F: that side's players
  never keep less than 75% of their power from tiredness (`coach_power_floor`, the
  `floor` of `power_kept`). A player keeps whichever is higher, the floor or the stamina
  formula (stamina upgrades included); teams without one still have the 10%
  `MIN_POWER_KEPT`. The hover box's "N% power" and the AI shop's energy models use it.
* Resolution uses everyone's real energy. The blind estimate (`rested_defense=True`)
  uses the offense's real energy and treats the defenders as fully rested.

## What the human sees

Labels: FRESH at 4 bars, TIRED at 1½ bars or fewer. The human sees only their own
players' energy; a rival defender's is never shown.

The human's bars are always real, so they show the extra drain of a rival's secret Tires call
(½ bar) or Bruiser (1 bar) as well as their Wear Down coach's (1 bar, and named): deliberate exceptions to the secret call
([defense.md](defense.md)). Nothing else hints at either, and neither ever reveals which play
the call stops.

* Four energy pips under the lead's picture on every offense and defense-call hand card. When
  the lead is TIRED the pips and position tag turn orange and the player is dimmed, read from
  the same match snapshot as the pips, so a replay changes them together. Never in the
  shop, Playbook, or pile popups, which know no energy.
* A hover-box line, "QB 2 bars: 50% power" (the lead), between the
  clock and "Rival call: secret", when they have lost energy.
* A bar plus FRESH/TIRED label on each player card of the in-match Depth Chart.
* A rival snap that was open against the human's call gets the WHY reason "THEIR RB TIRED"
  when its lead was TIRED at the snap.
* When a bonus card (either team's) refills the human's bars, the refilled segments
  on their hand cards flash green for 0.6 s (`REFILL_FLASH_MS`).
* The human's own bonus-card strip and Play Log lines add their team's nominal
  stamina ("+1 STA"; Breather / Water Break / Second Wind "+2 / +3 / +4 STA"), even
  when some was capped. A rival's bonus lines never mention stamina.
* Bonus-card text calls a bar "stamina" ("Both teams get 1 stamina back.", "+1
  STA"). The hover box and Depth Chart still say bars.

## AI

* Easy and Standard score a card first by its lead's bars, so they like rested leads. Hard
  sees energy in its estimate ([ai.md](ai.md#choosing-a-play)). No AI defense looks at energy.
* The AI shop values stamina (Hard) from `average_drive_power` (every other snap of a
  six-snap drive) and bars given back from `restored_drive_power` (the rest of that
  drive from its midpoint).
