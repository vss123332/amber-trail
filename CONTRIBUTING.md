# Contributing

Thank you for helping. Small changes are welcome, and so are questions.

## Report a problem

Open an issue and tell:

1. What happened, and what you expected
2. Your screen size and Windows display scaling
3. The last lines of the app's **Console** page (press *Copy* there)
4. A screenshot, if you can. Hide names of other players.

Never post your Discord webhook link, your bot token or `run.json`. They let others post in your channel or use your bot.

## Change the code

1. Fork the repository and make a branch.
2. Change one thing at a time.
3. Run the checks: `py test_bot.py`, and `py test_pinerun.py` if you have the pictures (see below).
4. Try it in the game. Say in the pull request how many trips you ran, and on which screen size.
5. Open the pull request. It gets reviewed, and merged when it holds up.

## Where things are

| File | What it does |
|---|---|
| `pinerun.py` | The trip: cannons, gathering, the way home, making honey |
| `atlas.py`, `area.npz` | Finds place and camera direction on the map of the area |
| `buildmap.py` | Makes that map from recorded screenshots |
| `beesmas.py`, `importnatro.py`, `natro.dat.json` | Extra stops, and the routes and quest lists from Natro Macro |
| `ui.py`, `console.py` | The window, the console and the item rings |
| `report.py`, `hourly.py`, `bot.py` | Discord reports, graphs and slash commands |
| `patterns.py`, `hotbar.py` | Walking patterns and hotbar slots |
| `finder.onnx`, `learn/` | The token finder and how it was trained |
| `AmberTrail.py` | Start of the app, and the older modes |

## Three rules that saved a lot of pollen

- **Resetting the character deletes the pollen it carries.** Never use a reset as a shortcut. A bar that cannot be read counts as full, not as empty.
- **Measure, don't count.** Speed buffs change how far a key press carries. Look at the screen after every move.
- **Test with long runs and full bags.** Ten perfect short trips have hidden bugs that one long night found.

## The missing test pictures

`test_pinerun.py` needs a folder `testdata/` with game screenshots. It is not in the repository, because the pictures show the names of other players. If you want to work on recognition, ask in an issue.

## Licence

By contributing you agree that your work is shared under GPL-3.0, like the rest.
