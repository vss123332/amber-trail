# Amber Trail

A free macro for Bee Swarm Simulator (Roblox) on Windows. It flies to Pine Tree Forest, gathers, brings the pollen home, makes honey and starts again.

It looks at the screen and presses keys. It does not read or change the game's memory.

## What it does

- Flies with the red and blue cannons and a glider, and finds its place on a built-in map of the area
- Collects tokens it recognises on the screen
- Claims a free hive after joining, and remembers where it is
- Presses hotbar slots when you want it to
- Walks your own drawn patterns
- Visits the Blueberry Dispenser, Honey Wreath, Gingerbread House and Candles between trips
- Reports to Discord with a webhook, and answers slash commands with a bot of your own

[GUIDE.md](GUIDE.md) explains every page of the app.

## Before you use it

- You need a glider or parachute. The walking route is not finished.
- It has only been tested on one laptop at 2560x1440.
- It can still lose a backpack of pollen when it gets lost.
- Macros can go against the rules of Roblox or the game. Use it at your own risk.

## Run it from source

Python 3.14 on Windows:

```powershell
py -m pip install -r requirements.txt
py AmberTrail.py
```

To build the app, install PyInstaller and run `py -m PyInstaller track.spec`.

## Checks

`py test_bot.py` runs as it is. `py test_pinerun.py` needs a folder of game pictures that is not included, because the pictures show the names of other players.

## Credits and licence

Routes, cannon timing, Beesmas stops and quest lists come from [Natro Macro](https://github.com/NatroTeam/NatroMacro) (GPL-3.0). This project is GPL-3.0 as well, see [LICENSE](LICENSE).

Not affiliated with Roblox or Onett, the maker of Bee Swarm Simulator.
