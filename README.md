<div align="center">

# Amber Trail

**A free, open source macro for Bee Swarm Simulator (Roblox) on Windows.**
It gathers in the field you pick, does your quests, makes honey and starts again.

[![Latest release](https://img.shields.io/github/v/release/vss123332/amber-trail?color=f5b301&label=version)](https://github.com/vss123332/amber-trail/releases/latest)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-123b2b)](LICENSE)
![Windows 10 and 11](https://img.shields.io/badge/Windows-10%20and%2011-3a66e0)

**[Download for Windows](https://github.com/vss123332/amber-trail/releases/latest)** · **[Website](https://vss123332.github.io/amber-trail/)** · **[Guide](GUIDE.md)** · **[What's new](CHANGELOG.md)** · **[Report a problem](https://github.com/vss123332/amber-trail/issues/new/choose)**

<img src="docs/img/dashboard.jpg" width="860" alt="The dashboard during a real run: the game on top, backpack, confidence, honey per hour and tokens below it, and the console">

*A real run in Pine Tree Forest, 1 January 2027. One player name is blurred.*

</div>

## What it does

- **Works in 12 fields.** Click one and it stays there: Pine Tree, Strawberry, Rose, Pepper, Blue Flower, Cactus, Mountain Top, Sunflower, Dandelion, Spider, Pineapple or Pumpkin.
- **Does quests.** It reads your quest log, works on what it can, and hands in to Polar, Brown, Black and Spirit Bear. You choose which quests count.
- **Knows where it is.** It compares the screen with built-in maps, by day and by night, and shows how sure it is. No timed walking in the fields.
- **Knows 32 kinds of tokens by name**, and shows the name over the game. Sort them your way or let it decide. It counts a pickup as proven only when the game shows the buff.
- **Comes back after a disconnect** and takes a new hive. Never when you joined from another device.
- **Dodges creatures** such as Mondo Chick while it gathers.
- **Fits your screen.** It measures how large Roblox draws its buttons, picks the right window size, and brings the game back when it was minimised.
- **Puts the game inside its dashboard**, next to the backpack, the console and the map.
- **Lets go when you switch windows.** It sends keys only while the game is in front, and goes on when you come back.
- **Presses hotbar slots** on arrival, every so often, or at the hive, after checking the item's picture.
- **Reports to Discord**, with graphs, and answers slash commands such as `/progress`, `/calculate` and `/goal 2B`.

It looks at the screen and uses keyboard and mouse. It never reads or changes the game's memory.

## A look inside

| | |
|---|---|
| ![The Fields page with twelve fields](docs/img/fields.png) | ![The Quests page with switches and progress bars](docs/img/quests.png) |
| **Fields**: one click to move | **Quests**: read from the game's own log |
| ![The AI Vision page while it steps aside for Mondo Chick](docs/img/vision.png) | ![The Collected page with proven and possible pickups for each kind of token](docs/img/collected.png) |
| **AI Vision**: what it sees, and why it is sure | **Tokens**: what it picked up, and what is proven |
| ![The token book with 32 kinds and how each one is proven](docs/img/book.png) | ![The Statistics page with sessions and graphs](docs/img/stats.png) |
| **Token book**: every kind, and how well it is known | **Statistics**: every session |

*These pages show sample data.* [GUIDE.md](GUIDE.md) explains every page.

## Before you use it

- You need a **glider or parachute**. The walking route is not finished.
- It has only been **played at 2560 × 1440**. Other screens and display scales (1080p, 125%, 150%) were tested with recorded pictures. The game needs at least 1024 × 576 at 100%, 1280 × 720 at 125% or 1536 × 864 at 150%. Reports are very welcome.
- It **can still lose a bag** of pollen. In an 8 hour run of version 6.4.3 it made 66 honey trips and lost 2 bags.
- **The trip to the Red Field Booster is experimental.** It failed in its last live test. The route has been changed since, but not yet walked in the game.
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
- Good places to start: real runs on other screen sizes, the walking route, maps for Clover, Bamboo and Mushroom Field, and the way to the Blender.

## Owner

Created and owned by [vss123332](https://github.com/vss123332). Thank you to everyone who uses it, reports problems or helps to improve it.

**Discord server:** coming soon.

## Credits and licence

- Routes, cannon timing, Beesmas stops and quest lists come from [Natro Macro](https://github.com/NatroTeam/NatroMacro) (GPL-3.0).
- The token icons come from [BSS-AI](https://github.com/BSS-AI/BSS-AI) (GPL-3.0). The artwork belongs to Onett, the maker of Bee Swarm Simulator.
- Amber Trail is GPL-3.0 as well, see [LICENSE](LICENSE): you may use, change and share it, and your version has to stay open too.

Built with the help of Claude, an AI assistant by Anthropic. Not affiliated with Roblox or Onett.
