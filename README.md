# Amber Trail

**A free, open source macro for Bee Swarm Simulator (Roblox) on Windows.** It flies to Pine Tree Forest, fills the backpack, brings the pollen home, makes honey and starts again.

**[Download for Windows](https://github.com/vss123332/amber-trail/releases/latest)** · **[Website](https://vss123332.github.io/amber-trail/)** · **[Report a problem](https://github.com/vss123332/amber-trail/issues/new/choose)**

![The macro at work: it glides to the field, rings mark the tokens it sees, and a console lists every check](docs/img/loop.webp)

*Recorded in the game. Rings and console are drawn from the same code the app runs, because the app hides them from screen recorders. Player names are blurred.*

## What it does

- **Finds its own way.** It compares the screen with a built-in map, so it knows where it stands and which way the camera points, by day and by night. No timed walking.
- **Collects tokens** with a small trained model that runs on your processor.
- **Claims a free hive** after you join, and remembers where it is.
- **Walks your pattern.** Draw a line on the field in the app, save it, share the file.
- **Presses hotbar slots** on arrival, every so often, or at the hive, after checking the item's picture.
- **Makes extra stops**: Blueberry Dispenser, Honey Wreath, Gingerbread House and Candles.
- **Reports to Discord**, with graphs, and answers slash commands such as `/progress`, `/calculate` and `/goal 2B`.

It looks at the screen and presses keys. It never reads or changes the game's memory.

| | |
|---|---|
| ![The run page with the current step, backpack and counters](docs/img/run.jpg) | ![The pattern page with a drawn star](docs/img/pattern.png) |
| A real run: 36 minutes, 8 trips, no bag lost | Draw your own walking pattern |
| ![The slots page](docs/img/slots.png) | ![The Discord commands page](docs/img/commands.png) |
| Hotbar slots, each with its own timing | Commands with a bot of your own |

[GUIDE.md](GUIDE.md) explains every page.

## Before you use it

- You need a **glider or parachute**. The walking route is not finished.
- It has only been tested on **one laptop at 2560 × 1440**. Reports from other screens are very welcome.
- It **can still lose a bag** of pollen when it gets lost. Of the first 10 bags of the latest long run, one was lost.
- Macros can go against the rules of Roblox or the game. **Use it at your own risk.**
- Never give any macro your Roblox password. This one never asks for it.

## Run it from source

Python 3.14 on Windows:

```powershell
py -m pip install -r requirements.txt
py AmberTrail.py
```

Stand on your hive pad in Bee Swarm and press **F8**. Press F8 again to stop.

To build the app yourself: `py -m pip install pyinstaller`, then `py -m PyInstaller track.spec`.

## Help make it better

This is a community project. You don't have to write code to help:

- **Try it on your screen** and open an issue with what happened.
- **Fix something or add something**, then open a pull request. [CONTRIBUTING.md](CONTRIBUTING.md) shows how the code is laid out and how to test.
- Good places to start: other screen sizes, the walking route, routes to more fields, and the way to the Blender.

[CHANGELOG.md](CHANGELOG.md) tells what went wrong so far, why, and how it was fixed.

## Owner

Created and owned by [vss123332](https://github.com/vss123332). Thank you to everyone who uses it, reports problems or helps to improve it.

**Discord server:** coming soon.

## Credits and licence

Routes, cannon timing, Beesmas stops and quest lists come from [Natro Macro](https://github.com/NatroTeam/NatroMacro) (GPL-3.0). Amber Trail is GPL-3.0 as well, see [LICENSE](LICENSE): you may use, change and share it, and your version has to stay open too.

Built with the help of Claude, an AI assistant by Anthropic. Not affiliated with Roblox or Onett, the maker of Bee Swarm Simulator.
