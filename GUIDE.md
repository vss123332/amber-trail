# Amber Trail 6.5.0

Close any older Amber Trail window first. All of them would react to F8.

![The dashboard during a real run](docs/img/dashboard.jpg)

## Start

1. In Bee Swarm, stand on your own hive pad. Close menus and chat.
2. Press **Start** or **F8**. The game moves into the dashboard, and the macro takes over mouse and keyboard.
3. Press **F8** again to stop. The game goes back to where it was when you close the app.

| Key | What it does |
|---|---|
| F8 | Start and stop |
| F6 | Pause and go on |
| F7 | Makes the game larger and smaller. In window mode: shows and hides the app over the game |

Each trip: cannon and glider to the field, gather, fly home, make honey, repeat. The macro moves the camera itself, so leave the right mouse button alone. If you do turn the camera, it lines it up again.

**When another window comes to the front**, the macro lets go of all keys and waits. It goes on when the game is back.

**Resetting or dying deletes the pollen you carry.** The macro resets only with an empty or nearly empty bag, or as a last resort when it cannot get home. "Bags lost" counts those.

**Your hive:** after joining a server the macro follows one of the red beams to a free hive and claims it. After the first trip it remembers where the hive is and walks straight there.

## Pages

- **Dashboard**: the current step, the backpack as a honeycomb, honey, time and lost bags.
- **Fields**: click a field and the macro works there. During a run the bag goes home first. Clicking a field switches quests off. *Often flies twice* means that the first flight often lands beside that field.
- **AI Vision**: what the macro sees, which field it thinks it is in, how sure it is and why. *Dodge creatures* lets it step aside for monsters while it gathers. *Save this view* teaches it a place. *Library* shows all maps and views.
- **Boosters** (experimental): the trip to the Red Field Booster: *For quests*, *Whenever ready* or *Never*. It may not arrive.
- **Navigation**: the way to the booster step by step, with position and landmarks. Failed trips are kept with pictures in `%LOCALAPPDATA%\AmberTrail\navigation`.
- **Quests**: *Read my quests* reads the quest log of the game. *Do my quests* puts quests before normal gathering. Every quest and every bear has a switch. Bears it visits: Polar, Brown, Black and Spirit Bear. Parts marked *by hand* are up to you.
- **Tokens, Order**: the order in which it goes for tokens, with a switch for each group. *My order* follows your list, *Automatic* decides by value, distance and the buffs you already have. *Free* collects tokens anywhere, *Near the line* leaves the pattern for at most 4 tiles, *Line only* ignores tokens. *Names over the game* shows each token with its name, how sure that is, and a colour: green known, gold top of your list, cyan going there, orange not sure, red out of reach.
- **Tokens, Collected**: how many of each kind in this run. *Proven* means that a buff icon in the game showed it. Honey and items have no such sign, so they only ever count as *possibly collected*.
- **Tokens, Book**: every kind, what it does and how well it is recognised. Wrong name under one of the last pictures? Choose the right kind on the left, then click the picture. It is saved in `%LOCALAPPDATA%\AmberTrail\tokens` and stays on your computer.
- **Pattern**: pick a pattern, or draw a line on the field and save it. Patterns are small Python files (`pattern = [(east, north), ...]` in tiles from the middle), read as data and never executed.
- **Slots**: *Scan hotbar* reads your seven items from the game. Choose per slot: off, on arrival, every so often in the field, or at the hive. Before each press the macro checks that the same item is still there. Slots use up your items.
- **Statistics**: every session with honey, trips and graphs. Only measured numbers; "-" when something could not be read.
- **Console**: every check and move as text. *Copy* puts the last lines on the clipboard, which helps when you report a problem.
- **Discord**: posts your progress to a channel. In Discord, open the settings of a channel on your own server, then Integrations, Webhooks, New Webhook, Copy Webhook URL. In the app press *Paste link*, then *Send test*. Each trip gets one message that updates every 30 seconds; problems and the end of a run get their own. Every hour, and at the end of a run of 5 minutes or more, comes a report with graphs: honey per second, backpack, tokens and activity. *Include screenshots* adds a picture of the game window to each report; chat and player names can be visible in it. The link is stored unencrypted in `%LOCALAPPDATA%\AmberTrail\run.json`. Anyone who has it can post in that channel, so do not share that file.
- **Discord, Commands**: slash commands in your own server, for example `/progress` (updates itself for 10 minutes), `/calculate`, `/goal 2B`, `/graph` or `/screenshot`. This needs a bot of your own, because a webhook can only send. On the Discord developer site: New Application, then Bot, Reset Token, Copy. In the app: *Paste token*, then *Add bot*. The token is stored encrypted for your Windows account. Commands work while the app is open on the computer. Everyone in the server can ask for numbers and pictures; only the owner of the bot can use `/start`, `/stop`, `/finish`, `/returnat`, `/pattern`. All commands: `/progress`, `/calculate`, `/honey`, `/backpack`, `/goal`, `/stats`, `/trips`, `/graph`, `/screenshot`, `/console`, `/settings`, `/start`, `/stop`, `/finish`, `/returnat`, `/pattern`, `/help`.
- **Settings, General**: when to return, one trip or many, sounds, the classic tools, and *Extra stops* (off at first): between trips, with an empty backpack, it walks to the Blueberry Dispenser every 4 hours, the Honey Wreath every 30 minutes, the Gingerbread House every 2 hours and the Candles every 4 hours.
- **Settings, Window**: *Game inside this window* is the full-screen dashboard. Switch it off and the game gets a window of its own; *Size of the game* sets how large, and *Automatic* picks the largest that fits. *Bring the game back when it is minimised* restores it during a run, at the right size. Pause with F6 when you need the computer.
- **Settings, Performance**: three levels for slow and fast computers, and animations.
- **Settings, Navigation**: walking speed, glider, and your hive.
- **Look**: seven themes and three slot shapes.

## When something goes wrong

- **It does not find the field.** Close the quest log and other menus in the game, then start again. If it happens often, switch off *Game inside this window* in Settings, Window.
- **The Start button asks you to close a window.** Another Amber Trail is open. Close it.
- **The game was disconnected.** With *Reconnect by itself* on, the macro presses Reconnect after a lost connection, 20 idle minutes or a server shutdown, and takes a new hive. It stops when you joined from another device, after a kick, or after 6 disconnects within an hour.
- **You want to see what went wrong.** The last minute before a problem is kept as small pictures, on the Console page under *Problems* and in `%LOCALAPPDATA%\AmberTrail\problems`. Names of other players can be visible in them, so look before you share.
- **It walks oddly after a lag.** The game drops key presses when it stutters. Close other heavy programs, or pick *Low performance*.
- Still stuck? [Open an issue](https://github.com/vss123332/amber-trail/issues/new/choose) with the last lines of the Console page.

## Limits

- Players without a glider: the walking route does not reach the field yet.
- Reconnecting after a disconnect and moving to another server were tested with recorded pictures and simulations only.
- It dodges creatures only while gathering, not on the way.
- It was played at 2560 × 1440 only. Other sizes and display scales were tested with recorded pictures. The game needs at least 1024 × 576 at 100% display scale, 1280 × 720 at 125% or 1536 × 864 at 150%.
- F9 also stops, but it is the Roblox developer console key. The app closes the console again.
- Automation can go against the rules of Roblox or the game. Use it at your own risk.

## Retraining the token finder

`learn/` holds the labels and scripts: `keys.py`, `spread.py`, `merge.py`, `train_finder.py`, `evaluate.py`. Training needs PyTorch. The app does not.

Routes, cannon timing and the Beesmas stops follow Natro Macro (GPL-3.0). This project is GPL-3.0 as well, see LICENSE.
