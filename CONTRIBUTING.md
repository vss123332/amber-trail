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
3. Run the checks: `py test_bot.py`, and the others if you have the pictures (see below).
4. Try it in the game. Say in the pull request how many trips you ran, and on which screen size.
5. Open the pull request. It gets reviewed, and merged when it holds up.

## Where things are

| File | What it does |
|---|---|
| `pinerun.py` | The trips: cannons, gathering, the way home, making honey |
| `states.py` | What the macro is doing, with a time limit and a way out for each state |
| `fields.py`, `structure.npz` | Which field is this, and how sure is that |
| `atlas.py`, `area.npz`, `field_*.npz` | Finds place and camera direction on the map of a field |
| `quests.py`, `ocr.ps1` | Reads the quest log and plans the work |
| `creature.py`, `simcreature.py` | Follows creatures and steps aside, and a simulation of that |
| `booster.py`, `landmarks.py` | The trip to the Red Field Booster, and the signs on the way |
| `feat.py`, `nn.py`, `tokens.npz` | Tells the kinds of tokens apart |
| `tokens.py`, `buffs.py`, `buffs.npz` | Follows each token from first sight to pickup, and reads the buff icons that prove one |
| `tokenbook.py`, `tokenfaces.png`, `tokeninfo.json` | The Collected and Book pages |
| `cuttokens.py`, `traintokens.py`, `evaltokens.py`, `evaltracks.py`, `makebook.py`, `makebuffs.py` | Train and measure the token names, from your own recordings |
| `rejoin.py`, `flight.py` | Back into the game after a disconnect, and the last minute before a problem |
| `buildmap.py`, `buildfield.py`, `growfield.py`, `buildrefs.py` | Make the maps from recorded screenshots |
| `evalnew.py`, `evalmulti.py` | Measure how often fields are recognised |
| `beesmas.py`, `importnatro.py`, `natro.dat.json` | Extra stops, and the routes and quest lists from Natro Macro |
| `ui.py`, `skin.py`, `comb.py`, `vision.py` | The window, its look, the honeycomb and the AI Vision page |
| `dock.py`, `board.py` | The full-screen dashboard with the game in it, and the right size for the game's own window |
| `screen.py`, `console.py` | Reading the screen at every display scale, the console and the item rings |
| `synth.py`, `test_sizes.py` | Fake screens of other sizes, made from recordings |
| `history.py` | The sessions on the Statistics page |
| `report.py`, `hourly.py`, `bot.py` | Discord reports, graphs and slash commands |
| `patterns.py`, `hotbar.py` | Walking patterns and hotbar slots |
| `finder.onnx`, `learn/` | The token finder and how it was trained |
| `AmberTrail.py` | Start of the app, and the older modes |

## Three rules that saved a lot of pollen

- **Resetting the character deletes the pollen it carries.** Never use a reset as a shortcut. A bar that cannot be read counts as full, not as empty.
- **Measure, don't count.** Speed buffs change how far a key press carries. Look at the screen after every move.
- **Test with long runs and full bags.** Ten perfect short trips have hidden bugs that one long night found.

## The missing test pictures

All tests except `test_bot.py` and `test_tokens.py` need a folder `testdata/` with game screenshots. It is not in the repository, because the pictures show the names of other players. If you want to work on recognition, ask in an issue.

## Licence

By contributing you agree that your work is shared under GPL-3.0, like the rest.
