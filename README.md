# Void Squadron

A pixel-art space shooter by **dethdatgamer** (Deth Media), written in Python with pygame.

## Preview

![Gameplay preview](media/preview.gif)

[Watch the full video](media/preview.mp4) (no sound)

| Cockpit | Boss fight | The void |
|---|---|---|
| ![Cockpit](media/cockpit.png) | ![Boss fight](media/boss.png) | ![The void monster](media/void.png) |

| Crystal Swarm | Survival | Caverns |
|---|---|---|
| ![Crystal Swarm](media/swarm.png) | ![Survival](media/survival.png) | ![Caverns](media/caverns.png) |

| Studio splash | Royal Rescue |
|---|---|
| ![Deth Media splash](media/splash.png) | ![Royal Rescue](media/rescue.png) |

## About the game

Build your ship in the hangar, pick a pilot and fight from galaxy to galaxy under real constellations. You fly from inside the cockpit, land on planets to explore on foot, and risk tears in space for bigger rewards.

**In space**
- Six galaxies, with a boss every third level
- Six abilities: triple shot, slow, shield, light beam, tracking missiles and a clone
- A skill tree, extra lives, auto-save and a top ten score list
- Wormholes with hidden power-ups and a trade ship

**Danger zones**
- **Voids:** Crystal Swarm, Comet Wasps, survival or an infected boss. Three hits ends your run.
- **Dark holes:** harder planet rounds with bonus loot

**On the ground**
- Top-down adventures and side-scrolling caverns, each cavern guarded by a boss
- Four pilots, each with a special move that hits cavern bosses hard
- Collect three artifacts to call in the Starbreaker robot

**Also**
- Original music made by the game, or play your own songs
- Keyboard, controller and touch controls
- Full screen, windowed and hybrid display, with volume and resolution settings

## Two versions

| Folder | Game |
|---|---|
| `void-squadron` | The original game |
| `royal-rescue` | Free captured princesses from the cavern bosses and fly them home |

## Install on Linux

One command downloads the game, builds it and adds it to your app launcher. Run it again to update.

**First time only:** install the tools. This example is for Arch and CachyOS. No GitHub account or sign-in is needed when the repository is public.

```bash
sudo pacman -S --needed git python binutils
```

**Void Squadron**

```bash
test -d ~/deth-build/.git && git -C ~/deth-build pull || git clone https://github.com/dethgaming589/void-squadron.git ~/deth-build && bash ~/deth-build/void-squadron/install.sh
```

**Royal Rescue (from its own repository)**

```bash
test -d ~/royal-rescue/.git && git -C ~/royal-rescue pull || git clone https://github.com/dethgaming589/royal-rescue.git ~/royal-rescue && bash ~/royal-rescue/install.sh
```

The first build needs an internet connection and takes a few minutes.

## Extract and install a downloaded build

If you downloaded the Linux build (from **Actions**, under **Artifacts**) into your Downloads folder, one command finds the newest one, extracts it into a new folder and installs it. It works with the `.zip` or the `.tar.gz`.

**Void Squadron**

```bash
bash -c 'set -e; cd ~/Downloads; f=$(ls -t VoidSquadron-linux*.zip VoidSquadron-linux*.tar.gz 2>/dev/null | head -n 1); [ -n "$f" ] || { echo "No VoidSquadron-linux file in Downloads"; exit 1; }; d=$(mktemp -d VoidSquadron.XXXX); case "$f" in *.zip) unzip -q "$f" -d "$d"; tar -xzf "$d"/*.tar.gz -C "$d";; *) tar -xzf "$f" -C "$d";; esac; bash "$d"/VoidSquadron/install.sh'
```

**Royal Rescue**

```bash
bash -c 'set -e; cd ~/Downloads; f=$(ls -t RoyalRescue-linux*.zip RoyalRescue-linux*.tar.gz 2>/dev/null | head -n 1); [ -n "$f" ] || { echo "No RoyalRescue-linux file in Downloads"; exit 1; }; d=$(mktemp -d RoyalRescue.XXXX); case "$f" in *.zip) unzip -q "$f" -d "$d"; tar -xzf "$d"/*.tar.gz -C "$d";; *) tar -xzf "$f" -C "$d";; esac; bash "$d"/RoyalRescue/install.sh'
```

## Run from the terminal

After installing, type the game's command:

**Void Squadron**

```bash
voidsquadron
```

**Royal Rescue**

```bash
royalrescue
```

If your terminal says the command is not found, use the full path, for example `~/.local/bin/voidsquadron`. In fish, `fish_add_path ~/.local/bin` fixes it for good.

If you installed before this command existed, run the install command again.

## Play from source

```
pip install pygame-ce
cd void-squadron
python void_squadron.py
```

For Royal Rescue, run `python royal_rescue.py` inside `royal-rescue`.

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
| J | Jump (side-scroller) |
| K | Save |
| G | Starbreaker |
| E | Leave a wormhole |
| 6 7 8 (hangar) | Change ship gun, gun mod and beam color |
| 9 (hangar) | Change your character's gun |
| Esc | Settings |
| V (in Settings) | Turn screen shake on or off |

## Mouse and custom controls

- **Mouse:** click the left button to shoot at the cursor. Hold the right button to move toward it. A right click also enters portals and lands, and in side-scroll mode a right click above your head jumps. You can click the title screen, hangar, skill tree and shop.
- **Change controls:** open Settings and press **5**. Pick the Keyboard or Controller tab, choose an action, then press its new key or button. **Reset to defaults** undoes your changes.

## Guns and hits

- Nine guns for your ship and your character, each with its own shooting style and reload.
- Each gun has its own sound, muzzle flash, shell casings, smoke and impacts. Heavy guns kick the view.
- In flight, the whole picture shakes when you take a hit, and Settings can switch that off. The top-down and side-scroll areas never shake.

## AMD FSR and NVIDIA Image Scaling (Linux, optional)

[gamescope](https://github.com/ValveSoftware/gamescope) can upscale the game. Install the game first, then gamescope (Arch / CachyOS):

```bash
sudo pacman -S gamescope
gamescope -w 1280 -h 720 -W 1920 -H 1080 -F fsr -f -- ~/.local/bin/voidsquadron
```

- `-w` and `-h` are the size the game draws at. `-W` and `-H` are your screen's size.
- Use `-F nis` for NVIDIA Image Scaling, or `-F pixel` for sharper pixel art.
- Intel XeSS and NVIDIA DLSS are not supported.

## How to remove

### Linux

**This permanently deletes your saves, scores and settings.** If you added songs to a `my_music` folder inside the game's folder, copy them somewhere else first.

**Void Squadron**

```bash
rm -rf ~/.local/share/VoidSquadron
rm -f ~/.local/share/applications/VoidSquadron.desktop
rm -f ~/.local/bin/voidsquadron
```

**Royal Rescue**

```bash
rm -rf ~/.local/share/RoyalRescue
rm -f ~/.local/share/applications/RoyalRescue.desktop
rm -f ~/.local/bin/royalrescue
```

These commands remove a game installed with `install.sh`. Log out and back in if it still shows in your app launcher. You can also delete the files you downloaded or cloned.

### Windows

Delete the folder holding the game's `.exe`. Your saves are in that folder, so copy out anything you want to keep first.

### Android

Press and hold the app icon, then choose **Uninstall**. This erases its saved progress.

## Builds

Each push builds both games for Windows, Linux and Android. Open **Actions**, choose the latest run and download the files under **Artifacts**.

## About the maker

**dethdatgamer** is the creator of Void Squadron and the person behind Deth Media. The game's code and art were made with help from an AI assistant (Claude).
