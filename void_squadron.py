import array
import json
import math
import os
import random
import sys
import pygame
from pygame._sdl2 import controller

# 1. Setup
pygame.init()
WIDTH, HEIGHT = 600, 700
screen = pygame.Surface((WIDTH, HEIGHT))  # the game draws here, then it is shown in the window

# ---- Device detection, touch buttons and settings ----
ON_PHONE = (hasattr(sys, "getandroidapilevel") or "ANDROID_ARGUMENT" in os.environ
            or "ANDROID_ROOT" in os.environ or sys.platform == "ios")
PANEL = 300  # height of the touch button area under the game
MODES = ["Auto", "Touch", "Keyboard"]
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "void_settings.json")
settings = {"controls": "Auto", "music": True, "sound": True, "pad_type": "Auto", "binds": {}}
try:
    with open(SETTINGS_FILE) as file:
        settings.update(json.load(file))
except (OSError, ValueError):
    pass  # first run, or an unreadable file: use the defaults

real_get, real_pressed, real_flip = pygame.event.get, pygame.key.get_pressed, pygame.display.flip
fingers = {}          # which key each finger is holding down
saw_touch = False     # set when a computer turns out to have a touchscreen
window = None

# (label, key, rectangle inside the button area)
BUTTONS = [(str(i + 1), pygame.K_1 + i, pygame.Rect(3 + i * 66, 4, 62, 50)) for i in range(9)]
BUTTONS += [(c, getattr(pygame, "K_" + c.lower()), pygame.Rect(3 + i * 100, 60, 94, 54)) for i, c in enumerate("ZXCVBN")]
BUTTONS += [("UP", pygame.K_UP, pygame.Rect(78, 120, 68, 58)), ("LEFT", pygame.K_LEFT, pygame.Rect(6, 180, 68, 58)),
            ("RIGHT", pygame.K_RIGHT, pygame.Rect(150, 180, 68, 58)), ("DOWN", pygame.K_DOWN, pygame.Rect(78, 238, 68, 58))]
BUTTONS += [("T", pygame.K_t, pygame.Rect(236, 122, 78, 54)), ("TAB", pygame.K_TAB, pygame.Rect(320, 122, 78, 54)),
            ("OK", pygame.K_RETURN, pygame.Rect(236, 182, 162, 54)), ("R", pygame.K_r, pygame.Rect(236, 242, 50, 54)),
            ("H", pygame.K_h, pygame.Rect(292, 242, 50, 54)), ("SET", pygame.K_ESCAPE, pygame.Rect(348, 242, 50, 54))]
BUTTONS += [("FIRE", pygame.K_SPACE, pygame.Rect(420, 130, 164, 160))]


def touch_mode():
    if settings["controls"] == "Auto":
        return ON_PHONE or saw_touch
    return settings["controls"] == "Touch"


def open_window():
    global window
    size = (WIDTH, HEIGHT + PANEL if touch_mode() else HEIGHT)
    window = pygame.display.set_mode(size, pygame.SCALED | pygame.FULLSCREEN if ON_PHONE else 0)


def show():
    """Put the game, and the buttons if needed, on the real window."""
    window.fill((0, 0, 0))
    window.blit(screen, (0, 0))
    if touch_mode():
        small = pygame.font.Font(None, 30)
        for label, key, rect in BUTTONS:
            area = rect.move(0, HEIGHT)
            pygame.draw.rect(window, (90, 120, 200) if key in fingers.values() else (40, 45, 70), area, border_radius=12)
            pygame.draw.rect(window, (150, 170, 230), area, 2, border_radius=12)
            text = small.render(label, True, (255, 255, 255))
            window.blit(text, text.get_rect(center=area.center))
    real_flip()


def button_at(x, y):
    return next((key for _, key, rect in BUTTONS if rect.collidepoint(x, y - HEIGHT)), None)


# ---- Controllers: PlayStation, Xbox and generic ----
controller.init()
PAD_TYPES = ["Auto", "PlayStation", "Xbox", "Generic"]
ACTIONS = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "Back", "Start"]  # names used inside the code
BUTTON_NAMES = {
    "PlayStation": ["Cross", "Circle", "Square", "Triangle", "L1", "R1", "L2", "R2", "Share", "Options"],
    "Xbox": ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "View", "Menu"],
    "Generic": ["Button 1", "Button 2", "Button 3", "Button 4", "L1", "R1", "L2", "R2", "Select", "Start"],
}
# which physical button does what, before any custom setup ("b" = button, "a" = trigger axis)
STANDARD = dict(zip(["b0", "b1", "b2", "b3", "b9", "b10", "a4", "a5", "b4", "b6"], ACTIONS))
RAW = dict(zip([f"b{i}" for i in range(10)], ACTIONS))  # for pads SDL does not recognise
ARROWS = {"UP": [pygame.K_UP], "DOWN": [pygame.K_DOWN], "LEFT": [pygame.K_LEFT], "RIGHT": [pygame.K_RIGHT]}
PLAY_MAP = dict(ARROWS, A=[pygame.K_SPACE, pygame.K_RETURN], B=[pygame.K_UP, pygame.K_r], X=[pygame.K_z],
                Y=[pygame.K_x, pygame.K_h], LB=[pygame.K_c], RB=[pygame.K_v], LT=[pygame.K_b], RT=[pygame.K_n],
                Back=[pygame.K_t], Start=[pygame.K_ESCAPE])
HANGAR_MAP = dict(ARROWS, X=[pygame.K_1], Y=[pygame.K_2], B=[pygame.K_3], LB=[pygame.K_4],
                  A=[pygame.K_RETURN], Start=[pygame.K_ESCAPE])
pads = {}  # connected controllers
tree_cursor = 0


def add_pad(index):
    if controller.is_controller(index):
        device = controller.Controller(index)
        pads[device.as_joystick().get_instance_id()] = {"device": device, "raw": False, "name": device.name}
    else:
        device = pygame.joystick.Joystick(index)
        pads[device.get_instance_id()] = {"device": device, "raw": True, "name": device.get_name()}


def pad_type():
    if settings["pad_type"] != "Auto":
        return settings["pad_type"]
    names = " ".join(pad["name"].lower() for pad in pads.values())
    if any(word in names for word in ("sony", "playstation", "ps3", "ps4", "ps5", "dualshock", "dualsense")):
        return "PlayStation"
    if "xbox" in names or "x-box" in names or "xinput" in names:
        return "Xbox"
    return "Generic"


def pad_binds(raw):
    kind = "raw" if raw else "standard"
    return settings["binds"].get(kind) or (RAW if raw else STANDARD)


def pad_inputs(event):
    """Turn a controller event into (pad id, [(physical code, pressed)]), or None."""
    types = (pygame.CONTROLLERBUTTONDOWN, pygame.CONTROLLERBUTTONUP, pygame.CONTROLLERAXISMOTION,
             pygame.JOYBUTTONDOWN, pygame.JOYBUTTONUP, pygame.JOYAXISMOTION, pygame.JOYHATMOTION)
    if event.type not in types:
        return None
    pad = pads.get(event.instance_id)
    raw = event.type in types[3:]
    if pad is None or pad["raw"] != raw:
        return event.instance_id, []  # a recognised pad also sends raw events: ignore those
    if event.type == pygame.JOYHATMOTION:
        x, y = event.value
        return event.instance_id, [("LEFT", x < 0), ("RIGHT", x > 0), ("UP", y > 0), ("DOWN", y < 0)]
    if event.type in (pygame.CONTROLLERAXISMOTION, pygame.JOYAXISMOTION):
        value = event.value if raw else event.value / 32767
        if event.axis == 0:
            return event.instance_id, [("LEFT", value < -0.5), ("RIGHT", value > 0.5)]
        if event.axis == 1:
            return event.instance_id, [("UP", value < -0.5), ("DOWN", value > 0.5)]
        return event.instance_id, [(f"a{event.axis}", value > 0.5)]
    down = event.type in (pygame.CONTROLLERBUTTONDOWN, pygame.JOYBUTTONDOWN)
    dpad = {11: "UP", 12: "DOWN", 13: "LEFT", 14: "RIGHT"}
    if not raw and event.button in dpad:
        return event.instance_id, [(dpad[event.button], down)]
    return event.instance_id, [(f"b{event.button}", down)]


def pad_press(iid, code, down):
    """Press or release the keyboard keys that match a controller input."""
    global tree_cursor
    source = ("pad", iid, code)
    held = [k for k in fingers if isinstance(k, tuple) and k[:3] == source]
    if not down:
        for k in held:
            del fingers[k]
        return []
    if held:
        return []  # already held
    action = code if code in ARROWS else pad_binds(pads[iid]["raw"]).get(code)
    if globals().get("in_hangar"):
        keys = HANGAR_MAP.get(action, [])
    elif globals().get("extra", {}).get("open"):  # skill tree: move a cursor, then buy
        column, row = divmod(tree_cursor, 3)
        column = (column + (action == "RIGHT") - (action == "LEFT")) % 3
        row = (row + (action == "DOWN") - (action == "UP")) % 3
        tree_cursor = column * 3 + row
        keys = {"A": [pygame.K_1 + tree_cursor], "B": [pygame.K_t], "Back": [pygame.K_t],
                "LB": [pygame.K_TAB], "RB": [pygame.K_TAB], "Start": [pygame.K_ESCAPE]}.get(action, [])
    else:
        keys = PLAY_MAP.get(action, [])
    for key in keys:
        fingers[source + (key,)] = key
    return [pygame.event.Event(pygame.KEYDOWN, key=key) for key in keys]


def setup_buttons():
    """Ask for each button in turn and remember it. Returns False if the window is closed."""
    if not pads:
        return True
    binds, step, raw = {}, 0, None
    while step < len(ACTIONS):
        for event in real_get():
            if event.type == pygame.QUIT:
                return False
            found = pad_inputs(event)
            if found is None:
                if any(e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE for e in translate([event])):
                    return True  # cancelled: keep the old buttons
                continue
            for code, down in found[1]:
                if down and code[0] in "ab" and code not in binds and step < len(ACTIONS):
                    binds[code] = ACTIONS[step]
                    raw = pads[found[0]]["raw"]
                    step += 1
        if step == len(ACTIONS):
            break
        screen.fill((12, 14, 32))
        lines = ["CONTROLLER SETUP", f"Press the button you want as {BUTTON_NAMES[pad_type()][step]}",
                 f"({step + 1} of {len(ACTIONS)})", "Esc on a keyboard cancels"]
        for row, line in enumerate(lines):
            text = font.render(line, True, (255, 255, 255))
            screen.blit(text, text.get_rect(center=(WIDTH // 2, 220 + row * 60)))
        show()
        clock.tick(30)
    settings["binds"]["raw" if raw else "standard"] = binds
    fingers.clear()
    return True


def translate(events):
    """Turn taps on the buttons into ordinary key presses."""
    global saw_touch
    out = []
    for event in events:
        if event.type == pygame.JOYDEVICEADDED:
            add_pad(event.device_index)
            continue
        if event.type == pygame.JOYDEVICEREMOVED:
            pads.pop(event.instance_id, None)
            fingers.clear()
            continue
        found = pad_inputs(event)
        if found is not None:
            for code, down in found[1]:
                out += pad_press(found[0], code, down)
            continue
        if event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            if not saw_touch and settings["controls"] == "Auto" and not ON_PHONE:
                saw_touch = True
                open_window()
            finger, x, y = event.finger_id, event.x * window.get_width(), event.y * window.get_height()
        elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and not getattr(event, "touch", False):
            finger, (x, y) = "mouse", event.pos  # lets you try the buttons with a mouse
        else:
            out.append(event)
            continue
        if event.type in (pygame.FINGERUP, pygame.MOUSEBUTTONUP):
            fingers.pop(finger, None)
            continue
        key = button_at(x, y) if touch_mode() else None
        if key != fingers.get(finger):  # a new press, or a finger sliding onto another button
            fingers.pop(finger, None)
            if key is not None:
                fingers[finger] = key
                out.append(pygame.event.Event(pygame.KEYDOWN, key=key))
    return out


def apply_audio():
    for sound in TRACKS.values():
        sound.set_volume(1 if settings["music"] else 0)
    for sound in SOUNDS.values():
        sound.set_volume(1 if settings["sound"] else 0)


def settings_menu():
    """Pauses whatever is happening. Returns False if the window is closed."""
    frozen = screen.copy()
    fingers.clear()
    choice = 0  # highlighted line, for controllers
    while True:
        events = []
        for event in real_get():
            found = pad_inputs(event)
            if found is None:
                events += translate([event])
                continue
            for code, down in found[1]:  # controller: up/down to choose, A to change, B to leave
                if not down:
                    continue
                action = code if code in ARROWS else pad_binds(pads[found[0]]["raw"]).get(code)
                choice = (choice + (action == "DOWN") - (action == "UP")) % 5
                key = {"A": pygame.K_1 + choice, "B": pygame.K_ESCAPE, "Start": pygame.K_ESCAPE}.get(action)
                if key:
                    events.append(pygame.event.Event(pygame.KEYDOWN, key=key))
        for event in events:
            if event.type == pygame.QUIT:
                return False
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK, pygame.K_RETURN):
                screen.blit(frozen, (0, 0))
                fingers.clear()
                return True
            if event.key == pygame.K_1:
                settings["controls"] = MODES[(MODES.index(settings["controls"]) + 1) % len(MODES)]
                fingers.clear()
                open_window()
            elif event.key in (pygame.K_2, pygame.K_3):
                name = "music" if event.key == pygame.K_2 else "sound"
                settings[name] = not settings[name]
                apply_audio()
            elif event.key == pygame.K_4:
                settings["pad_type"] = PAD_TYPES[(PAD_TYPES.index(settings["pad_type"]) + 1) % len(PAD_TYPES)]
            elif event.key == pygame.K_5:
                if not setup_buttons():
                    return False
            try:
                with open(SETTINGS_FILE, "w") as file:
                    json.dump(settings, file)
            except OSError:
                pass  # could not save: the choice still works until you quit
        screen.fill((12, 14, 32))
        kind = pad_type()
        lines = [f"1 - Controls: {settings['controls']}",
                 f"2 - Music: {'on' if settings['music'] else 'off'}",
                 f"3 - Sound effects: {'on' if settings['sound'] else 'off'}",
                 f"4 - Controller type: {settings['pad_type']}" + (f" ({kind})" if settings["pad_type"] == "Auto" else ""),
                 "5 - Set up controller buttons"]
        small = pygame.font.Font(None, 28)
        def write(line, y, color=(255, 255, 255), use=font):
            text = use.render(line, True, color)
            screen.blit(text, text.get_rect(center=(WIDTH // 2, y)))
        write("SETTINGS", 60)
        for row, line in enumerate(lines):
            write(line, 130 + row * 48, (255, 230, 80) if pads and row == choice else (255, 255, 255))
        connected = next(iter(pads.values()))["name"][:40] if pads else "none"
        write(f"Device: {'phone or tablet' if ON_PHONE else 'computer'}", 366, use=small)
        write(f"Controller: {connected}", 390, use=small)
        if pads:  # show the layout with this controller's button names
            names = BUTTON_NAMES[kind]
            jobs = ["fire / OK", "jump, wormhole", "triple / special", "slow / dash", "shield / heal",
                    "light beam", "missiles", "clone", "skill tree", "settings"]
            for i, (name, job) in enumerate(zip(names, jobs)):
                screen.blit(
                    small.render(f"{name}: {job}", True, (180, 200, 240)), (40 + (i % 2) * 290, 420 + (i // 2) * 28))
            write("Hangar: hull, color, engine, pilot =", 580, use=small)
            write(f"{names[2]}, {names[3]}, {names[1]}, {names[4]}.  Launch = {names[0]}", 606, use=small)
        write("Esc or OK - back to the game", 660, use=small)
        show()
        clock.tick(30)


def get_events(*args, **kwargs):
    events = translate(real_get(*args, **kwargs))
    for event in events:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
            if not settings_menu():
                return [pygame.event.Event(pygame.QUIT)]
            return []
    return events


class HeldKeys:
    """Keys held on the keyboard or on the touch buttons."""
    def __init__(self):
        self.keys = real_pressed()

    def __getitem__(self, key):
        return key in fingers.values() or self.keys[key]


# every screen in the game uses these three, so they all get touch support
pygame.event.get, pygame.key.get_pressed, pygame.display.flip = get_events, HeldKeys, show


def make_icon(size=512):
    """The game's icon: a starfighter climbing through space."""
    art = pygame.Surface((512, 512))
    art.fill((12, 16, 40))
    for i in range(60):  # stars
        pygame.draw.circle(art, (200, 210, 255), ((i * 197) % 512, (i * 311) % 512), 2 + i % 3)
    for x in (222, 290):  # engine flames
        pygame.draw.polygon(art, (90, 180, 255), [(x - 20, 380), (x + 20, 380), (x, 490)])
        pygame.draw.polygon(art, (220, 245, 255), [(x - 9, 380), (x + 9, 380), (x, 440)])
    hull = [(256, 40), (292, 190), (460, 330), (460, 372), (310, 345), (322, 392),
            (190, 392), (202, 345), (52, 372), (52, 330), (220, 190)]
    pygame.draw.polygon(art, (255, 190, 60), hull)
    pygame.draw.polygon(art, (240, 244, 255), hull, 9)
    pygame.draw.ellipse(art, (40, 90, 150), (228, 165, 56, 130))  # cockpit window
    pygame.draw.ellipse(art, (170, 220, 255), (242, 182, 16, 50))
    for x in (60, 452):  # wing-tip cannons
        pygame.draw.line(art, (255, 70, 110), (x, 322), (x, 235), 12)
    return pygame.transform.smoothscale(art, (size, size))


pygame.display.set_icon(make_icon(64))
open_window()
pygame.display.set_caption("Void Squadron")
clock = pygame.time.Clock()
font = pygame.font.Font(None, 36)

# Physics settings - change these to change how the game feels
BOUNCE = 0.6      # how much speed you keep after hitting a wall

# Lasers
BEAM_TIME = 8  # frames a beam stays on (60 = 1 second)
BEAM_GAP = 18  # frames from one shot to the next

# Bosses
BOSS_EVERY = 5   # a boss appears at levels 5, 10, 15...
BOSS_HEALTH = 20 # first boss; each later boss has this much more
BOSS_SPEED = 0.15

# Levels
START_SPEED = 0.25     # bot speed at level 1
SPEED_PER_LEVEL = 0.1  # extra speed for each new level
POINTS_PER_LEVEL = 10

# Abilities: how long each lasts and how long to recharge (60 = 1 second)
ABILITIES = {
    "Z Triple": {"key": pygame.K_z, "lasts": 300, "recharge": 900},
    "X Slow":   {"key": pygame.K_x, "lasts": 240, "recharge": 900},
    "C Shield": {"key": pygame.K_c, "lasts": 300, "recharge": 1200},
    "V Light":  {"key": pygame.K_v, "lasts": 150, "recharge": 1500},
    "B Missile": {"key": pygame.K_b, "lasts": 1, "recharge": 600},
    "N Clone":  {"key": pygame.K_n, "lasts": 360, "recharge": 1500},
}
active = {name: 0 for name in ABILITIES}    # frames left running
cooldown = {name: 0 for name in ABILITIES}  # frames until ready again


def new_blob():
    """Make one space blob somewhere above the screen."""
    return {
        "x": random.randint(30, WIDTH - 30),
        "y": random.randint(-300, -30),
        "drift": random.choice([-2, -1, 1, 2]),
    }


# Ship parts - add your own entries to any of these lists
# Hull points are measured from the middle of the ship: (left/right, up/down)
HULLS = [
    ("Interceptor", [(0, -32), (6, -10), (28, 12), (8, 10), (10, 20), (-10, 20), (-8, 10), (-28, 12), (-6, -10)]),
    ("Heavy", [(-5, -28), (5, -28), (9, -6), (32, -2), (32, 10), (9, 12), (14, 22), (-14, 22), (-9, 12), (-32, 10), (-32, -2), (-9, -6)]),
    ("Delta", [(0, -30), (30, 20), (8, 14), (0, 20), (-8, 14), (-30, 20)]),
]
COLORS = [("Gold", (255, 190, 60)), ("Mint", (110, 230, 170)),
          ("Coral", (255, 110, 110)), ("Sky", (100, 180, 255))]
# (name, thrust, friction)
ENGINES = [("Balanced", 0.8, 0.92), ("Zippy", 1.4, 0.88), ("Glider", 0.5, 0.97)]
# (name, hearts, walking speed, frames between shots, color)
PILOTS = [
    ("Nova the Ranger", 3, 4, 14, (255, 190, 60)),
    ("Boulder the Guard", 5, 3, 20, (150, 160, 185)),
    ("Pip the Scout", 2, 6, 10, (120, 230, 120)),
    ("Bolt the Robot", 4, 4, 18, (100, 200, 255)),
]
ship = {"hull": 0, "color": 0, "engine": 0, "pilot": 0}


def draw_ship(x, y):
    """Draw the fighter using the parts chosen in the hangar."""
    color = COLORS[ship["color"]][1]
    flame = random.randint(10, 22)  # flicker
    for side in (-5, 5):
        pygame.draw.polygon(screen, (90, 180, 255), [(x + side - 3, y + 18), (x + side + 3, y + 18), (x + side, y + 18 + flame)])
    points = [(x + px, y + py) for px, py in HULLS[ship["hull"]][1]]
    pygame.draw.polygon(screen, color, points)
    pygame.draw.polygon(screen, (230, 235, 245), points, 2)  # metal edge
    pygame.draw.ellipse(screen, (30, 60, 100), (x - 4, y - 14, 8, 18))  # cockpit


def draw_hangar():
    """The screen where you build your ship."""
    screen.fill((15, 20, 45))
    lines = [
        "HANGAR",
        f"1 - Hull: {HULLS[ship['hull']][0]}",
        f"2 - Color: {COLORS[ship['color']][0]}",
        f"3 - Engine: {ENGINES[ship['engine']][0]}",
        f"4 - Character: {PILOTS[ship['pilot']][0]}",
        "Hearts {}  Speed {}  Reload {}".format(*PILOTS[ship['pilot']][1:4]),
        f"Special: {SPECIALS[ship['pilot']]}",
        "Press Enter to launch",
        "Esc or SET: settings",
    ]
    for row, text in enumerate(lines):
        label = font.render(text, True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=(WIDTH // 2, 90 + row * 50)))
    draw_ship(WIDTH // 2 - 80, 540)
    draw_explorer(WIDTH // 2 + 80, 540, (0, 1))


def draw_glitch_bot(x, y):
    """Enemy drone fighter, nose pointing down."""
    body = [(x, y + 24), (x + 7, y + 4), (x + 24, y - 12), (x + 6, y - 9), (x, y - 17),
            (x - 6, y - 9), (x - 24, y - 12), (x - 7, y + 4)]
    pygame.draw.polygon(screen, (130, 140, 155), body)
    pygame.draw.polygon(screen, (255, 90, 90), body, 2)
    pygame.draw.circle(screen, (255, 230, 80), (x, y + 4), 4)


def draw_radar(blobs, player_x):
    """A small map: red dots are enemies, including ones not on screen yet."""
    cx, cy, r = WIDTH - 55, HEIGHT // 2, 45
    pygame.draw.circle(screen, (10, 35, 25), (cx, cy), r)
    for size in (r, r // 2):
        pygame.draw.circle(screen, (60, 160, 100), (cx, cy), size, 1)
    for blob in blobs:
        dx = (blob["x"] - WIDTH / 2) / WIDTH * 60
        dy = (blob["y"] - 200) / HEIGHT * 60
        if dx * dx + dy * dy < r * r:
            pygame.draw.circle(screen, (255, 80, 80), (cx + dx, cy + dy), 3)
    pygame.draw.circle(screen, (170, 255, 170), (cx + (player_x - WIDTH / 2) / WIDTH * 50, cy + 30), 3)


# The sky blends from one color to the next every level
SKIES = [(15, 20, 45), (40, 20, 60), (50, 25, 30), (10, 40, 55)]
stars = [[random.randrange(WIDTH), random.randrange(HEIGHT), random.randint(1, 3)] for _ in range(60)]
sky = list(SKIES[0])


# ---- Sections of space ----
def sector_number(score):
    return score // (POINTS_PER_LEVEL * BOSS_EVERY)  # a new section after each boss


# ---- Music and sound effects (all made from maths, no files needed) ----
SOUNDS, TRACKS = {}, {}
now_playing = None


def synth(notes, length, volume, shape="soft", slide=0.0):
    """Turn a list of pitches into a sound. 0 means silence."""
    rate, _, channels = pygame.mixer.get_init()
    samples = array.array("h")
    for note in notes:
        total = int(rate * length)
        phase = 0.0
        for i in range(total):
            phase += note * (1 + slide * i / total) / rate
            if shape == "square":
                wave = 0.5 if phase % 1 < 0.5 else -0.5
            elif shape == "noise":
                wave = random.uniform(-1, 1)
            else:
                wave = math.sin(2 * math.pi * phase)
            fade = min(1, i / 200) * (1 - i / total)
            value = int(wave * fade * volume) if note else 0
            samples.extend([value] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())


def make_audio():
    try:
        pygame.mixer.quit()
        pygame.mixer.init(22050, -16, 1, 512)
        pygame.mixer.set_reserved(1)  # channel 0 is just for music
        TRACKS["calm"] = synth([220, 262, 330, 262, 196, 247, 294, 247], 0.6, 2500)
        TRACKS["battle"] = synth([147, 0, 147, 175, 220, 0, 196, 175, 131, 0, 131, 165, 196, 0, 175, 165], 0.18, 2200, "square")
        TRACKS["boss"] = synth([73, 73, 78, 73, 87, 73, 78, 69] * 2, 0.14, 3800, "square")
        TRACKS["surface"] = synth([392, 494, 587, 494, 440, 523, 659, 523], 0.3, 2400)
        SOUNDS["laser"] = synth([900], 0.12, 2500, "square", -0.6)
        SOUNDS["gun"] = synth([500], 0.09, 3000, "square", -0.5)
        SOUNDS["boom"] = synth([1], 0.22, 4000, "noise")
        SOUNDS["hurt"] = synth([200], 0.35, 5000, "square", -0.6)
        SOUNDS["missile"] = synth([180], 0.4, 3500, "square", 1.5)
        SOUNDS["power"] = synth([523, 659, 784], 0.08, 4000)
    except pygame.error:
        print("No sound device found - playing without sound.")


def sfx(name):
    if name in SOUNDS:
        SOUNDS[name].play()


def play_music(name):
    global now_playing
    if name != now_playing and name in TRACKS:
        pygame.mixer.Channel(0).play(TRACKS[name], loops=-1)
        now_playing = name


# ---- Real night-sky objects ----
# Star positions are simplified: (name, across 0-1, down 0-1). Lines join star numbers.
CONSTELLATIONS = [
    ("Orion", [("Betelgeuse", .25, .1), ("Bellatrix", .75, .15), ("Alnitak", .4, .52), ("Alnilam", .5, .5),
               ("Mintaka", .6, .48), ("Saiph", .3, .95), ("Rigel", .8, .88)],
     [(0, 1), (0, 2), (1, 4), (2, 3), (3, 4), (2, 5), (4, 6)]),
    ("Ursa Major (Big Dipper)", [("Dubhe", .95, .25), ("Merak", .9, .65), ("Phecda", .65, .7), ("Megrez", .62, .42),
               ("Alioth", .42, .33), ("Mizar", .25, .3), ("Alkaid", .05, .55)],
     [(0, 1), (1, 2), (2, 3), (3, 0), (3, 4), (4, 5), (5, 6)]),
    ("Cassiopeia", [("Caph", .95, .3), ("Schedar", .72, .7), ("Gamma Cas", .5, .4), ("Ruchbah", .28, .62), ("Segin", .05, .2)],
     [(0, 1), (1, 2), (2, 3), (3, 4)]),
    ("Cygnus", [("Deneb", .5, .05), ("Sadr", .5, .35), ("Albireo", .5, .95), ("Aljanah", .1, .55), ("Fawaris", .9, .18)],
     [(0, 1), (1, 2), (3, 1), (1, 4)]),
    ("Lyra", [("Vega", .25, .1), ("Sheliak", .45, .85), ("Sulafat", .75, .9)],
     [(0, 1), (1, 2), (2, 0)]),
    ("Crux", [("Gacrux", .5, .05), ("Acrux", .55, .95), ("Mimosa", .1, .45), ("Imai", .85, .35)],
     [(0, 1), (2, 3)]),
]
PLANETS = [("Mercury", (150, 140, 130), 16), ("Venus", (230, 200, 130), 24), ("Earth", (60, 120, 210), 26),
           ("Mars", (190, 90, 55), 20), ("Jupiter", (200, 160, 120), 50), ("Saturn", (215, 190, 130), 40),
           ("Uranus", (140, 210, 215), 32), ("Neptune", (70, 100, 210), 32)]
GALAXIES = ["Milky Way", "Andromeda", "Triangulum", "Whirlpool", "Pinwheel", "Sombrero"]
small_font = pygame.font.Font(None, 20)


def sky_label(text, x, y, color=(170, 185, 215)):
    label = small_font.render(text, True, color)
    screen.blit(label, label.get_rect(center=(x, y)))


def draw_space(score):
    """Each level shows a new constellation and planet."""
    number = score // POINTS_PER_LEVEL

    name, stars_in_it, lines = CONSTELLATIONS[number % len(CONSTELLATIONS)]
    spots = [(55 + sx * 180, 275 + sy * 150) for _, sx, sy in stars_in_it]
    for a, b in lines:
        pygame.draw.line(screen, (70, 90, 130), spots[a], spots[b])
    for (star, _, _), (x, y) in zip(stars_in_it, spots):
        pygame.draw.circle(screen, (255, 250, 220), (x, y), 3)
        # the stars in Orion's belt are close together, so move their names apart
        dx, dy = {"Alnitak": (-32, 6), "Alnilam": (0, 22), "Mintaka": (32, 6)}.get(star, (0, 11))
        sky_label(star, x + dx, y + dy)
    sky_label(name.upper(), 145, 250, (230, 220, 150))

    planet, color, size = PLANETS[number % len(PLANETS)]
    pygame.draw.circle(screen, color, (440, 190), size)
    if planet == "Jupiter":
        for dy in (-20, -4, 14):
            pygame.draw.line(screen, (150, 105, 80), (440 - 44, 190 + dy), (440 + 44, 190 + dy), 6)
    if planet == "Saturn":
        pygame.draw.ellipse(screen, (225, 210, 170), (440 - 75, 190 - 14, 150, 28), 4)
    sky_label(planet, 440, 190 + size + 14)


def draw_sky(score):
    """Fade toward the current sky color and drift the stars downward."""
    target = SKIES[(score // POINTS_PER_LEVEL) % len(SKIES)]
    for i in range(3):
        sky[i] += (target[i] - sky[i]) * 0.02
    screen.fill([round(c) for c in sky])
    draw_space(score)
    for star in stars:
        star[1] = (star[1] + star[2] * 0.4) % HEIGHT  # bigger stars move faster
        pygame.draw.circle(screen, (200, 200, 230), (star[0], int(star[1])), star[2] - 0.5)


# ---- Wormhole ----
def new_warp():
    return {"mode": None,     # None, "enter", "bonus" or "leave"
            "portal": None,   # [x, y] while a wormhole is on screen
            "wait": 900,      # frames until the next wormhole (60 = 1 second)
            "timer": 0, "items": [], "rapid": 0, "spare": 0, "message": ""}


def draw_portal(x, y, size, tick):
    for i in range(6):
        radius = size * (6 - i) / 6
        wobble = math.sin(tick / 8 + i) * 4
        color = (110 + i * 24, 60 + i * 30, 255)
        pygame.draw.ellipse(screen, color, (x - radius - wobble, y - radius + wobble, (radius + wobble) * 2, (radius - wobble) * 2), 3)


def draw_cutscene(t, title):
    """t counts from 0 to 180 (3 seconds)."""
    screen.fill((5, 0, 20))
    center = (WIDTH // 2, HEIGHT // 2)
    for i in range(14):  # rings rushing toward you
        radius = (t * 7 + i * 40) % 560
        offset = math.sin(t / 15 + i) * radius / 12
        pygame.draw.circle(screen, (80 + i * 12, 60, 220), (center[0] + offset, center[1]), radius + 2, 2)
    draw_ship(WIDTH // 2, int(HEIGHT - 80 - (HEIGHT / 2 - 80) * t / 180))
    for text, y in ((title, 90), ("Enter to skip", HEIGHT - 30)):
        label = font.render(text, True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=(WIDTH // 2, y)))


# ---- First-person (cockpit) view ----
HORIZON = 250


def project(x, y, player_x):
    """Turn a top-down position into (screen x, screen y, size) seen from the cockpit."""
    distance = max(HEIGHT - 70 - y, -20)
    k = 200 / (distance + 200)  # far away things are smaller
    return WIDTH / 2 + (x - player_x) * k * 1.3, HORIZON + 250 * k, k


def shape(sx, sy, size, points, color, edge):
    corners = [(sx + px * size, sy + py * size) for px, py in points]
    pygame.draw.polygon(screen, color, corners)
    pygame.draw.polygon(screen, edge, corners, 2)


def draw_cockpit():
    """Show the same battle from the pilot's seat."""
    far = HEIGHT - 70  # how far ahead your weapons reach
    if active["V Light"] and not game_over:
        pygame.draw.polygon(screen, (170, 220, 255), [(150, HEIGHT), (450, HEIGHT), (315, HORIZON), (285, HORIZON)])
    for lean, time_left in shots:
        if time_left > 0 and not game_over:
            end = project(player_x + lean * far, 0, player_x)[:2]
            for gun in (80, WIDTH - 80):
                pygame.draw.line(screen, (255, 40, 80), (gun, HEIGHT - 110), end, 6)
                pygame.draw.line(screen, (255, 230, 235), (gun, HEIGHT - 110), end, 2)
    if warp["portal"] and not game_over:
        sx, sy, k = project(warp["portal"][0], warp["portal"][1], player_x)
        draw_portal(sx, sy, max(8, 90 * k), pygame.time.get_ticks() // 16)
        hint = font.render("Press UP to enter", True, (210, 180, 255))
        screen.blit(hint, hint.get_rect(center=(sx, sy + 90 * k + 20)))
    if boss:
        sx, sy, k = project(boss["x"], boss["y"], player_x)
        shape(sx, sy, k * 2, [(-70, -30), (-25, -45), (25, -45), (70, -30), (40, 15), (0, 50), (-40, 15)],
              (110, 70, 130), (255, 90, 160))
        pygame.draw.circle(screen, (255, 230, 80), (sx, sy), max(3, 28 * k))
        pygame.draw.rect(screen, (80, 30, 30), (150, 110, 300, 12))
        pygame.draw.rect(screen, (255, 70, 90), (150, 110, max(0, 300 * boss["health"] / boss["max"]), 12))
    else:
        for blob in sorted(blobs, key=lambda b: b["y"]):  # nearest drawn last
            if blob["y"] > 0:
                sx, sy, k = project(blob["x"], blob["y"], player_x)
                shape(sx, sy, k * 2.2, [(0, 8), (24, -10), (7, -6), (0, -16), (-7, -6), (-24, -10)],
                      (130, 140, 155), (255, 90, 90))
    if active["N Clone"]:
        clone_x = WIDTH - player_x
        sx, sy, k = project(clone_x, HEIGHT - 170, player_x)
        shape(sx, sy, k, [(0, -30), (30, 20), (0, 12), (-30, 20)], (60, 150, 200), (150, 240, 255))
        for lean, time_left in shots:
            if time_left > 0 and not game_over:
                end = project(clone_x + lean * far, 0, player_x)[:2]
                pygame.draw.line(screen, (80, 200, 255), (sx, sy), end, 4)
    for x, y, _, _ in missiles:
        sx, sy, k = project(x, y, player_x)
        pygame.draw.circle(screen, (255, 150, 40), (sx, sy), max(2, 12 * k))
    draw_cockpit_frame()


def draw_cockpit_frame():
    # cockpit frame and dashboard, in your ship color
    trim = COLORS[ship["color"]][1]
    shape(0, 0, 1, [(0, HEIGHT), (0, 590), (170, 560), (430, 560), (WIDTH, 590), (WIDTH, HEIGHT)], (45, 50, 65), trim)
    for side, edge in ((8, 0), (WIDTH - 8, WIDTH)):
        pygame.draw.line(screen, (45, 50, 65), (side, 590), (edge, 170), 10)


# ---- Extra lives and skill tree ----
LIFE_EVERY = 55  # points needed for each extra life
# Three branches of three skills. Buy them from the top down.
TREE = {
    "LASERS": ["Quick trigger", "Boss breaker", "Wide beam"],
    "ABILITIES": ["Fast recharge", "Long duration", "Extra missiles"],
    "SURVIVAL": ["Bonus life", "Slower drones", "Life every 40"],
    # page 2
    "CLONE": ["Quick clone", "Longer clone", "Clone missiles"],
    "ON FOOT": ["Extra heart", "Swift boots", "Fast blaster"],
    "POWER": ["Heavy missiles", "Bright light", "Treasure sense"],
    # page 3: your explorer on foot
    "SPECIAL": ["Stronger special", "Quick special", "Special heals"],
    "DASH": ["Quick dash", "Long dash", "Dash strike"],
    "HEALING": ["Quick heal", "Big heal", "Second wind"],
}


def new_extra():
    return {"lives": 0, "next_life": LIFE_EVERY, "skills": set(), "open": False, "page": 0}


def points_left(score):
    """One skill point for each level gained, minus the ones spent."""
    return score // POINTS_PER_LEVEL - len(extra["skills"])


def buy(number, score):
    """Skills are numbered 1-9: 1-3 lasers, 4-6 abilities, 7-9 survival."""
    needs_previous = (number - 1) % 3 != 0
    if number in extra["skills"] or points_left(score) < 1:
        return
    if needs_previous and number - 1 not in extra["skills"]:
        return
    extra["skills"].add(number)
    if number == 7:
        extra["lives"] += 1


def draw_tree(score):
    screen.fill((10, 15, 35))
    title = font.render(f"SKILL TREE - points: {points_left(score)}", True, (255, 230, 80))
    screen.blit(title, title.get_rect(center=(WIDTH // 2, 60)))
    first = extra["page"] * 9
    number = first + 1
    for column, (branch, skills) in enumerate(list(TREE.items())[extra["page"] * 3:][:3]):
        x = 100 + column * 200
        label = font.render(branch, True, (255, 255, 255))
        screen.blit(label, label.get_rect(center=(x, 140)))
        for row, name in enumerate(skills):
            y = 220 + row * 130
            owned = number in extra["skills"]
            unlocked = row == 0 or number - 1 in extra["skills"]
            color = (110, 230, 170) if owned else (255, 255, 255) if unlocked else (90, 90, 110)
            if row:
                pygame.draw.line(screen, color, (x, y - 90), (x, y - 40), 3)
            pygame.draw.rect(screen, color, (x - 92, y - 40, 184, 80), 3, border_radius=10)
            for i, text in enumerate((f"Key {number - first}", name)):
                small = pygame.font.Font(None, 28).render(text, True, color)
                screen.blit(small, small.get_rect(center=(x, y - 12 + i * 26)))
            if pads and number - first - 1 == tree_cursor:  # controller cursor
                pygame.draw.rect(screen, (255, 230, 80), (x - 98, y - 46, 196, 92), 3, border_radius=12)
            number += 1
    hint = font.render(f"Page {extra['page'] + 1}/3   TAB: next page   T: back", True, (200, 200, 230))
    screen.blit(hint, hint.get_rect(center=(WIDTH // 2, HEIGHT - 50)))


# ---- On foot ----
def draw_explorer(x, y, facing):
    """Each character has a different shape. (x, y) is the middle of the body."""
    name, color = PILOTS[ship["pilot"]][0], PILOTS[ship["pilot"]][4]
    look = (x + facing[0] * 4, y - 14 + facing[1] * 3)  # which way the face points
    if name.startswith("Boulder"):
        pygame.draw.rect(screen, color, (x - 19, y - 12, 38, 30), border_radius=8)
        pygame.draw.rect(screen, (90, 95, 115), (x - 12, y - 26, 24, 18), border_radius=4)
        pygame.draw.rect(screen, (255, 200, 80), (look[0] - 7, look[1] - 6, 14, 5))
    elif name.startswith("Pip"):
        pygame.draw.polygon(screen, color, [(x, y - 14), (x + 12, y + 16), (x - 12, y + 16)])
        pygame.draw.circle(screen, (245, 215, 180), (x, y - 15), 8)
        pygame.draw.polygon(screen, color, [(x - 10, y - 19), (x + 10, y - 19), (x, y - 33)])  # pointed hood
        pygame.draw.circle(screen, (40, 40, 40), (look[0], look[1]), 2)
    elif name.startswith("Bolt"):
        pygame.draw.rect(screen, color, (x - 13, y - 6, 26, 22))
        pygame.draw.rect(screen, (210, 220, 230), (x - 11, y - 25, 22, 18))
        pygame.draw.line(screen, (210, 220, 230), (x, y - 25), (x, y - 33), 2)
        pygame.draw.circle(screen, (255, 90, 90), (x, y - 34), 3)
        pygame.draw.circle(screen, (30, 60, 100), (look[0], look[1] - 2), 5)
    else:  # Nova
        pygame.draw.circle(screen, color, (x, y), 14)
        pygame.draw.circle(screen, (230, 240, 255), (x, y - 14), 10)
        pygame.draw.circle(screen, (40, 80, 130), look, 5)


def message_line(text, y):
    label = font.render(text, True, (255, 255, 255))
    screen.blit(label, label.get_rect(center=(WIDTH // 2, y)))


def landing_cutscene(planet, ground):
    """Land, open the hatch, step out. Returns False if the window is closed."""
    for t in range(210):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                return True
        screen.fill((12, 10, 30))
        pygame.draw.rect(screen, ground, (0, 520, WIDTH, 180))
        height = min(490, 80 + t * 4)
        draw_ship(WIDTH // 2, height)
        if t > 130:
            draw_explorer(WIDTH // 2 + min(90, t - 130), 535, (1, 0))
        message_line(f"Landing on {planet}..." if t < 105 else f"Welcome to {planet}", 120)
        message_line("Enter to skip", HEIGHT - 30)
        pygame.display.flip()
        clock.tick(60)
    return True


def galaxy_cutscene(name):
    """Fly into a new galaxy. Returns False if the window is closed."""
    mid_x, mid_y = WIDTH // 2, HEIGHT // 2
    # stars flying past: [angle, distance from the middle]
    rush = [[random.uniform(0, math.tau), random.uniform(10, 450)] for _ in range(150)]
    # the galaxy itself: (arm angle, distance from its core)
    dots = []
    for _ in range(600):
        r = random.random()
        angle = random.choice([0, math.pi]) + r * 7 + random.gauss(0, 0.25)
        dots.append((angle, r))
    for t in range(300):  # 5 seconds
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                return True
        progress = t / 300
        screen.fill((4, 4, 16))
        size = 25 + 900 * progress ** 3  # it grows faster as you get close
        for angle, r in dots:
            x = mid_x + math.cos(angle + progress) * r * size
            y = mid_y + math.sin(angle + progress) * r * size * 0.6
            pygame.draw.circle(screen, (140 + int(100 * (1 - r)), 140, 255), (x, y), 1 + int(progress * 3))
        pygame.draw.circle(screen, (255, 235, 200), (mid_x, mid_y), size * 0.08)
        for star in rush:
            old = star[1]
            star[1] += star[1] * (0.01 + progress * 0.07)
            start = (mid_x + math.cos(star[0]) * old, mid_y + math.sin(star[0]) * old)
            end = (mid_x + math.cos(star[0]) * star[1], mid_y + math.sin(star[0]) * star[1])
            pygame.draw.line(screen, (220, 230, 255), start, end, 2)
            if star[1] > 460:
                star[:] = [random.uniform(0, math.tau), random.uniform(10, 60)]
        draw_cockpit_frame()
        message_line(f"Entering the {name} Galaxy", 70)
        message_line("Enter to skip", HEIGHT - 30)
        if t > 270:  # white flash as you arrive
            flash = pygame.Surface((WIDTH, HEIGHT))
            flash.fill((255, 255, 255))
            flash.set_alpha((t - 270) * 8)
            screen.blit(flash, (0, 0))
        pygame.display.flip()
        clock.tick(60)
    return True


CAVE_LENGTH = 3000  # how long the side-scrolling cavern is


# ---- Explorer abilities (on foot) ----
# Z = your character's special, X = dash, C = heal
SPECIALS = ["Star burst", "Stone guard", "Time freeze", "Chain zap"]  # same order as PILOTS


def new_powers(hearts):
    return {"Z": 0, "X": 0, "C": 0, "guard": 0, "freeze": 0, "dash": 0, "flash": 0,
            "max": hearts, "revived": False}


def use_power(p, key, hearts, here, enemies, spot):
    """Use an ability if it is ready. spot(enemy) gives that enemy's (x, y). Returns your hearts."""
    skills, pilot = extra["skills"], ship["pilot"]
    if key == pygame.K_z and p["Z"] == 0:
        p["Z"] = 420 if 20 in skills else 600
        strong = 19 in skills
        if pilot == 0:    # Nova: destroy everything close by
            reach = 200 if strong else 130
            enemies[:] = [e for e in enemies if math.dist(here, spot(e)) > reach]
            p["flash"] = 20
        elif pilot == 1:  # Boulder: cannot be hurt for a while
            p["guard"] = 360 if strong else 240
        elif pilot == 2:  # Pip: enemies stand still
            p["freeze"] = 300 if strong else 180
        else:             # Bolt: zap the nearest enemies
            for enemy in sorted(enemies, key=lambda e: math.dist(here, spot(e)))[:5 if strong else 3]:
                enemies.remove(enemy)
        if 21 in skills:
            hearts = min(p["max"], hearts + 1)
        sfx("power")
    elif key == pygame.K_x and p["X"] == 0:
        p["X"] = 60 if 22 in skills else 120
        p["dash"] = 16 if 23 in skills else 10
        sfx("missile")
    elif key == pygame.K_c and p["C"] == 0 and hearts < p["max"]:
        p["C"] = 600 if 25 in skills else 1200
        hearts = min(p["max"], hearts + (2 if 26 in skills else 1))
        sfx("power")
    return hearts


def tick_powers(p, hearts, safe, here, enemies, spot):
    """Run once per frame. Returns (hearts, safe)."""
    for name in ("Z", "X", "C", "guard", "freeze", "dash", "flash"):
        p[name] = max(0, p[name] - 1)
    if p["dash"] and 24 in extra["skills"]:  # dash strike
        enemies[:] = [e for e in enemies if math.dist(here, spot(e)) > 34]
    if p["dash"] or p["guard"]:
        safe = max(safe, 2)
    if hearts <= 0 and 27 in extra["skills"] and not p["revived"]:  # second wind
        hearts, safe, p["revived"] = 1, 120, True
    return hearts, safe


def draw_powers(p, x, y):
    """Effects around the explorer, plus the ready/recharging list."""
    if p["flash"]:
        pygame.draw.circle(screen, (255, 230, 120), (x, y), (200 if 19 in extra["skills"] else 130) * (21 - p["flash"]) // 20, 5)
    if p["guard"]:
        pygame.draw.circle(screen, (120, 220, 255), (x, y - 4), 30, 3)
    for row, (key, name) in enumerate((("Z", SPECIALS[ship["pilot"]]), ("X", "Dash"), ("C", "Heal"))):
        status = f"{p[key] // 60 + 1}s" if p[key] else "ready"
        color = (150, 150, 160) if p[key] else (170, 240, 120)
        screen.blit(small_font.render(f"{key} {name}: {status}", True, color), (10, 112 + row * 18))


def run_caverns(planet, color, hearts, speed, fire_gap):
    """Side-scroller: run right, jump and shoot. Returns the prize, or None if closed."""
    rock = tuple(c // 2 for c in color)
    floor = 640
    pits = [pygame.Rect(left, floor, 130, 60) for left in (620, 1320, 2150)]
    ledges = [pygame.Rect(x, y, 170, 16) for x, y in (
        (330, 540), (790, 540), (980, 440), (1180, 350), (1520, 530),
        (1750, 430), (1960, 340), (2340, 540), (2530, 450))]
    # each crawler is [x, height of its feet, left end, right end, direction]
    crawlers = [[(left + right) // 2, top, left, right, random.choice([-1, 1])] for top, left, right in
                [(floor, 400, 600), (floor, 780, 1150), (440, 980, 1150), (floor, 1480, 1900),
                 (340, 1960, 2130), (floor, 2320, 2600), (floor, 2650, 2850)]]
    chest = pygame.Rect(CAVE_LENGTH - 110, floor - 36, 50, 36)
    parked_x = 60
    x, feet, fall, facing, grounded = 140, floor, 0.0, 1, True
    safe_x, reload, safe, left_ship = x, 0, 60, False
    powers = new_powers(hearts)

    def spot(c):
        return (c[0], c[1] - 11)

    bullets = []
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP and grounded:
                    fall = -12.0
                if event.key == pygame.K_SPACE and reload == 0:
                    bullets.append([x + facing * 24, feet - 18, facing * 11, 45])  # last number: range
                    reload = fire_gap
                    sfx("gun")
                hearts = use_power(powers, event.key, hearts, (x, feet - 18), crawlers, spot)

        keys = pygame.key.get_pressed()
        step = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        if step:
            facing = step
            x = max(20, min(CAVE_LENGTH - 20, x + step * speed))
        if powers["dash"]:
            x = max(20, min(CAVE_LENGTH - 20, x + facing * 12))

        old_feet = feet
        fall = min(12, fall + 0.6)
        feet += fall
        grounded = False
        over_pit = any(pit.left + 8 < x < pit.right - 8 for pit in pits)
        surfaces = [(r.top, r.left - 8, r.right + 8) for r in ledges]
        if not over_pit:
            surfaces.append((floor, 0, CAVE_LENGTH))
        for top, left, right in surfaces:
            if fall >= 0 and old_feet <= top <= feet and left < x < right:
                feet, fall, grounded = top, 0.0, True
        if grounded and feet == floor and not any(pit.left - 40 < x < pit.right + 40 for pit in pits):
            safe_x = x  # where you come back after a fall
        if feet > HEIGHT + 40:
            hearts, safe = hearts - 1, 75
            x, feet, fall = safe_x, floor, 0.0
            sfx("hurt")

        reload, safe = max(0, reload - 1), max(0, safe - 1)
        for bullet in bullets[:]:
            bullet[0] += bullet[2]
            bullet[3] -= 1
            hit = next((c for c in crawlers if math.hypot(c[0] - bullet[0], c[1] - 11 - bullet[1]) < 24), None)
            if hit:
                crawlers.remove(hit)
                sfx("boom")
            if hit or bullet[3] <= 0:
                bullets.remove(bullet)
        for c in crawlers:
            c[0] += c[4] * (0 if powers["freeze"] else 1.2)
            if not c[2] + 15 < c[0] < c[3] - 15:
                c[4] *= -1
            if safe == 0 and not powers["freeze"] and math.hypot(c[0] - x, (c[1] - 11) - (feet - 18)) < 26:
                hearts, safe = hearts - 1, 75
                sfx("hurt")

        hearts, safe = tick_powers(powers, hearts, safe, (x, feet - 18), crawlers, spot)
        if chest.colliderect((x - 14, feet - 36, 28, 36)):  # you made it to the end
            sfx("power")
            return 2 if 18 in extra["skills"] else 1
        if x > parked_x + 80:
            left_ship = True
        if hearts <= 0 or (left_ship and abs(x - parked_x) < 35 and feet == floor):
            return 0

        cam = int(max(0, min(CAVE_LENGTH - WIDTH, x - WIDTH // 2)))  # the camera follows you
        screen.fill((8, 8, 16))
        for i in range(30):  # distant rock pillars move slower, which gives depth
            px = i * 230 - cam // 3
            pygame.draw.rect(screen, (22, 22, 36), (px, 90 + (i * 53) % 200, 60, floor))
        for i in range(0, CAVE_LENGTH, 50):
            pygame.draw.polygon(screen, rock, [(i - cam, 0), (i + 50 - cam, 0), (i + 25 - cam, 40 + (i * 7) % 45)])
        pygame.draw.rect(screen, rock, (0, floor, WIDTH, HEIGHT - floor))
        for pit in pits:
            pygame.draw.rect(screen, (0, 0, 0), pit.move(-cam, 0))
        for ledge in ledges:
            pygame.draw.rect(screen, rock, ledge.move(-cam, 0), border_radius=6)
            pygame.draw.line(screen, color, (ledge.left - cam, ledge.top), (ledge.right - cam, ledge.top), 3)
        pygame.draw.rect(screen, (210, 160, 60), chest.move(-cam, 0), border_radius=6)
        draw_ship(parked_x - cam, floor - 28)
        for cx, top, _, _, _ in crawlers:
            pygame.draw.ellipse(screen, (170, 80, 190), (cx - 15 - cam, top - 22, 30, 22))
            for eye in (-5, 5):
                pygame.draw.circle(screen, (255, 255, 150), (cx + eye - cam, top - 13), 3)
        for bx, by, _, _ in bullets:
            pygame.draw.circle(screen, (150, 240, 255), (bx - cam, by), 5)
        if safe % 10 < 5:
            sx = int(x - cam)
            draw_explorer(sx, int(feet - 18), (facing, 0))
            pygame.draw.line(screen, (200, 205, 215), (sx + facing * 10, feet - 18), (sx + facing * 26, feet - 18), 6)
        screen.blit(font.render(f"Hearts: {hearts}", True, (255, 130, 150)), (10, 50))
        draw_powers(powers, int(x - cam), int(feet - 18))
        message_line("Reach the chest at the far right", 80)
        pygame.draw.rect(screen, (80, 80, 110), (150, 105, 300, 6))  # progress bar
        pygame.draw.circle(screen, (255, 230, 80), (150 + int(300 * x / CAVE_LENGTH), 108), 7)
        message_line(f"{planet} Caverns", HEIGHT - 30)
        pygame.display.flip()
        clock.tick(60)


# ---- Free-flight survival ----
SURVIVAL_SECONDS = 45


def run_survival(name):
    """Fly anywhere and stay alive. Returns lives won, or None if the window is closed."""
    pos = pygame.math.Vector2(WIDTH / 2, HEIGHT / 2)
    speed = pygame.math.Vector2(0, 0)
    aim = pygame.math.Vector2(0, -1)
    hearts, reload, safe = 3, 0, 120
    bolts, hunters = [], []  # bolts: [position, velocity]; hunters: position
    play_music("boss")
    for t in range(SURVIVAL_SECONDS * 60):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None

        keys = pygame.key.get_pressed()
        push = pygame.math.Vector2(keys[pygame.K_RIGHT] - keys[pygame.K_LEFT],
                                   keys[pygame.K_DOWN] - keys[pygame.K_UP])
        if push:
            aim = push.normalize()
            speed += aim * 0.6
        speed *= 0.93
        pos += speed
        pos.x = max(20, min(WIDTH - 20, pos.x))
        pos.y = max(20, min(HEIGHT - 20, pos.y))

        reload, safe = max(0, reload - 1), max(0, safe - 1)
        if keys[pygame.K_SPACE] and reload == 0:  # hold Space to keep firing
            bolts.append([pos + aim * 30, aim * 12])
            reload = 12
            sfx("gun")
        if t % max(30, 70 - t // 60) == 0:  # they arrive faster as time passes
            x, y = random.choice([(random.randrange(WIDTH), -30), (random.randrange(WIDTH), HEIGHT + 30),
                                  (-30, random.randrange(HEIGHT)), (WIDTH + 30, random.randrange(HEIGHT))])
            hunters.append(pygame.math.Vector2(x, y))

        for bolt in bolts[:]:
            bolt[0] += bolt[1]
            hit = next((h for h in hunters if h.distance_to(bolt[0]) < 24), None)
            if hit is not None:
                hunters.remove(hit)
                sfx("boom")
            if hit is not None or not (0 < bolt[0].x < WIDTH and 0 < bolt[0].y < HEIGHT):
                bolts.remove(bolt)
        for hunter in hunters[:]:
            if hunter != pos:
                hunter += (pos - hunter).normalize() * 1.4
            if safe == 0 and hunter.distance_to(pos) < 30:
                hunters.remove(hunter)
                hearts, safe = hearts - 1, 75
                sfx("hurt")
        if hearts <= 0:
            return 0

        screen.fill((10, 8, 28))
        for star in stars:  # the stars slide as you fly, so it feels like moving
            star[0] = (star[0] - speed.x * star[2] * 0.3) % WIDTH
            star[1] = (star[1] - speed.y * star[2] * 0.3) % HEIGHT
            pygame.draw.circle(screen, (200, 200, 230), (star[0], star[1]), star[2] - 0.5)
        for hunter in hunters:
            draw_glitch_bot(int(hunter.x), int(hunter.y))
        for bolt in bolts:
            pygame.draw.circle(screen, (255, 60, 100), bolt[0], 6)
        if safe % 10 < 5:  # your ship, turned to face the way you are steering
            turn = math.atan2(aim.x, -aim.y)
            points = [pos + pygame.math.Vector2(px, py).rotate_rad(turn) for px, py in HULLS[ship["hull"]][1]]
            pygame.draw.polygon(screen, COLORS[ship["color"]][1], points)
            pygame.draw.polygon(screen, (230, 235, 245), points, 2)
        screen.blit(font.render(f"Hearts: {hearts}", True, (255, 130, 150)), (10, 10))
        message_line(f"SURVIVE: {SURVIVAL_SECONDS - t // 60}", 40)
        message_line(f"{name} Galaxy", HEIGHT - 30)
        if t < 180:
            message_line("Arrows: fly anywhere   Hold Space: fire", HEIGHT // 3)
        pygame.display.flip()
        clock.tick(60)
    sfx("power")
    return 1


def run_surface(score):
    """The adventure on foot. Returns lives won, or None if the window is closed."""
    planet, color, _ = PLANETS[(score // POINTS_PER_LEVEL) % len(PLANETS)]  # the one in the sky
    ground = tuple(c // 2 for c in color)
    if not landing_cutscene(planet, ground):
        return None
    x, y, facing = WIDTH // 2, 600, (0, -1)
    _, hearts, speed, fire_gap, _ = PILOTS[ship["pilot"]]
    hearts += 1 if 13 in extra["skills"] else 0
    speed += 1 if 14 in extra["skills"] else 0
    fire_gap -= 5 if 15 in extra["skills"] else 0
    play_music("surface")
    if (score // POINTS_PER_LEVEL) % len(PLANETS) % 2 == 1:  # Venus, Mars, Saturn, Neptune
        return run_caverns(planet, color, hearts, speed, fire_gap)
    reload, safe, prize, opened_chest = 0, 60, 0, False
    bullets = []  # each is [x, y, x speed, y speed]
    play_music("surface")
    rocks = [pygame.Rect(random.choice([60, 180, 360, 480]), row, 60, 45) for row in (180, 300, 430)]
    crawlers = [[random.randint(60, 540), random.randint(90, 380)] for _ in range(5)]
    chest = pygame.Rect(WIDTH // 2 - 25, 60, 50, 36)
    parked = pygame.Rect(WIDTH // 2 - 35, 625, 70, 60)
    left_ship = False
    powers = new_powers(hearts)

    def spot(c):
        return (c[0], c[1])

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                hearts = use_power(powers, event.key, hearts, (x, y), crawlers, spot)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and reload == 0:
                bullets.append([x + facing[0] * 24, y + facing[1] * 24, facing[0] * 10, facing[1] * 10])
                reload = fire_gap
                sfx("gun")

        keys = pygame.key.get_pressed()
        dx = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        dy = keys[pygame.K_DOWN] - keys[pygame.K_UP]
        if dx or dy:
            facing = (dx, 0) if dx else (0, dy)
        pace = speed
        if powers["dash"]:
            (dx, dy), pace = facing, speed + 9
        for step_x, step_y in ((dx * pace, 0), (0, dy * pace)):  # one direction at a time
            body = pygame.Rect(x + step_x - 12, y + step_y - 12, 24, 24)
            if body.collidelist(rocks) == -1 and not body.colliderect(chest):
                x = max(20, min(WIDTH - 20, x + step_x))
                y = max(40, min(HEIGHT - 20, y + step_y))

        reload, safe = max(0, reload - 1), max(0, safe - 1)
        for bullet in bullets[:]:
            bullet[0] += bullet[2]
            bullet[1] += bullet[3]
            hit = next((c for c in crawlers if math.hypot(c[0] - bullet[0], c[1] - bullet[1]) < 20), None)
            if hit:
                crawlers.remove(hit)
                sfx("boom")
            off = not (0 < bullet[0] < WIDTH and 0 < bullet[1] < HEIGHT)
            if hit or off or any(r.collidepoint(bullet[0], bullet[1]) for r in rocks):
                bullets.remove(bullet)
        for c in crawlers[:]:
            dist = math.hypot(x - c[0], y - c[1]) or 1
            if powers["freeze"]:
                continue
            c[0] += (x - c[0]) / dist * 0.8
            c[1] += (y - c[1]) / dist * 0.8
            if dist < 26 and safe == 0:
                hearts, safe = hearts - 1, 75
                sfx("hurt")
        hearts, safe = tick_powers(powers, hearts, safe, (x, y), crawlers, spot)
        if not crawlers and not opened_chest and chest.inflate(40, 40).collidepoint(x, y):
            opened_chest, prize = True, 2 if 18 in extra["skills"] else 1
            sfx("power")

        if not parked.collidepoint(x, y):
            left_ship = True
        if hearts <= 0 or (left_ship and parked.collidepoint(x, y)):
            return prize

        screen.fill(ground)
        for rock in rocks:
            pygame.draw.rect(screen, (110, 105, 120), rock, border_radius=14)
        pygame.draw.rect(screen, (90, 80, 60) if opened_chest else (210, 160, 60), chest, border_radius=6)
        draw_ship(WIDTH // 2, 655)
        for cx, cy in crawlers:
            pygame.draw.ellipse(screen, (170, 80, 190), (cx - 15, cy - 11, 30, 22))
            for eye in (-5, 5):
                pygame.draw.circle(screen, (255, 255, 150), (cx + eye, cy - 2), 3)
        for bullet in bullets:
            pygame.draw.circle(screen, (150, 240, 255), (bullet[0], bullet[1]), 5)
        if safe % 10 < 5:  # blink after being hurt
            draw_explorer(x, y, facing)
            pygame.draw.line(screen, (200, 205, 215), (x + facing[0] * 10, y + facing[1] * 10), (x + facing[0] * 26, y + facing[1] * 26), 6)  # blaster
        screen.blit(font.render(f"Hearts: {hearts}", True, (255, 130, 150)), (10, 10))
        draw_powers(powers, x, y)
        goal = "Chest opened! Walk to your ship" if opened_chest else (
            f"Crawlers left: {len(crawlers)}" if crawlers else "Open the chest!")
        message_line(goal, 30)
        message_line(planet, 60)
        pygame.display.flip()
        clock.tick(60)


def gun_positions():
    """Where your lasers fire from: you, plus your mirror-image clone."""
    return [player_x, WIDTH - player_x] if active["N Clone"] else [player_x]


def reset():
    """Return everything to its starting state."""
    return WIDTH // 2, [], [new_blob() for _ in range(5)], 0, False


player_x, shots, blobs, score, game_over = reset()
velocity = 0.0
shown_level, banner_time = 1, 0
boss, missiles, next_boss = None, [], BOSS_EVERY
warp = new_warp()
extra = new_extra()
beacon, beacon_wait, landing = None, 1500, False
in_hangar = True
make_audio()
apply_audio()
last_score = 0
slow = 1  # enemy speed multiplier, lowered by the Slow ability
current_sector = 0
running = True

# 2. The game loop: input, update, draw
while running:
    # --- Input ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if in_hangar:
            if event.type == pygame.KEYDOWN:
                for key, part, options in ((pygame.K_1, "hull", HULLS),
                                           (pygame.K_2, "color", COLORS),
                                           (pygame.K_3, "engine", ENGINES),
                                           (pygame.K_4, "pilot", PILOTS)):
                    if event.key == key:
                        ship[part] = (ship[part] + 1) % len(options)
                if event.key == pygame.K_RETURN:
                    in_hangar = False
            continue  # ignore game controls while in the hangar
        if event.type == pygame.KEYDOWN and event.key == pygame.K_t and not game_over and not warp["mode"]:
            extra["open"] = not extra["open"]
            continue
        if extra["open"]:
            if event.type == pygame.KEYDOWN and pygame.K_1 <= event.key <= pygame.K_9:
                buy(event.key - pygame.K_0 + extra["page"] * 9, score)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                extra["page"] = (extra["page"] + 1) % 3
            continue  # the battle is paused
        if event.type == pygame.KEYDOWN and event.key == pygame.K_h and game_over:
            in_hangar = True
            player_x, shots, blobs, score, game_over = reset()
            velocity = 0.0
            shown_level, banner_time = 1, 0
            boss, missiles, next_boss = None, [], BOSS_EVERY
            warp = new_warp()
            extra = new_extra()
            beacon, beacon_wait, landing = None, 1500, False
            for name in ABILITIES:
                active[name] = cooldown[name] = 0
        if warp["mode"] in ("enter", "leave"):
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                warp["timer"] = 180  # skip the cut scene
            continue
        if event.type == pygame.KEYDOWN and warp["mode"] == "bonus" and event.key != pygame.K_SPACE:
            continue  # abilities are switched off inside the wormhole
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_UP and not game_over
                and warp["portal"] and abs(player_x - warp["portal"][0]) < 60):
            warp.update(mode="enter", timer=0, portal=None)
            shots, velocity = [], 0.0
        if (event.type == pygame.KEYDOWN and event.key == pygame.K_DOWN and not game_over
                and not warp["mode"] and beacon and abs(player_x - beacon[0]) < 60):
            landing = True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_SPACE and not game_over:
                if not shots or shots[0][1] <= BEAM_TIME - (9 if warp["rapid"] else BEAM_GAP - (6 if 1 in extra["skills"] else 0)):
                    # each beam is [lean, time left]
                    leans = [-0.25, 0, 0.25] if active["Z Triple"] else [0]
                    shots = [[lean, BEAM_TIME] for lean in leans]
                    sfx("laser")
            if event.type == pygame.KEYDOWN and not game_over:
                for name, ability in ABILITIES.items():
                    if event.key == ability["key"] and cooldown[name] == 0:
                        active[name] = int(ability["lasts"] * (1.5 if 5 in extra["skills"] else 1))
                        cooldown[name] = int(ability["recharge"] * (0.75 if 4 in extra["skills"] else 1))
                        if name == "N Clone":
                            if 10 in extra["skills"]:
                                cooldown[name] //= 2
                            if 11 in extra["skills"]:
                                active[name] = int(active[name] * 1.5)
                        if name == "B Missile" and 12 in extra["skills"] and active["N Clone"]:
                            missiles += [[WIDTH - player_x, HEIGHT - 60, side, -3] for side in (-4, 4)]
                        sfx("missile" if name == "B Missile" else "power")
                        if name == "B Missile":
                            # each missile is [x, y, sideways speed, up speed]
                            missiles += [[player_x, HEIGHT - 60, side, -3] for side in ((-9, -6, -2, 2, 6, 9) if 6 in extra["skills"] else (-6, -2, 2, 6))]
            if event.key == pygame.K_r and game_over:
                player_x, shots, blobs, score, game_over = reset()
                velocity = 0.0
                shown_level, banner_time = 1, 0
                boss, missiles, next_boss = None, [], BOSS_EVERY
                warp = new_warp()
                extra = new_extra()
                beacon, beacon_wait, landing = None, 1500, False
                for name in ABILITIES:
                    active[name] = cooldown[name] = 0

    if not game_over and not in_hangar:
        # --- Missiles steer toward the nearest target ---
        targets = [boss] if boss else [b for b in blobs if b["y"] > 0]
        for m in missiles[:]:
            if targets:
                t = min(targets, key=lambda t: math.hypot(t["x"] - m[0], t["y"] - m[1]))
                dist = math.hypot(t["x"] - m[0], t["y"] - m[1]) or 1
                m[2] += (t["x"] - m[0]) / dist * 0.8
                m[3] += (t["y"] - m[1]) / dist * 0.8
                m[2] *= 0.92
                m[3] *= 0.92
                if dist < (55 if boss else 24):
                    missiles.remove(m)
                    if boss:
                        boss["health"] -= 4 if 16 in extra["skills"] else 2
                    else:
                        t.update(new_blob())
                        targets.remove(t)
                        score += 1
                    continue
            m[0] += m[2]
            m[1] += m[3]
            if not -50 < m[1] < HEIGHT + 50:
                missiles.remove(m)

        # --- Boss movement and damage ---
        if boss:
            boss["y"] += (1.5 if boss["y"] < 130 else BOSS_SPEED) * slow
            boss["x"] += boss["side"] * slow
            if not 80 < boss["x"] < WIDTH - 80:
                boss["side"] *= -1
            up = HEIGHT - 70 - boss["y"]
            for lean, time_left in shots:
                if time_left == BEAM_TIME - 1 and min(abs(boss["x"] - gx - lean * up) for gx in gun_positions()) < 65:
                    boss["health"] -= 2 if 2 in extra["skills"] else 1
            if active["V Light"] and abs(boss["x"] - player_x) < 110:
                boss["health"] -= 0.24 if 17 in extra["skills"] else 0.12
            if boss["y"] > HEIGHT - 110:
                if active["C Shield"]:
                    boss["y"] = 130  # the shield shoves it back
                    active["C Shield"] = 0
                else:
                    game_over = True
            if boss["health"] <= 0:
                boss = None
                next_boss += BOSS_EVERY
                score += POINTS_PER_LEVEL

    while score >= extra["next_life"]:
        extra["lives"] += 1
        extra["next_life"] += 40 if 9 in extra["skills"] else LIFE_EVERY

    if game_over and (warp["spare"] or extra["lives"]):  # use up a life
        if warp["spare"]:
            warp["spare"] = 0
        else:
            extra["lives"] -= 1
        game_over = False
        sfx("hurt")
        blobs = [new_blob() for _ in range(5)]
        if boss:
            boss["y"] = 130

    play_music("calm" if in_hangar or warp["mode"] or extra["open"] else "boss" if boss else "battle")
    if score > last_score:
        sfx("boom")
    last_score = score

    if in_hangar:
        draw_hangar()
        pygame.display.flip()
        clock.tick(60)
        continue

    if extra["open"]:
        draw_tree(score)
        pygame.display.flip()
        clock.tick(60)
        continue

    # --- Inside the wormhole (the main battle is paused) ---
    if warp["mode"] and not game_over:
        warp["timer"] += 1
        if warp["mode"] == "enter":
            draw_cutscene(warp["timer"], "Entering the wormhole...")
            if warp["timer"] >= 180:
                kinds = random.sample(["Recharge", "Rapid laser", "Spare hull"], 3)
                warp.update(mode="bonus", timer=0, message="Shoot to find hidden power-ups!",
                            items=[{"kind": k, "x": 120 + i * 180 + random.randint(-40, 40),
                                    "y": random.randint(120, 350), "found": False}
                                   for i, k in enumerate(kinds)])
        elif warp["mode"] == "leave":
            draw_cutscene(warp["timer"], "Returning to battle...")
            if warp["timer"] >= 180:
                warp.update(mode=None, wait=1800)
        else:
            keys = pygame.key.get_pressed()
            velocity += (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * ENGINES[ship["engine"]][1]
            velocity *= ENGINES[ship["engine"]][2]
            player_x = max(25, min(WIDTH - 25, player_x + velocity))
            screen.fill((30, 5, 50))
            draw_portal(WIDTH // 2, 250, 260, warp["timer"])
            for item in warp["items"][:]:
                if not item["found"]:
                    if any(t > 0 and abs(item["x"] - player_x - lean * (HEIGHT - 70 - item["y"])) < 30 for lean, t in shots):
                        item["found"] = True
                    elif warp["timer"] % 90 < 10:  # a faint glint gives a clue
                        pygame.draw.circle(screen, (255, 255, 255), (item["x"], item["y"]), 2)
                    continue
                item["y"] += 2.5
                pygame.draw.circle(screen, (255, 220, 80), (item["x"], item["y"]), 18)
                label = font.render(item["kind"], True, (255, 255, 255))
                screen.blit(label, label.get_rect(center=(item["x"], item["y"] - 30)))
                if item["y"] > HEIGHT - 60 and abs(item["x"] - player_x) < 45:
                    if item["kind"] == "Recharge":
                        for name in ABILITIES:
                            cooldown[name] = 0
                    elif item["kind"] == "Rapid laser":
                        warp["rapid"] = 1200
                    else:
                        warp["spare"] = 1
                    warp["message"] = f"Got {item['kind']}!"
                    sfx("power")
                    warp["items"].remove(item)
                elif item["y"] > HEIGHT + 20:
                    item["y"] = 100  # missed it: it drops again
            for shot in shots:
                if shot[1] > 0:
                    pygame.draw.line(screen, (255, 40, 80), (player_x, HEIGHT - 70), (player_x + shot[0] * (HEIGHT - 70), 0), 6)
                shot[1] -= 1
            shots = [b for b in shots if b[1] > BEAM_TIME - BEAM_GAP]
            draw_ship(int(player_x), HEIGHT - 35)
            seconds = max(0, 15 - warp["timer"] // 60)
            for row, text in enumerate((warp["message"], f"Time: {seconds}")):
                screen.blit(font.render(text, True, (255, 255, 255)), (10, 10 + row * 28))
            if warp["timer"] >= 900 or not warp["items"]:
                warp.update(mode="leave", timer=0)
                shots = []
        pygame.display.flip()
        clock.tick(60)
        continue

    if sector_number(score) != current_sector:  # a new section of space
        arriving = sector_number(score) > current_sector  # not after a restart
        current_sector = sector_number(score)
        if arriving:
            play_music("calm")
            if not galaxy_cutscene(GALAXIES[current_sector % len(GALAXIES)]):
                break
            shots, missiles, velocity = [], [], 0.0
            if current_sector % 2 == 1:  # every other galaxy is a survival zone
                prize = run_survival(GALAXIES[current_sector % len(GALAXIES)])
                if prize is None:
                    break
                extra["lives"] += prize

    if landing:  # the space battle waits while you explore
        prize = run_surface(score)
        if prize is None:
            break
        extra["lives"] += prize
        landing, beacon, beacon_wait = False, None, 2400
        shots, velocity = [], 0.0

    # --- A landing zone appears now and then ---
    if not game_over:
        if beacon:
            beacon[1] += 0.6
            if beacon[1] > HEIGHT:
                beacon, beacon_wait = None, 2400
        elif boss is None and not warp["portal"]:
            beacon_wait -= 1
            if beacon_wait <= 0:
                beacon = [random.randint(100, WIDTH - 100), -40]

    # --- A wormhole opens now and then ---
    if not game_over:
        warp["rapid"] = max(0, warp["rapid"] - 1)
        if warp["portal"]:
            warp["portal"][1] += 0.6
            if warp["portal"][1] > HEIGHT:
                warp.update(portal=None, wait=1800)
        elif boss is None:
            warp["wait"] -= 1
            if warp["wait"] <= 0:
                warp["portal"] = [random.randint(80, WIDTH - 80), -50]

    # --- Update ---
    if not game_over:
        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            velocity -= ENGINES[ship["engine"]][1]
        if keys[pygame.K_RIGHT]:
            velocity += ENGINES[ship["engine"]][1]
        velocity *= ENGINES[ship["engine"]][2]
        player_x += velocity
        if player_x < 25 or player_x > WIDTH - 25:
            player_x = max(25, min(WIDTH - 25, player_x))
            velocity *= -BOUNCE

        for shot in shots:
            shot[1] -= 1
        shots = [s for s in shots if s[1] > BEAM_TIME - BEAM_GAP]

        level = score // POINTS_PER_LEVEL + 1
        speed = (START_SPEED + (level - 1) * SPEED_PER_LEVEL) * (0.85 if 8 in extra["skills"] else 1)

        for name in ABILITIES:
            active[name] = max(0, active[name] - 1)
            cooldown[name] = max(0, cooldown[name] - 1)
        slow = 0.35 if active["X Slow"] else 1

        # --- Boss arrives ---
        if boss is None and level >= next_boss:
            health = BOSS_HEALTH * (next_boss // BOSS_EVERY)
            boss = {"x": WIDTH / 2, "y": -60.0, "side": 1.0, "health": health, "max": health}

        drones = blobs if boss is None else []  # drones wait during a boss fight
        for blob in drones:
            blob["x"] += blob["drift"] * 0.4 * slow
            # wobble up and down while falling, like it is hovering
            blob["y"] += (speed + math.sin(pygame.time.get_ticks() / 200 + blob["drift"]) * 0.1) * slow
            if blob["x"] < 20 or blob["x"] > WIDTH - 20:
                blob["drift"] *= -1  # bounce off the walls

            # Is this enemy touching a beam that is switched on?
            up = HEIGHT - 70 - blob["y"]  # distance above the ship's nose
            for lean, time_left in shots:
                if time_left > 0 and blob["y"] > 0 and up > 0 and min(abs(blob["x"] - gx - lean * up) for gx in gun_positions()) < (36 if 3 in extra["skills"] else 22):
                    blob.update(new_blob())
                    score += 1
                    break

            if active["V Light"] and blob["y"] > 0 and abs(blob["x"] - player_x) < 60:
                blob.update(new_blob())
                score += 1

            if blob["y"] > HEIGHT - 60:
                if active["C Shield"]:
                    blob.update(new_blob())  # the shield destroys it
                else:
                    game_over = True

    # --- Draw ---
    draw_sky(score)
    draw_cockpit()
    draw_radar([] if boss else blobs, player_x)  # no drone dots during a boss

    if active["C Shield"]:  # shield glow around your window
        pygame.draw.rect(screen, (120, 220, 255), (0, 0, WIDTH, 560), 4)
    for row, name in enumerate(ABILITIES):
        if active[name]:
            status, color = "ON", (255, 230, 80)
        elif cooldown[name]:
            status, color = f"{cooldown[name] // 60 + 1}s", (150, 150, 160)
        else:
            status, color = "ready", (170, 240, 120)
        screen.blit(font.render(f"{name}: {status}", True, color), (WIDTH - 200, 10 + row * 26))

    level = score // POINTS_PER_LEVEL + 1
    screen.blit(font.render(f"Score: {score}", True, (255, 255, 255)), (10, 10))
    screen.blit(font.render(f"Level: {level}", True, (255, 255, 255)), (10, 38))
    screen.blit(font.render(f"Extra lives: {extra['lives']}", True, (255, 130, 150)), (10, 66))
    if points_left(score) > 0:
        screen.blit(font.render(f"T: skill tree ({points_left(score)})", True, (255, 230, 80)), (10, 94))
    place = pygame.font.Font(None, 28).render(GALAXIES[sector_number(score) % len(GALAXIES)] + " Galaxy", True, (200, 200, 255))
    screen.blit(place, place.get_rect(center=(WIDTH // 2, 20)))
    if level > shown_level:  # just levelled up: show a banner for 2 seconds
        shown_level, banner_time = level, 120
    if banner_time and not game_over:
        banner_time -= 1
        banner = font.render(f"Level {level}!", True, (255, 230, 80))
        screen.blit(banner, banner.get_rect(center=(WIDTH // 2, HEIGHT // 3)))
    if beacon and not game_over:
        bx, by = project(beacon[0], beacon[1], player_x)[:2]
        pygame.draw.circle(screen, (110, 255, 170), (bx, by), 28, 4)
        hint = font.render("Press DOWN to land", True, (150, 255, 190))
        screen.blit(hint, hint.get_rect(center=(bx, by + 48)))

    if game_over:
        message = font.render("Game over! R: restart   H: hangar", True, (255, 255, 255))
        screen.blit(message, message.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

    pygame.display.flip()
    clock.tick(60)  # 60 frames per second

pygame.quit()
