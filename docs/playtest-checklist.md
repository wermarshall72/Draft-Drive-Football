# Playtest checklist

This is how to record a playtest so we can see how long a run really takes and
how hard it feels. The game writes a small log file while you play; a script
turns it into a short report you can paste back.

The log stays on your computer. It records times, scores, and what you bought,
never your team name, your name, or anything about your computer. It does not
change the game in any way.

## 1. Turn the log on

1. Start the game and open **SETTINGS** from the main menu.
2. In the **GAMEPLAY** card, find **RECORD PLAYTEST LOG** and click the button
   so it says **ON**. It saves right away; you don't need to press SAVE
   PROFILE.
3. Start a new run. Each run gets its own log file.

Turn it back to **OFF** whenever you want to stop recording. If you turn it on
in the middle of a run, the log starts from that point.

## 2. What to play

- **One full run on Standard**, then **one full run on Hard**.
- Play the way you normally would: think about your choices, read cards when
  you want to, and shop carefully. Don't rush to make the run shorter, and
  don't slow down to make it longer.
- It's fine to pause (Esc), step away, or quit and continue later. Time with
  the pause menu open, with the game window in the background, or with no
  mouse or keyboard input for 2 minutes is not counted as playing time.
- If you can, play to the end of each run (fired, eliminated, or champion).

## 3. What to notice

Jot down a few words as you go; the log has the numbers, your notes have the
feel.

- **Early weeks (1-3):** do games feel too easy, about right, or too hard?
  Does your offense score on almost every drive?
- **Drives:** do they feel automatic (steady 6-14 yard gains every play), or do
  your play calls matter? Do big plays happen?
- **Defense:** is picking one defense call per drive clear? Does it feel like
  it matters?
- **Shop:** were the choices interesting? Did you end visits with AP left over
  because nothing was worth buying? Did you buy Transfers, coaches, or Sponsors?
- **Replays:** do the rival's drive replays and result boxes feel too long?
- **Length:** at what week (if any) did the run start to drag?
- **Hard vs Standard:** did Hard feel different, or just the same game?

## 4. Where the log files are

The game keeps its files in its data folder. The logs are in a folder named
`playtest` inside it, one file per run, named by date and a run id (for example
`2026-11-29_run-3f9a1c2b.jsonl`).

- **macOS:** `~/Library/Application Support/Draft Drive Football/playtest/`
  In Finder, choose **Go > Go to Folder...** (Shift-Command-G) and paste that
  path. (`~` means your home folder.)
- **Windows (later):** `%APPDATA%\Draft Drive Football\playtest\`
  Paste that into the File Explorer address bar.

## 5. Make the report and send it back

Open Terminal, go to the game's project folder, and run the summary script on
the playtest folder:

```bash
cd ~/cfb-autobattler
```

```bash
.venv/bin/python scripts/summarize_playtest_log.py ~/Library/Application\ Support/Draft\ Drive\ Football/playtest/
```

(To summarize just one run, give it that one `.jsonl` file instead of the
folder.)

It prints a plain-text report: total playing time against the 15-30 minute
goal, how that time splits between shops, play calls, and replays, a table of
every week (result, score, rival, yards per play, how often you scored), your
shop spending, and an estimate of how much faster replays or shorter halves
would save.

**Send back:**

1. The whole report (copy and paste the text).
2. Your notes from section 3.
3. If something looks wrong in the report, the `.jsonl` file itself is fine to
   send too; it holds no personal details.
