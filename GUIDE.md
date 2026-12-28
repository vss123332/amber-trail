# Amber Trail 5.7.4 • Pine Tree Forest

Close any older Amber Trail window first. Both would react to F8.

## Start

1. In Bee Swarm, stand on your own hive pad or in Pine Tree Forest. Close menus and chat.
2. Press **Start** or **F8**. Press F8 again to stop. Switching windows stops it too.

Each trip: red cannon, glide to Pine Tree Forest, gather in the middle, blue cannon and glide home, make honey, repeat. The macro moves the camera itself, so leave the right mouse button alone. If you do turn the camera, it lines it up again.

**Resetting or dying deletes the pollen you carry.** The macro resets only with an empty bag, or as a last resort when it cannot get home. "Bags lost" counts those.

**How it knows where it is:** the macro compares the view with a built-in map of Pine Tree Forest and the ground around it. That gives the place and the camera direction, by day and night, also over harvested ground and in the pumpkin field next door. When a wall or a tree hides everything, it walks out from under it first.

**Your hive:** after joining a server the macro follows one of the red beams to a free hive and claims it, also with pollen in the backpack. After the first trip it remembers where the hive is and walks straight there.

## Pages

- **Run**: the current step, the backpack and the counters.
- **Pattern**: pick a pattern, or draw a line on the field and save it. Patterns are small Python files (`pattern = [(east, north), ...]` in tiles from the middle), read as data and never executed. Import and export share them. *Free* collects tokens anywhere, *Near the line* leaves it for at most 4 tiles, *Line only* ignores tokens. The white dashed box is where the macro can track its position.
- **Slots**: *Scan hotbar* reads your seven items from the game. Choose per slot: off, on arrival, every so often in the field, or at the hive. Before each press the macro checks that the same item is still there. Slots use up your items.
- **Console**: every check and move as text, for example *Resetting character*, *Checking hive direction*, *Token seen, 2.3 tiles away*. While the macro runs, a small copy lies over the bottom left of the game. It takes no clicks and Windows leaves it out of screen captures, so the macro does not see it (your own recordings will not show it either). *Copy* puts the last 1000 lines on the clipboard.
- **Item markers** (switch on the Console page): rings on the game show the items the macro sees, a pink ring and line the one it walks to.
- **F7** shows and hides the app over the running game. Opening it from the taskbar works too. The game keeps the keyboard, so typing in the app needs a stopped run. While the pointer is on the app the tool stops swinging; 3 seconds after you leave the mouse alone the macro takes it back.
- **Discord**: posts your progress to a channel. In Discord, open the settings of a channel on your own server, then Integrations, Webhooks, New Webhook, Copy Webhook URL. In the app press *Paste link*, then *Send test*. Each trip gets one message that updates every 30 seconds; problems and the end of a run get their own. Every hour, and at the end of a run of 5 minutes or more, comes a report with graphs: honey per second, backpack, tokens and activity. *Include screenshots* adds a picture of the game window to each report; chat and player names can be visible in it. The link is stored unencrypted in `%LOCALAPPDATA%\AmberTrail\run.json`. Anyone who has it can post in that channel, so do not share that file.
- **Discord, Commands**: slash commands in your own server, for example `/progress` (updates itself for 10 minutes), `/calculate`, `/goal 2B`, `/graph` or `/screenshot`. This needs a bot of your own, because a webhook can only send. On the Discord developer site: New Application, then Bot, Reset Token, Copy. In the app: *Paste token*, then *Add bot*. The token is stored encrypted for your Windows account. Commands work while the app is open on the computer. Everyone in the server can ask for numbers and pictures; only the owner of the bot can use `/start`, `/stop`, `/finish`, `/returnat`, `/pattern`. All commands: `/progress`, `/calculate`, `/honey`, `/backpack`, `/goal`, `/stats`, `/trips`, `/graph`, `/screenshot`, `/console`, `/settings`, `/start`, `/stop`, `/finish`, `/returnat`, `/pattern`, `/help`.
- **Settings, Extra stops** (off at first): between trips, with an empty backpack, walks to the Blueberry Dispenser every 4 hours, the Honey Wreath every 30 minutes, the Gingerbread House every 2 hours and the Candles every 4 hours, and comes back with a reset. What the game has not unlocked for you yet is skipped and tried again later.
- **Settings**: when to return, walking speed, glider, and the classic tools.
- **Look**: six themes and three slot shapes.

## Limits

- Players without a glider: the walking route does not reach the field yet.
- It does not tell token types apart, reconnect after a disconnect, or avoid monsters.
- The game window must be large. It was tested at 2560x1440 only.
- F9 also stops, but it is the Roblox developer console key. The app closes the console again.
- Automation can go against the rules of Roblox or the game. Use it at your own risk.

## Retraining the token finder

`learn/` holds the labels and scripts: `keys.py`, `spread.py`, `merge.py`, `train_finder.py`, `evaluate.py`. Training needs PyTorch. The app does not.

Routes, cannon timing and the Beesmas stops follow Natro Macro (GPL-3.0). This project is GPL-3.0 as well, see LICENSE.
