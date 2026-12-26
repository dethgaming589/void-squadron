# Void Squadron

A pixel-art space shooter by **dethdatgamer** (Deth Media), written in Python with pygame.

## Preview

![Gameplay preview](media/preview.gif)

[Watch the full video](media/preview.mp4) (no sound)

| Cockpit | Boss fight | The void |
|---|---|---|
| ![Cockpit](media/cockpit.png) | ![Boss fight](media/boss.png) | ![The void](media/void.png) |

| Crystal Swarm | Survival | Hangar |
|---|---|---|
| ![Crystal Swarm](media/swarm.png) | ![Survival](media/survival.png) | ![Hangar](media/hangar.png) |

| Caverns | Studio splash |
|---|---|
| ![Caverns](media/caverns.png) | ![Studio splash](media/splash.png) |

### 39 playable characters

![The playable characters](media/characters.png)

### Skill tree

<img src="media/skills.png" alt="Skill tree" width="300">

## About the game

Build your ship in the hangar, pick a pilot and fight from galaxy to galaxy under real constellations. You fly from inside the cockpit, land on planets to explore on foot, and risk tears in space for bigger rewards.

**In space**
- A holographic star map on the dashboard showing the current constellation
- Die in a void or a dark hole and you get an arcade-style game over: your save is erased and you start again at level 1
- Six galaxies, with a boss every third level
- Six abilities: triple shot, slow, shield, light beam, tracking missiles and a clone
- A 72-skill tree, extra lives, auto-save and a top ten score list
- Wormholes with hidden power-ups and a trade ship

**Danger zones**
- **Voids:** Crystal Swarm, Comet Wasps, survival or an infected boss. Three hits ends your run.
- **Dark holes:** harder planet rounds with bonus loot, where dying ends your run

**On the ground**
- Top-down adventures and side-scrolling caverns, each cavern guarded by a boss
- 39 characters, each with one of four special moves that hit cavern bosses hard
- Collect three artifacts to call in the Starbreaker robot

**Also**
- Save from Settings and you return to Settings afterwards
- Bigger magazines and faster reloads from the trade ship
- Button pictures, for keyboard or controller, in the cockpit, menus and every on-screen prompt, switching to match whatever you used last
- A song picker in Settings
- Original music made by the game, including dubstep, rock and techno loops, or play your own songs
- Keyboard, controller and touch controls
- Full screen, windowed and hybrid display, with volume and resolution settings

## Install on Linux

One command downloads the game, builds it and adds it to your app launcher. Run it again to update.

**First time only:** install the tools. This example is for Arch and CachyOS. No GitHub account or sign-in is needed when the repository is public.

```bash
sudo pacman -S --needed git python binutils
```

```bash
test -d ~/deth-build/.git && git -C ~/deth-build pull || git clone https://github.com/dethgaming589/void-squadron.git ~/deth-build && bash ~/deth-build/void-squadron/install.sh
```

The first build needs an internet connection and takes a few minutes.

## Extract and install a downloaded build

If you downloaded the Linux build (from **Actions**, under **Artifacts**) into your Downloads folder, one command finds the newest one, extracts it into a new folder and installs it. It works with the `.zip` or the `.tar.gz`.

```bash
bash -c 'set -e; cd ~/Downloads; f=$(ls -t VoidSquadron-linux*.zip VoidSquadron-linux*.tar.gz 2>/dev/null | head -n 1); [ -n "$f" ] || { echo "No VoidSquadron-linux file in Downloads"; exit 1; }; d=$(mktemp -d VoidSquadron.XXXX); case "$f" in *.zip) unzip -q "$f" -d "$d"; tar -xzf "$d"/*.tar.gz -C "$d";; *) tar -xzf "$f" -C "$d";; esac; bash "$d"/VoidSquadron/install.sh'
```

## Run from the terminal

After installing, type the game's command:

```bash
voidsquadron
```

If your terminal says the command is not found, use the full path, for example `~/.local/bin/voidsquadron`. In fish, `fish_add_path ~/.local/bin` fixes it for good.

If you installed before this command existed, run the install command again.

## Play from source

```
pip install pygame-ce
cd void-squadron
python void_squadron.py
```

## Controls (keyboard)

| Key | Action |
|---|---|
| W A S D or arrows | Move |
| Space | Fire (tap for pistols and other one-shot guns, hold for automatics) |
| R | Reload |
| Z X C V B N | Abilities (on foot: Z special, X dash, C heal) |
| T | Skill tree |
| I | Open or shut the status box |
| Up / Down | Enter a portal / land |
| W or J | Jump (side-scroller) |
| K | Save |
| G | Starbreaker |
| E | Leave a wormhole |
| 6 7 8 (hangar) | Change ship gun, gun mod and beam color |
| 9 (hangar) | Change your character's gun |
| Esc | Settings |
| V (in Settings) | Turn screen shake on or off |
| P (in Settings) | Change the upscaler |

## On an Android phone

Open the latest run under **Actions** and, under **Artifacts**, download **VoidSquadron.apk**. It is the app itself, with no zip to open. If an older copy is installed, uninstall it first, because each build is signed differently. Turn the phone upright or sideways: the game fits the whole screen either way (your phone's auto-rotate must be on). Tap menus directly, or use the buttons on the glass.

![The game on an Android phone, upright and sideways](media/phone.png)

## Mouse and custom controls

- **Arrow keys and D-pad:** you can give them any job in **Settings**, **Change keys and buttons**. Until you do, they move. The stick always moves, and menus always follow the arrows and D-pad.
- **Mouse:** click the left button to shoot at the cursor. Hold the right button to move toward it. A right click also enters portals and lands, and in side-scroll mode a right click above your head jumps. You can click the title screen, hangar, skill tree and shop.
- **Change controls:** open Settings and press **5**. Pick the Keyboard or Controller tab, choose an action, then press its new key or button. **Reset to defaults** undoes your changes.

<img src="media/controls.png" alt="The controls page, where keys and buttons are changed" width="420">

## Guns and hits

- Nine guns for your ship and your character, each with its own shooting style and reload.
- Each gun has its own sound, muzzle flash, shell casings, smoke and impacts. Heavy guns kick the view.
- In flight, the whole picture shakes when you take a hit, and Settings can switch that off. The top-down and side-scroll areas never shake.

## Trade ship upgrades

Inside a wormhole, fly under the trade ship and press Up to shop. Two upgrades last for the whole run and can each be bought three times:

| Item | Credits | Effect on your ship's gun |
|---|---|---|
| Bigger ammo mags | 35 | Half a magazine more per level, for every gun that uses ammo |
| Faster reload | 30 | 20% shorter reload per level |

The laser never needs ammo, so neither upgrade changes it.

## Upscaler

Press **P** in Settings, or click the **Upscaler** line, to choose how the picture grows to fill your screen. It works on every system.

| Choice | Look |
|---|---|
| Sharp | Hard-edged pixels (the default, and the fastest) |
| Even pixels | Sharp, with pixels of equal width. Uses the most processing |
| Smooth | Soft edges |
| Pixel art | Rounds off stair steps (Scale2x) |
| AMD FSR | Linux only. Uses AMD FSR 1 through gamescope. Also works on Intel and NVIDIA graphics |
| NVIDIA NIS | Linux only. Uses NVIDIA Image Scaling through gamescope |

For the last two, install gamescope (`sudo pacman -S gamescope` on Arch and CachyOS), choose one, then quit and start the game again. The game draws at two thirds of your screen's size and gamescope scales it up. Intel XeSS and NVIDIA DLSS cannot work with this game.

It makes no difference in a window no larger than the game.

## AMD FSR and NVIDIA Image Scaling (Linux, optional)

[gamescope](https://github.com/ValveSoftware/gamescope) can upscale the game. Install the game first, then gamescope (Arch / CachyOS):

```bash
sudo pacman -S gamescope
gamescope -w 1280 -h 720 -W 1920 -H 1080 -F fsr -f -- ~/.local/bin/voidsquadron
```

- `-w` and `-h` are the size the game draws at. `-W` and `-H` are your screen's size.
- Use `-F nis` for NVIDIA Image Scaling, or `-F pixel` for sharper pixel art.
- Intel XeSS and NVIDIA DLSS are not supported.

## Top scores

| High score list | Initials with a controller |
|---|---|
| ![High score list](media/highscores.png) | ![Initials](media/initials.png) |

The top ten are saved automatically while you play, in `scores/void_top_scores.json` inside the game's folder. On Linux that is `~/.local/share/VoidSquadron/scores/` after using `install.sh`.

The list shows after every game over. To look at it any time, open **Settings** and choose **High scores** (**H**).

When a run makes the top ten, you put in three initials, arcade style. Up and down change the letter, left and right move, and a keyboard can simply type them. With a controller, a virtual keyboard comes up instead: the D-pad moves, the bottom button types, the right button deletes and Start finishes. Scores without initials show `player_name` from the settings file (`dethdatgamer`).

## How to remove

### Linux

**This permanently deletes your saves, scores and settings.** If you added songs to a `my_music` folder inside the game's folder, copy them somewhere else first.

```bash
rm -rf ~/.local/share/VoidSquadron
rm -f ~/.local/share/applications/VoidSquadron.desktop
rm -f ~/.local/bin/voidsquadron
```

These commands remove a game installed with `install.sh`. Log out and back in if it still shows in your app launcher. You can also delete the files you downloaded or cloned.

### Windows

Delete the folder holding the game's `.exe`. Your saves are in that folder, so copy out anything you want to keep first.

### Android

Press and hold the app icon, then choose **Uninstall**. This erases its saved progress.

## Builds

Each push builds the game for Windows, Linux and Android. Open **Actions**, choose the latest run and download the files under **Artifacts**.

## About the maker

**dethdatgamer** is the creator of Void Squadron and the person behind Deth Media. The game's code and art were made with help from an AI assistant (Claude).

## Screen resolution

In **Settings**, press **8** to step through the resolutions until you see **1920x1080**. The game keeps its own tall picture: in **Full screen** it is stretched to fill the screen, and in **Windowed** it has bars at the sides.

## Choosing the music

In Settings, open **My music** and pick **Choose a song**. Leave it on **Game picks**, stick to one style (dubstep, rock, techno or classic), or choose any single song.

![The My music menu](media/music.png)

Press **2** (**Next song**) in **My music** to skip ahead. It works with the game's songs and your own.

Each game song plays for about a minute, then moves on to the next one. If you chose a single song, it plays again.

The level music also changes when you reach a new level. To stop that, turn on **Keep song** (press **5** in **My music**): songs then change only when they end. Bosses and survival rounds still play their own music.
