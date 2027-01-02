# Changelog

What changed, and which problems it solved. Problems are described the way players saw them.

## Open problems

- **Red Field Booster.** In the last live test 0 of 3 trips arrived. Since 6.2.1 it takes another way, which has only been tested in a simulation.
- **A bag can still get lost.** In the 8 hour run of 6.4.3 it was 2 bags against 66 honey trips.
- **Some tokens are not tokens.** Pollen numbers and bees still get mistaken for one now and then, and the macro walks there for nothing.
- **Impale, Summon Frog, Inflate Balloon and White Boost** were learned mostly from drawn icons, so their names are less reliable.
- **Some fields are harder to recognise**: Strawberry and Rose often need several looks. Clover, Bamboo, Mushroom, Stump and Coconut cannot be farmed yet.
- **Other screens** are tested with recorded pictures at 13 sizes and display scales, and played only at 2560 × 1440.
- **No glider:** the walking route does not reach the field.
- **Royal Jelly Dispenser, Stockings, Feast, Snow Machine, Samovar, Lid Art and Gummy Beacon:** routes from Natro Macro are in the code, but do not arrive yet.
- **The way to the Blender** is not known yet, so there is no crafting.

## 6.5.0

- **"It does not work on my screen."** Roblox draws its bars and buttons larger when Windows uses a display scale of 125% or 150%, as most laptops do. The macro looked for them at the size they have at 100%. Now it asks Windows, checks the answer with the pollen bar, and reads and clicks at the right size.
- **Every screen shape.** On a screen that is too small for the dashboard, the game gets a window of its own. On 4:3 and 5:4 screens it becomes a 16:9 window.
- **Settings, Window**: choose the size of the game, or *Automatic*.
- **"Roblox was minimised and the run ended."** The game now comes back by itself at the right size. You can switch that off.

This was tested with recorded pictures and a stand-in window, not in the game at those sizes yet.

## 6.4.4

This release contains everything from 6.3 and 6.4. Version 6.4.3 ran for 8 hours in the game: 66 honey trips, about 15,500 tokens (roughly half of them proven), 2 bags lost. Then the game moved the player to another server, and it could not find its hive. That is fixed in 6.4.4, tested with the recorded pictures and a simulation, not in the game yet.

- **"It stopped with Hive prompt not found after respawn."** The game can move you to another server without a Disconnected box. The macro now notices its loading page, and takes a free hive there. It also looks for a free hive before it gives up a full bag.
- **Knows tokens by name.** 32 kinds, learned from real pictures of the game. On recordings it never learned from, 92% of the names were right from one look, and 96% when it was sure.
- **Every token is followed** from the first sight to the end: on the way, collected, or gone. Collected counts as *proven* only when a buff icon in the game shows it; everything else is *possibly collected*.
- **Names over the game**, with a colour for each state: green known, gold top of your list, cyan going there, orange not sure, red out of reach.
- **Tokens page**: your order or *Automatic*, a *Collected* page with numbers and graphs, and a *Book* of all kinds. Click a picture with a wrong name to teach it.
- **"It keeps losing its place in the small window."** The masks for the game's own display were made for the full screen. In the first 5 minutes of gathering, 6.4.1 lost its place 4 times and 6.4.3 once.
- **Discord reports** list the kinds of tokens.

## 6.3.1

- **Reconnects** after a lost connection, 20 idle minutes or a server shutdown, and takes a new hive. Never when you joined from another device, and never after a kick. Tested with simulated disconnects only.
- **Keeps the last minute before a problem** as small pictures with a report. The 30 newest are kept, on your computer only.
- **Polar Bear** was missed 3 times out of 3, because the flight ends too far north. It walks back to the fence now.
- Snowbear is known as a creature to keep away from.

## 6.2.1

The first public release since 5.7.4. It contains everything from 5.8 to 6.2.

- **The game sits inside a full-screen dashboard**, with the backpack, console and map around it. F7 makes it larger. Window mode is still there.
- **Keys only reach the game.** When another window comes to the front the macro lets go of everything, and goes on when the game is back.
- **"The quest log did not open."** In the smaller game window the quest list is shorter, so the macro did not see that it was open. The list stayed over the field and hid it. Fixed, tested with recorded pictures, not in a live run yet.
- **Booster and Navigation pages**: the way to the Red Field Booster as steps that are checked one by one. Failed trips are kept with pictures. Experimental, see above.

## 6.1

- **Dodges creatures.** It reads their name plates, follows them and steps aside while gathering.

## 6.0

- **New window**, with a honeycomb that fills like your backpack.
- **"It keeps searching for its place."** Fields are now recognised by comparing edges, planks, fences and flowers with a map of 15 fields. In the first live runs searching fell from 30% to under 1% of the time in the field.
- **AI Vision** shows what the macro sees, how sure it is, and why. **Statistics** keeps every session.
- Pause and resume with F6. When a boss defeats the character, that field is left alone for 15 minutes.

## 5.10

- **Choose a field**: twelve to pick from.
- Token pictures on the Tokens page.

## 5.9

- **Quests page** with a switch for each quest, and Spirit Bear as the fourth bear.
- **Token order**: 15 kinds, sorted by you.

## 5.8

- **Quests**: reads the quest log, gathers in the right fields and hands in.
- **"It runs past the blue cannon and falls."** With speed buffs the character runs twice as fast. The macro now measures the speed and brakes in time.

## 5.7.4

- Claims a free hive by following the red beam the game draws, also with pollen in the backpack.
- Extra stops: Blueberry Dispenser, Honey Wreath, Gingerbread House, Candles.

## 5.7.0

- **"It gets lost in the middle of gathering."** Some buffs widen the camera's view by 10 to 20 percent, so every distance looked wrong. The macro now finds the factor on its map and corrects each picture.
- **"It walks past every hive on each trip."** It remembers the way from the landing spot and goes straight there, about 13 seconds faster.
- Discord slash commands with a bot of your own.

## 5.6.0

- **"Blue cannon pad out of sight, the pollen in this bag is lost."** With speed buffs the jump onto the cannon platform carried the character over its far edge. The key is now released in the air.

## 5.5.0

- **"Field out of sight."** Harvested ground looks like snow, so the field edges were misread, by up to 20 tiles. In one run 11 of 11 bags were lost. Edges were replaced by a map of the whole area. In the recordings of that run, the longest time without a known position fell from 11.9 to 2.1 seconds.

## 5.4.1

- **"At 80 to 90 percent it just resets."** Counted steps ran past the blue cannon, and the pollen bar was read as empty near 70 percent. The cannon is now approached by sight, and the bar is read at a fixed place.

## 5.4.0

- **"After I use the mouse it stops hitting flowers."** The tool is picked up again once the mouse is left alone.
- Item rings on the game, the app over the running game with F7, hourly Discord reports with graphs.
