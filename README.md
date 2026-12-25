# Void Squadron

A pixel-art space shooter by **dethdatgamer** (Deth Media), written in Python with pygame.

![Deth Media splash](images/splash.png)

## About the game

Build your ship in the hangar, pick a pilot, and fly from galaxy to galaxy under real constellations.

- Cockpit battles with bosses, abilities and a skill tree
- Wormholes with a trade ship, and risky dark holes and voids
- Planet landings, both top-down and side-scrolling
- Collect artifacts to call in the Starbreaker robot
- Keyboard, controller and touch controls

This repository holds two versions:

| Folder | Game |
|---|---|
| `void-squadron` | The original game |
| `royal-rescue` | A version where you free captured princesses from the planet bosses and fly them home |

## About the maker

**dethdatgamer** is the creator of Void Squadron and the person behind Deth Media. The game's code and art were made with help from an AI assistant (Claude).

## Controls (keyboard)

| Key | Action |
|---|---|
| Arrows | Move |
| Space | Fire |
| Z X C V B N | Abilities |
| T | Skill tree |
| I | Open or shut the status box |
| Up / Down | Enter a portal / land |
| J | Jump (side-scroller) |
| K | Save |
| G | Starbreaker |
| W | Leave a wormhole |
| Esc | Settings |

## Play from source

```
pip install pygame-ce
cd void-squadron
python void_squadron.py
```

## Install on Linux

```
bash void-squadron/install.sh
bash royal-rescue/install.sh
```

This builds the game and adds it to your app launcher.

## Builds

Each push builds both games for Windows, Linux and Android. Open **Actions**, choose the latest run and download the files under **Artifacts**.
