import array
import json
import math
import os
import random
import shutil
import subprocess
import sys
import time
import weakref
import io
import zipfile
import pygame
from pygame._sdl2 import controller

# 1. Setup
os.environ.setdefault("SDL_APP_ID", "VoidSquadron")
os.environ.setdefault("SDL_VIDEO_WAYLAND_WMCLASS", "VoidSquadron")
os.environ.setdefault("SDL_VIDEO_X11_WMCLASS", "VoidSquadron")
pygame.init()
WIDTH, HEIGHT = 600, 700
TEXT_SIZE = 0.9  # UI lettering, compared with the 3-pixel art grid
text_art = weakref.WeakSet()  # every picture of UI words


class GameScreen(pygame.Surface):
    """Remembers where words were put, so that pixelizing the picture leaves them sharp."""

    def blit(self, source, dest, *args, **kwargs):
        box = super().blit(source, dest, *args, **kwargs)
        if source in text_art and hasattr(self, "text_boxes"):
            self.text_boxes.append(box)
        return box


screen = GameScreen((WIDTH, HEIGHT))  # the game draws here, then it is shown in the window
screen.text_boxes = []

# ---- Cartoon style: inked shapes, chunky text and our own glass buttons ----
INK = (22, 10, 40)
plain = {name: getattr(pygame.draw, name) for name in ("polygon", "circle", "ellipse", "rect")}


def inked(name, before_width):
    """Wrap a pygame shape so that sprite-sized filled shapes get a dark cartoon outline."""
    draw = plain[name]

    def shape_with_ink(surface, color, *args, **options):
        box = draw(surface, color, *args, **options)
        width = options.get("width", args[before_width] if len(args) > before_width else 0)
        if surface is screen and width == 0 and min(box.size) >= 9 and max(box.size) <= 170:
            extra_options = {k: v for k, v in options.items() if k != "width"}
            draw(surface, INK, *args[:before_width], 3, **extra_options)
            if name == "circle" and 9 <= box.width // 2 <= 30:  # a little shine
                plain["circle"](surface, (255, 255, 255), (box.x + box.width * 0.32, box.y + box.height * 0.3),
                                box.width * 0.09)
        return box

    return shape_with_ink


for shape_name, position in (("polygon", 1), ("circle", 2), ("ellipse", 1), ("rect", 1)):
    setattr(pygame.draw, shape_name, inked(shape_name, position))


# our own rounded space lettering: (width, strokes) on a grid 4 units tall
text_cache = {}


# ---- Pixel lettering ----
# drawn dot by dot, on the same 3-pixel grid as the characters
BIG_FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110", "C": "01111 10000 10000 10000 10000 10000 01111",
    "D": "11110 10001 10001 10001 10001 10001 11110", "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10111 10001 10001 01110", "H": "10001 10001 10001 11111 10001 10001 10001", "I": "111 010 010 010 010 010 111",
    "J": "00111 00010 00010 00010 00010 10010 01100", "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 11001 10101 10011 10011 10001", "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000", "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100", "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 01010 01010 00100", "W": "10001 10001 10001 10101 10101 10101 01010", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111", "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "010 110 010 010 010 010 111", "2": "01110 10001 00001 00110 01000 10000 11111", "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110", "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000", "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    ":": "0 1 0 0 0 1 0", ".": "0 0 0 0 0 0 1", ",": "00 00 00 00 00 01 10",
    "!": "1 1 1 1 1 0 1", "?": "01110 10001 00001 00110 00100 00000 00100", "-": "000 000 000 111 000 000 000",
    "+": "000 010 010 111 010 010 000", "(": "01 10 10 10 10 10 01", ")": "10 01 01 01 01 01 10",
    "/": "001 001 010 010 010 100 100", "'": "1 1 0 0 0 0 0", "=": "000 000 111 000 111 000 000",
    "_": "00000 00000 00000 00000 00000 00000 11111",
    "%": "11001 11010 00010 00100 01000 01011 10011",
}
SMALL_FONT = {
    "A": "010 101 111 101 101", "B": "110 101 110 101 110", "C": "011 100 100 100 011",
    "D": "110 101 101 101 110", "E": "111 100 110 100 111", "F": "111 100 110 100 100",
    "G": "011 100 101 101 011", "H": "101 101 111 101 101", "I": "111 010 010 010 111",
    "J": "001 001 001 101 010", "K": "101 101 110 101 101", "L": "100 100 100 100 111",
    "M": "10001 11011 10101 10001 10001", "N": "1001 1101 1011 1001 1001", "O": "010 101 101 101 010",
    "P": "110 101 110 100 100", "Q": "010 101 101 110 011", "R": "110 101 110 101 101",
    "S": "011 100 010 001 110", "T": "111 010 010 010 010", "U": "101 101 101 101 111",
    "V": "101 101 101 101 010", "W": "10001 10001 10101 11011 10001", "X": "101 101 010 101 101",
    "Y": "101 101 010 010 010", "Z": "111 001 010 100 111", "0": "111 101 101 101 111",
    "1": "010 110 010 010 111", "2": "110 001 010 100 111", "3": "110 001 010 001 110",
    "4": "101 101 111 001 001", "5": "111 100 110 001 110", "6": "011 100 110 101 010",
    "7": "111 001 010 010 010", "8": "010 101 010 101 010", "9": "010 101 011 001 110",
    ":": "0 1 0 1 0", ".": "0 0 0 0 1", ",": "00 00 00 01 10",
    "!": "1 1 1 0 1", "?": "110 001 010 000 010", "-": "000 000 111 000 000",
    "+": "000 010 111 010 000", "(": "01 10 10 10 01", ")": "10 01 01 01 10",
    "/": "001 001 010 100 100", "'": "1 1 0 0 0", "=": "000 111 000 111 000",
    "_": "000 000 000 000 111",
    "%": "101 001 010 100 101",
}
DOT = 3


def pixel_text(text, size, color):
    """Capitals built from square dots, with the sprites' dark outline around bright words."""
    font_table, dot = (SMALL_FONT, DOT) if size <= 28 else (BIG_FONT, DOT if size < 48 else DOT * 2)

    def measure(table):
        return sum(3 if c == " " else len(table[c].split()[0]) + 1 for c in text) + 1

    if measure(font_table) * dot > WIDTH - 8:  # keep long lines on the screen
        font_table, dot = SMALL_FONT, DOT
    tall = len(font_table["A"].split())
    art = pygame.Surface((max(1, measure(font_table)), tall + 2), pygame.SRCALPHA)
    x = 1
    for char in text:
        if char == " ":
            x += 3
            continue
        rows = font_table[char].split()
        for y, row in enumerate(rows):
            for i, bit in enumerate(row):
                if bit == "1":
                    art.set_at((x + i, y + 1), color)
        x += len(rows[0]) + 1
    if sum(tuple(color)[:3]) >= 200:
        ink = pygame.mask.from_surface(art).to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
        edged = pygame.Surface(art.get_size(), pygame.SRCALPHA)
        for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            edged.blit(ink, step)
        edged.blit(art, (0, 0))
        art = edged
    wide, tall = art.get_width() * dot, art.get_height() * dot
    big = pygame.transform.scale(art, (wide * 9, tall * 9))  # enlarge first, so the smaller size stays crisp
    return pygame.transform.smoothscale(big, (round(wide * TEXT_SIZE), round(tall * TEXT_SIZE)))


class ToonFont(pygame.font.Font):
    """All game text: pixel capitals to match the characters."""

    def __init__(self, name, size):
        super().__init__(name, size)
        self.points = size

    def render(self, text, antialias, color, background=None):
        text = str(text).upper()
        key = (text, self.points, tuple(color))
        if key not in text_cache:
            if any(char != " " and char not in SMALL_FONT for char in text):
                return super().render(text, False, color)  # a symbol we have not drawn
            if len(text_cache) > 600:
                text_cache.clear()
            text_cache[key] = pixel_text(text, self.points, color)
        text_art.add(text_cache[key])
        return text_cache[key]


def toon_eyes(x, y, gap, size):
    """A pair of cartoon eyes that look a little downward."""
    for side in (-1, 1):
        spot = (x + side * gap, y)
        plain["circle"](screen, INK, spot, size + 2)
        plain["circle"](screen, (255, 255, 255), spot, size)
        plain["circle"](screen, INK, (spot[0] - side * size * 0.2, y + size * 0.25), size * 0.5)


def chunky_line(draw):
    def thick(surface, color, start, end, width=1):
        if surface.get_width() >= WIDTH:
            width = max(DOT, int(width))
        return draw(surface, color, start, end, width)
    return thick


def chunky_lines(draw):
    def thick(surface, color, closed, points, width=1):
        if surface.get_width() >= WIDTH:
            width = max(DOT, int(width))
        return draw(surface, color, closed, points, width)
    return thick


def chunky_circle(draw):
    def thick(surface, color, center, radius, width=0, *args, **kwargs):
        if surface.get_width() >= WIDTH:
            radius = max(2, radius)
            width = max(DOT, int(width)) if width else 0
        return draw(surface, color, center, radius, width, *args, **kwargs)
    return thick


pygame.draw.line = chunky_line(pygame.draw.line)
pygame.draw.lines = chunky_lines(pygame.draw.lines)
pygame.draw.circle = chunky_circle(pygame.draw.circle)
plain["circle"] = chunky_circle(plain["circle"])


shown_words = []  # where the words were on the last picture


def pixelize(surface):
    """Put a whole picture on the characters' grid: one color for every 3x3 square."""
    wide, tall = surface.get_width(), surface.get_height()
    keep = []  # the words, exactly as drawn (including anything laid over them)
    for box in getattr(surface, "text_boxes", []):
        left, top = box.left // DOT * DOT, box.top // DOT * DOT
        area = pygame.Rect(left, top, -(-(box.right - left) // DOT) * DOT, -(-(box.bottom - top) // DOT) * DOT)
        area = area.clip(surface.get_rect())
        if area.width and area.height:
            keep.append((area.topleft, surface.subsurface(area).copy()))
    cut = surface.subsurface((0, 0, wide - wide % DOT, tall - tall % DOT))
    little = pygame.transform.scale(cut, (cut.get_width() // DOT, cut.get_height() // DOT))
    surface.blit(pygame.transform.scale(little, cut.get_size()), (0, 0))
    if tall % DOT:  # fill the thin strip left at the bottom
        surface.blit(surface.subsurface((0, cut.get_height() - 1, wide, 1)).copy(), (0, cut.get_height()))
    for spot, patch in keep:
        surface.blit(patch, spot)
    if hasattr(surface, "text_boxes"):
        shown_words[:] = surface.text_boxes
        surface.text_boxes.clear()


own_pixels = []  # a screen that has already done this itself, so its title stays smooth


button_cache = {}
# the color of each face button, as printed on the controller
FACE_COLORS = {"Cross": (110, 170, 255), "Circle": (255, 100, 110), "Square": (255, 130, 210),
               "Triangle": (90, 235, 180), "A": (100, 225, 90), "B": (255, 90, 90), "X": (80, 170, 255),
               "Y": (255, 210, 70)}


def put_centered(art, mark, spot):
    """Place lettering by the pixels you can see, not by its empty margins."""
    art.blit(mark, mark.get_rect(topleft=(0, 0)).move(spot[0] - mark.get_bounding_rect().centerx,
                                                      spot[1] - mark.get_bounding_rect().centery))


def draw_badge(art, icon, h):
    """A keycap for the keyboard or a round button for a controller. Returns where it ends."""
    kind, name = icon.split(":", 1)
    tall = h - 8 if h < 36 else h - 14
    if kind == "pad" and name.startswith("D-pad "):
        x, y, arm = 7 + tall // 2, h // 2, max(2, tall // 6)
        arms = {"up": (x - arm, y - tall // 2, arm * 2, tall // 2), "down": (x - arm, y, arm * 2, tall // 2),
                "left": (x - tall // 2, y - arm, tall // 2, arm * 2), "right": (x, y - arm, tall // 2, arm * 2)}
        for way, box in arms.items():
            plain["rect"](art, (255, 230, 80) if way == name[6:] else (150, 140, 180), box)
        return 7 + tall
    if kind == "pad" and name in FACE_COLORS:
        color, spot = FACE_COLORS[name], (7 + tall // 2, h // 2)
        x, y, r = *spot, tall * 0.24
        plain["circle"](art, (16, 10, 30), spot, tall / 2)
        plain["circle"](art, color, spot, tall / 2, 2)
        line = max(2, tall // 10)
        if name == "Cross":
            for side in (-1, 1):
                pygame.draw.line(art, color, (x - r, y - r * side), (x + r, y + r * side), line + 1)
        elif name == "Circle":
            plain["circle"](art, color, spot, r * 1.15, line)
        elif name == "Square":
            plain["rect"](art, color, (x - r, y - r, r * 2 + 1, r * 2 + 1), line)
        elif name == "Triangle":
            plain["polygon"](art, color, [(x, y - r * 1.3), (x + r * 1.25, y + r), (x - r * 1.25, y + r)], line)
        else:
            mark = ToonFont(None, int(tall * 1.15)).render(name, True, color)
            put_centered(art, mark, spot)
        return 7 + tall
    # keycaps are light; shoulder and menu buttons on a controller are dark
    face, ink = ((235, 236, 248), (30, 20, 55)) if kind == "key" else ((16, 10, 30), (255, 255, 255))
    mark = ToonFont(None, max(15, int(tall * 0.8))).render(name, True, ink)
    cap = pygame.Rect(0, 0, max(tall, mark.get_width() + 8), tall)
    cap.midleft = (7, h // 2)
    plain["rect"](art, face, cap, border_radius=6)
    plain["rect"](art, INK if kind == "key" else (210, 210, 230), cap, 2, border_radius=6)
    put_centered(art, mark, cap.center)
    return cap.right


def glass_button(rect, label, color, surface=None, icon="", lit=False, size=30):
    """A dark glass button with a colored glow, an inked rim and an optional badge."""
    surface = screen if surface is None else surface
    rect = pygame.Rect(rect)
    key = (rect.size, label, tuple(color), icon, lit, size)
    if key not in button_cache:
        if len(button_cache) > 300:
            button_cache.clear()
        w, h = rect.size
        art = pygame.Surface((w, h), pygame.SRCALPHA)
        round_off = max(8, int(h * 0.36))
        body = art.get_rect()
        plain["rect"](art, (34, 20, 66, 225), body, border_radius=round_off)
        glow = pygame.Surface((w, h), pygame.SRCALPHA)
        for i in range(7):  # light pooling at the bottom of the glass
            spread = pygame.Rect(0, 0, w * (0.85 - i * 0.09), h * (0.75 - i * 0.08))
            spread.center = (w // 2, h - 2)
            plain["ellipse"](glow, (*color, 34 if not lit else 60), spread)
        art.blit(glow, (0, 0))
        shine = pygame.Surface((w, h), pygame.SRCALPHA)
        plain["rect"](shine, (255, 255, 255, 40), (7, 5, w - 14, h * 0.34), border_radius=round_off)
        art.blit(shine, (0, 0))
        plain["rect"](art, INK, body, 4, border_radius=round_off)
        plain["rect"](art, color if lit else (185, 170, 235), body.inflate(-6, -6), 2, border_radius=round_off - 2)
        left, words = 0, []  # where the lettering sits inside this button
        if icon.startswith(("key:", "pad:")) and not label:  # a lone badge sits in the middle
            alone = pygame.Surface((w + 40, h), pygame.SRCALPHA)
            draw_badge(alone, icon, h)
            used = alone.get_bounding_rect()
            art.blit(alone, (w // 2 - used.centerx, 0))
            words.append(used.move(w // 2 - used.centerx, 0))
        elif icon.startswith(("key:", "pad:")):
            left = draw_badge(art, icon, h)
            words.append(pygame.Rect(3, 3, left, h - 6))
        elif icon:
            badge = pygame.Rect(0, 0, h - 16, h - 16)
            badge.midleft = (9, h // 2)
            plain["rect"](art, color, badge, border_radius=badge.width // 3)
            plain["rect"](art, INK, badge, 2, border_radius=badge.width // 3)
            x, y, r = *badge.center, badge.width * 0.28
            if icon == "go":
                plain["polygon"](art, INK, [(x - r * 0.7, y - r), (x + r, y), (x - r * 0.7, y + r)])
            elif icon == "cross":
                for side in (-1, 1):
                    plain["polygon"](art, INK, [(x - r - 2, y - r * side), (x - r, y - r * side - 2 * side),
                                               (x + r + 2, y + r * side), (x + r, y + r * side + 2 * side)])
            elif icon == "star":
                plain["polygon"](art, INK, [(x + math.cos(i * math.pi / 5 - math.pi / 2) * r * (1.4 if i % 2 == 0 else 0.6),
                                             y + math.sin(i * math.pi / 5 - math.pi / 2) * r * (1.4 if i % 2 == 0 else 0.6))
                                            for i in range(10)])
            else:
                mark = ToonFont(None, max(14, int(badge.height * 0.95))).render(icon, True, INK)
                art.blit(mark, mark.get_rect(center=badge.center))
            left = badge.right
        if label:
            text = ToonFont(None, size).render(label, True, (255, 255, 255))
            room = w - left - 14
            if text.get_width() > room:
                text = ToonFont(None, 22).render(label, True, (255, 255, 255))  # the narrower letters
            words.append(art.blit(text, text.get_rect(center=((left + w) // 2, h // 2))))
        button_cache[key] = art, words
    art, words = button_cache[key]
    surface.blit(art, rect)
    if hasattr(surface, "text_boxes"):
        surface.text_boxes.extend(box.move(rect.topleft) for box in words)


MINT, PINK, SUN, AQUA, PLUM = (80, 235, 110), (255, 80, 170), (255, 196, 70), (80, 205, 255), (190, 140, 255)

# ---- Device detection, touch buttons and settings ----
ON_PHONE = (hasattr(sys, "getandroidapilevel") or "ANDROID_ARGUMENT" in os.environ
            or "ANDROID_ROOT" in os.environ or sys.platform == "ios")
# inside a packaged app, keep settings and music next to the app itself
GAME_FOLDER = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
PANEL = 300  # height of the touch button area under the game
MODES = ["Auto", "Touch", "Keyboard"]
SETTINGS_FILE = os.path.join(GAME_FOLDER, "void_settings.json")
settings = {"controls": "Auto", "music": True, "sound": True, "pad_type": "Auto", "binds": {},
            "music_source": "Game", "music_folder": "", "display": "Full screen", "resolution": "Auto",
            "music_volume": 100, "sound_volume": 100, "shake": True, "upscaler": "Sharp", "song": "Auto",
            "keep_song": False,
            "player_name": "dethdatgamer", "initials": "DDG"}
try:
    with open(SETTINGS_FILE) as file:
        settings.update(json.load(file))
except (OSError, ValueError):
    pass  # first run, or an unreadable file: use the defaults
# AMD FSR and NVIDIA Image Scaling are applied by gamescope (Linux), so the game starts itself inside it
GPU_UPSCALERS = {"AMD FSR": "fsr", "NVIDIA NIS": "nis"}
CAN_GPU_UPSCALE = sys.platform.startswith("linux") and not ON_PHONE
IN_GAMESCOPE = "GAMESCOPE_WAYLAND_DISPLAY" in os.environ or "GAME_IN_GAMESCOPE" in os.environ


def gamescope_command(screen_size, style):
    """Draw at two thirds of the monitor's size and let the graphics card scale that up."""
    wide, tall = screen_size
    game = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__)]
    return ["gamescope", "-w", str(wide * 2 // 3), "-h", str(tall * 2 // 3), "-W", str(wide), "-H", str(tall),
            "-F", GPU_UPSCALERS[style], "-f", "--"] + game


def run_in_gamescope():
    """Play through gamescope if Settings asks for it. Carries on normally if that is not possible."""
    style = settings.get("upscaler")
    if style not in GPU_UPSCALERS or not CAN_GPU_UPSCALE or IN_GAMESCOPE or not shutil.which("gamescope"):
        return
    pygame.display.init()
    command = gamescope_command(pygame.display.get_desktop_sizes()[0], style)
    pygame.display.quit()
    env = dict(os.environ, GAME_IN_GAMESCOPE="1", PYINSTALLER_RESET_ENVIRONMENT="1")
    if getattr(sys, "frozen", False):  # a built game points at its own libraries; gamescope needs the system's
        env.pop("LD_LIBRARY_PATH", None)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    started = time.time()
    try:
        code = subprocess.call(command, env=env)
    except OSError:
        return
    if code == 0 or time.time() - started > 15:
        sys.exit(code)  # you played and quit


if __name__ == "__main__":
    run_in_gamescope()
if settings["display"] not in ("Windowed", "Full screen", "Hybrid"):
    settings["display"] = "Windowed"
if not (settings["resolution"] == "Auto" or all(n.isdigit() and int(n) > 0 for n in str(settings["resolution"]).split("x"))
        and str(settings["resolution"]).count("x") == 1):
    settings["resolution"] = "Auto"

DEFAULT_FOLDER = os.path.join(GAME_FOLDER, "my_music")
settings["music_folder"] = settings["music_folder"] or DEFAULT_FOLDER
SONG_END, MENU_MOVE, MENU_PICK = pygame.USEREVENT + 1, pygame.USEREVENT + 2, -5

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
BUTTONS += [("SAVE", pygame.K_k, pygame.Rect(404, 122, 80, 40))]
BUTTONS += [("JUMP", pygame.K_j, pygame.Rect(150, 120, 68, 58))]
BUTTONS += [("FIRE", pygame.K_SPACE, pygame.Rect(420, 130, 164, 160))]


origin = [0, 0]  # where the game sits inside the picture; only phones move it
phone_real = [0, 0]  # the screen's size, in real pixels, that the picture was last shaped for
phone_window = [None]
phone_stale = [False]  # set when the app comes back and needs its picture rebuilt
EDGE = 40  # kept clear for a camera notch or hole


def screen_pixels():
    """The real size of the phone's screen right now. It changes when you turn the phone."""
    try:
        if phone_window[0] is None:
            from pygame._sdl2.video import Window
            phone_window[0] = Window.from_display_module()
        size = tuple(phone_window[0].size)
    except Exception:  # no window yet: ask about the monitor instead
        sizes = pygame.display.get_desktop_sizes()
        size = tuple(sizes[0]) if sizes else (0, 0)
    return size if min(size) > 0 else (1080, 2400)


def phone_layout(real_wide, real_tall):
    """A picture the same shape as the screen, so it reaches every edge.
    Returns its width and height, where the game goes in it, and the touch buttons."""
    keys = [(c, getattr(pygame, "K_" + c.lower())) for c in "ZXCVBN"]
    numbers = [(str(i + 1), pygame.K_1 + i) for i in range(9)]
    system = [("SET", pygame.K_ESCAPE), ("T", pygame.K_t), ("TAB", pygame.K_TAB), ("SAVE", pygame.K_k),
              ("R", pygame.K_r), ("H", pygame.K_h), ("OK", pygame.K_RETURN)]
    arrows = (("UP", pygame.K_UP, 1, 0), ("LEFT", pygame.K_LEFT, 0, 1),
              ("RIGHT", pygame.K_RIGHT, 2, 1), ("DOWN", pygame.K_DOWN, 1, 2))
    buttons = []

    def put(label, key, x, y, w, h):
        buttons.append((label, key, pygame.Rect(int(x), int(y), int(w), int(h))))

    if real_tall >= real_wide:  # upright: the game on top, the buttons underneath
        tall = max(1140, round(WIDTH * real_tall / real_wide))
        wide = max(WIDTH, round(tall * real_wide / real_tall))
        gx, gy = (wide - WIDTH) // 2, EDGE
        below = gy + HEIGHT
        top, room = below + 206, tall - below - 214
        size = min(128, room // 3)
        pad_top = top + (room - 3 * size) // 2
        for i, (label, key) in enumerate(numbers):
            put(label, key, gx + 3 + i * 66, below + 4, 62, 58)
        for i, (label, key) in enumerate(keys):
            put(label, key, gx + 3 + i * 100, below + 68, 94, 70)
        for i, (label, key) in enumerate(system):
            put(label, key, gx + 3 + i * 85, below + 144, 81, 56)
        for label, key, column, row in arrows:
            put(label, key, gx + 6 + column * size, pad_top + row * size, size - 4, size - 4)
        put("JUMP", pygame.K_j, gx + 402, top, 192, room * 2 // 5 - 6)
        put("FIRE", pygame.K_SPACE, gx + 402, top + room * 2 // 5, 192, room - room * 2 // 5)
    else:  # sideways: the game in the middle, the buttons on both sides
        wide = max(1240, round(HEIGHT * real_wide / real_tall))
        tall = max(HEIGHT, round(wide * real_tall / real_wide))
        gx, gy = (wide - WIDTH) // 2, (tall - HEIGHT) // 2
        room = min(390, gx - EDGE - 8)  # width of one side's buttons
        left, right = EDGE, wide - EDGE - room
        for i, (label, key) in enumerate(keys):
            put(label, key, left + i % 3 * room // 3, 12 + i // 3 * 78, room // 3 - 6, 70)
        size = min(room // 3, (tall - 190) // 3, 140)
        for label, key, column, row in arrows:
            put(label, key, left + column * size, tall - 3 * size - 14 + row * size, size - 4, size - 4)
        for i, (label, key) in enumerate(numbers):
            put(label, key, right + i % 3 * room // 3, 12 + i // 3 * 58, room // 3 - 6, 52)
        for i, (label, key) in enumerate(system):
            put(label, key, right + i % 4 * room // 4, 190 + i // 4 * 58, room // 4 - 6, 52)
        put("JUMP", pygame.K_j, right, 310, room - 6, 110)
        put("FIRE", pygame.K_SPACE, right, 428, room - 6, tall - 440)
    return wide, tall, (gx, gy), buttons


def shape_for_phone():
    """Lay the picture out for the screen as it is now."""
    global PANEL
    phone_real[:] = screen_pixels()
    wide, tall, spot, buttons = phone_layout(*phone_real)
    origin[:] = spot
    PANEL = tall - HEIGHT
    # buttons are kept relative to the strip under the game, the way button_at() looks for them
    BUTTONS[:] = [(label, key, rect.move(-spot[0], -spot[1] - HEIGHT)) for label, key, rect in buttons]
    return wide, tall


phone_art = {}  # the backdrop with the buttons on it, redrawn only when something changes


def phone_frame(picture, size):
    """Put the game into the phone's picture: stars to every edge, the buttons, then the game."""
    pressed = tuple(label for label, key, _ in BUTTONS if key in fingers.values())
    if phone_art.get("for") != (size, pressed):
        art = pygame.Surface(size)
        art.fill((12, 4, 28))
        for i in range(size[0] * size[1] // 9000):
            plain["circle"](art, (120, 100, 200), ((i * 197 + i * i * 7) % size[0], (i * 331) % size[1]), 1 + i % 2)
        tints = {"FIRE": PINK, "JUMP": MINT, "OK": MINT, "SET": PLUM, "R": SUN, "H": SUN, "T": SUN, "TAB": SUN}
        for label, key, rect in BUTTONS:
            glass_button(rect.move(origin[0], origin[1] + HEIGHT), label,
                         tints.get(label, PLUM if label.isdigit() else AQUA), surface=art,
                         lit=label in pressed, size=44 if label == "FIRE" else 30)
        phone_art.update({"for": (size, pressed), "art": art})
    picture.blit(phone_art["art"], (0, 0))
    picture.blit(screen, origin)


def touch_mode():
    if ON_PHONE:
        return True
    if settings["controls"] == "Auto":
        return ON_PHONE or saw_touch
    return settings["controls"] == "Touch"


DISPLAYS = ["Windowed", "Full screen", "Full screen fit", "Hybrid"]  # "fit" keeps the game's shape
COMMON_SIZES = [(600, 700), (900, 1050), (1024, 768), (1280, 720), (1280, 800), (1366, 768), (1600, 900),
                (1920, 1080), (1920, 1200), (2560, 1080), (2560, 1440), (3440, 1440), (3840, 2160)]
view = pygame.Rect(0, 0, WIDTH, HEIGHT)  # where the game sits inside the window
phone_size = (WIDTH, 1300)
canvas = None  # the game plus the touch buttons, at their true size


def game_size():
    if ON_PHONE:
        return phone_size
    return WIDTH, HEIGHT + PANEL if touch_mode() else HEIGHT


def monitor_size():
    """Ask the system how big your main monitor is."""
    sizes = pygame.display.get_desktop_sizes()
    return sizes[0] if sizes and min(sizes[0]) > 0 else (WIDTH, HEIGHT)


def resolutions():
    """Auto, then 1920x1080 and every common size that fits your monitor, then the monitor's own size."""
    wide, tall = monitor_size()
    fits = {(w, h) for w, h in COMMON_SIZES if w <= wide and h <= tall} | {(wide, tall), (1920, 1080)}
    return ["Auto"] + [f"{w}x{h}" for w, h in sorted(fits)]


def open_window():
    """Windowed: a normal resizable window. Full screen: fills the monitor.
    Hybrid: a borderless window as tall as the screen, with your desktop visible beside it."""
    global window, canvas, phone_size
    if ON_PHONE:
        phone_size = shape_for_phone()
        phone_art.clear()
    wide, tall = game_size()
    canvas = pygame.Surface((wide, tall))
    desk_wide, desk_tall = monitor_size()
    os.environ["SDL_VIDEO_CENTERED"] = "1"
    chosen = None  # a resolution you picked, or None for automatic
    if settings["resolution"] in resolutions()[1:] and not ON_PHONE:
        chosen = tuple(int(n) for n in settings["resolution"].split("x"))
    if ON_PHONE:  # draw at the game's own size; the phone stretches it to fit, which is much faster
        os.environ["SDL_RENDER_SCALE_QUALITY"] = "0"
        # let the screen turn any way up (RESIZABLE is what allows the turn)
        os.environ["SDL_IOS_ORIENTATIONS"] = "LandscapeLeft LandscapeRight Portrait PortraitUpsideDown"
        os.environ["SDL_HINT_RENDER_SCALE_QUALITY"] = "1"  # stops pygame shrinking the picture after a pause
        window = pygame.display.set_mode((wide, tall), pygame.FULLSCREEN | pygame.SCALED | pygame.RESIZABLE)
    elif settings["display"].startswith("Full screen"):
        window = pygame.display.set_mode(chosen or (desk_wide, desk_tall), pygame.FULLSCREEN)
    elif settings["display"] == "Hybrid":
        high = min(desk_tall, chosen[1]) if chosen else desk_tall
        window = pygame.display.set_mode((wide * high // tall, high), pygame.NOFRAME)
    elif chosen:
        window = pygame.display.set_mode(chosen, pygame.RESIZABLE)
    else:  # Auto: as large as your monitor comfortably allows
        k = min((desk_tall - 80) / tall, desk_wide / wide) if desk_tall > 200 else 1.0
        window = pygame.display.set_mode((int(wide * k), int(tall * k)), pygame.RESIZABLE)


def to_game(x, y):
    """Turn a spot in the window into a spot in the game."""
    return ((x - view.x) * game_size()[0] / view.width - origin[0],
            (y - view.y) * game_size()[1] / view.height - origin[1])


title_wall = []  # extra clips that play beside the title screen


def fill_edges():
    """Cover the parts of the screen the game does not reach, without stretching the game."""
    sides = [pygame.Rect(0, 0, view.left, window.get_height()),
             pygame.Rect(view.right, 0, window.get_width() - view.right, window.get_height())]
    if title_wall and view.height == window.get_height():  # more gameplay video on each side
        for strip, picture, step in zip(sides, title_wall, (-1, 1)):
            if strip.width <= 0:
                continue
            clip = pygame.transform.smoothscale(picture, view.size)
            window.set_clip(strip)
            spot = clip.get_rect(center=strip.center)
            while strip.colliderect(spot):  # repeat on very wide screens
                window.blit(clip, spot)
                spot.x += step * view.width
            window.set_clip(None)
        for x in (view.left - 3, view.right):
            window.fill((12, 4, 28), (x, 0, 3, window.get_height()))
        return
    # a soft, dim enlargement of the game itself
    small = pygame.transform.smoothscale(canvas.convert(), (36, 42))
    wide, tall = window.get_size()
    crop = pygame.Rect((0, 0), pygame.Rect(0, 0, wide, tall).fit(small.get_rect()).size)
    crop.center = small.get_rect().center
    pygame.transform.smoothscale(small.subsurface(crop), (wide, tall), window)
    window.fill((105, 105, 125), special_flags=pygame.BLEND_RGB_MULT)


hit_shake = [0]  # frames of shaking left after a hit


UPSCALERS = ["Sharp", "Even pixels", "Smooth", "Pixel art"] + (list(GPU_UPSCALERS) if CAN_GPU_UPSCALE else [])


def upscaler_name():
    """What the Settings line says, including what is still needed for a graphics card upscaler."""
    style = settings["upscaler"]
    if style not in GPU_UPSCALERS:
        return style
    if not shutil.which("gamescope"):
        return style + " (needs gamescope)"
    return style if IN_GAMESCOPE else style + " (restart game)"


def upscale(picture, size):
    """Grow the game's picture to fill the window, in the style chosen in Settings."""
    wide, tall = picture.get_size()
    if size[0] <= wide and size[1] <= tall:
        return pygame.transform.smoothscale(picture, size)  # shrinking
    style = settings["upscaler"]
    if style == "Smooth":
        return pygame.transform.smoothscale(picture, size)
    if style == "Pixel art":  # double it, rounding off the stair steps (Scale2x), then fit
        picture = pygame.transform.scale2x(picture)
    elif style == "Even pixels":  # whole-number growth first, so no pixel ends up wider than its neighbour
        factor = max(-(-size[0] // wide), -(-size[1] // tall))
        picture = pygame.transform.scale(picture, (wide * factor, tall * factor))
    else:
        return pygame.transform.scale(picture, size)
    return pygame.transform.smoothscale(picture, size)


def show():
    if (globals().get("song_length") and now_playing and not custom_on
            and pygame.time.get_ticks() - started >= song_length):
        play_music(wanted)
    hot[:] = hot_next  # what can be clicked on the picture about to appear
    hot_next.clear()
    """Scale the game, and the buttons if needed, to fit the real window."""
    global window, canvas, view
    if ON_PHONE and (phone_stale[0] or screen_pixels() != tuple(phone_real)):  # turned, or back from a pause
        phone_stale[0] = False
        fingers.clear()
        open_window()
    window = pygame.display.get_surface()  # it changes when you resize the window
    if canvas.get_size() != game_size():
        canvas = pygame.Surface(game_size())
    if own_pixels:
        own_pixels.clear()
    else:
        pixelize(screen)
    if ON_PHONE:
        phone_frame(canvas, game_size())
    else:
        canvas.blit(screen, (0, 0))
    if touch_mode() and not ON_PHONE:
        plain["rect"](canvas, (0, 0, 0), (0, HEIGHT, WIDTH, PANEL))
        tints = {"FIRE": PINK, "JUMP": MINT, "OK": MINT, "SET": PLUM, "R": SUN, "H": SUN, "T": SUN, "TAB": SUN}
        for label, key, rect in BUTTONS if SHOW_BUTTONS else []:  # hidden ones still work
            tint = tints.get(label, PLUM if label.isdigit() else AQUA)
            glass_button(rect.move(0, HEIGHT), label, tint, surface=canvas, lit=key in fingers.values(),
                         size=44 if label == "FIRE" else 30)
    if settings["display"] == "Full screen" and not ON_PHONE:
        view = window.get_rect()  # the picture covers the whole screen, edge to edge
    else:
        view = canvas.get_rect().fit(window.get_rect())  # keeps the shape, with black bars if needed
    window.fill((0, 0, 0))
    if view.width < window.get_width() - 2 or view.height < window.get_height() - 2:
        fill_edges()
    spot = view
    if hit_shake[0]:  # the whole picture jolts, then settles
        hit_shake[0] -= 1
        reach = max(1, hit_shake[0] * view.width // 600)
        spot = view.move(random.randint(-reach, reach), random.randint(-reach, reach))
    if view.size == canvas.get_size():
        window.blit(canvas, spot)
    else:
        window.blit(upscale(canvas, view.size), spot)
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
# the D-pad has its own codes (the stick uses the plain ones), so it can be given other jobs
DPAD = {"DUP": "UP", "DDOWN": "DOWN", "DLEFT": "LEFT", "DRIGHT": "RIGHT"}
STANDARD.update(DPAD)
RAW.update(DPAD)
JUMP = pygame.K_j  # side-scroll jump: J, the JUMP button, or Cross / A on a controller
PLAY_MAP = dict(ARROWS, A=[pygame.K_SPACE, pygame.K_RETURN], B=[pygame.K_UP, pygame.K_r], X=[pygame.K_z],
                Y=[pygame.K_x, pygame.K_h], LB=[pygame.K_c], RB=[pygame.K_v], LT=[pygame.K_b], RT=[pygame.K_n],
                Back=[pygame.K_t], Start=[pygame.K_ESCAPE])
HANGAR_MAP = dict(ARROWS, X=[pygame.K_1], Y=[pygame.K_2], B=[pygame.K_3], LB=[pygame.K_4], RB=[pygame.K_5],
                  RT=[pygame.K_6], LT=[pygame.K_7], Back=[pygame.K_8], UP=[pygame.K_9],
                  A=[pygame.K_RETURN], Start=[pygame.K_ESCAPE])
# side-scroll mode only: Cross / A jumps and Circle / B shoots
SIDE_MAP = dict(PLAY_MAP, A=[JUMP, pygame.K_RETURN], B=[pygame.K_SPACE])
side_scrolling = False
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
    usual = RAW if raw else STANDARD
    custom = settings["binds"].get(kind)
    return dict(DPAD, **custom) if custom else usual  # layouts saved before the D-pad was mappable keep working


def menu_action(iid, code):
    """What a controller input does in a menu. The stick and D-pad always steer, so you cannot get stuck."""
    if code in ARROWS or code in DPAD:
        return DPAD.get(code, code)
    action = pad_binds(pads[iid]["raw"]).get(code)
    if action is None or action in ARROWS:  # a button turned into a direction still works as itself here
        action = (RAW if pads[iid]["raw"] else STANDARD).get(code)
    return action


def code_name(code, usual):
    """What a physical input is called on your controller."""
    if code in DPAD:
        return "D-pad " + DPAD[code].lower()
    if code in usual:
        return BUTTON_NAMES[pad_type()][ACTIONS.index(usual[code])]
    return code or "none"


class BackToTitle(Exception):
    """Raised from anywhere in the game to drop what you are doing and show the title."""


on_title = False
combo_held = set()  # which of Select and Start are down


def pad_inputs(event):
    """read_pad, plus the Select + Start shortcut back to the title screen."""
    found = read_pad(event)
    if found and found[0] in pads:
        for code, down in found[1]:
            action = pad_binds(pads[found[0]]["raw"]).get(code)
            if action in ("Back", "Start"):
                (combo_held.add if down else combo_held.discard)(action)
        if len(combo_held) == 2 and not on_title:
            combo_held.clear()
            raise BackToTitle()
    return found


def read_pad(event):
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
        return event.instance_id, [("DLEFT", x < 0), ("DRIGHT", x > 0), ("DUP", y > 0), ("DDOWN", y < 0)]
    if event.type in (pygame.CONTROLLERAXISMOTION, pygame.JOYAXISMOTION):
        value = event.value if raw else event.value / 32767
        if event.axis == 0:
            return event.instance_id, [("LEFT", value < -0.5), ("RIGHT", value > 0.5)]
        if event.axis == 1:
            return event.instance_id, [("UP", value < -0.5), ("DOWN", value > 0.5)]
        return event.instance_id, [(f"a{event.axis}", value > 0.5)]
    down = event.type in (pygame.CONTROLLERBUTTONDOWN, pygame.JOYBUTTONDOWN)
    dpad = {11: "DUP", 12: "DDOWN", 13: "DLEFT", 14: "DRIGHT"}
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
    if code == "b7" and not pads[iid]["raw"]:  # left stick click: the status box
        toggle_status()
        return []
    if code == "b8" and not pads[iid]["raw"] and not globals().get("in_hangar"):
        fingers[source + (pygame.K_g,)] = pygame.K_g  # right stick click: Starbreaker
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_g)]
    if globals().get("in_hangar") or globals().get("extra", {}).get("open"):
        action = menu_action(iid, code)  # choosing screens always follow the D-pad
    if globals().get("in_hangar"):
        keys = HANGAR_MAP.get(action, [])
    elif globals().get("extra", {}).get("open"):  # skill tree: move a cursor, then buy
        column, row = divmod(tree_cursor, 3)
        column = (column + (action == "RIGHT") - (action == "LEFT")) % tree_columns()
        row = (row + (action == "DOWN") - (action == "UP")) % 3
        tree_cursor = column * 3 + row
        keys = {"A": [pygame.K_1 + tree_cursor], "B": [pygame.K_t], "Back": [pygame.K_t],
                "LB": [pygame.K_TAB], "RB": [pygame.K_TAB], "Start": [pygame.K_ESCAPE]}.get(action, [])
    else:
        keys = (SIDE_MAP if side_scrolling else PLAY_MAP).get(action, [])
    for key in keys:
        fingers[source + (key,)] = key
    return [pygame.event.Event(pygame.KEYDOWN, key=key) for key in keys]


def capture(kind):
    """Wait for the next key or controller button. Returns None if cancelled."""
    what = "key" if kind == "keys" else "button"
    while True:
        for event in real_get():
            if event.type == pygame.QUIT:
                pygame.event.post(event)
                return None
            if event.type == pygame.MOUSEBUTTONDOWN:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
                    return None
                if kind == "keys" and event.key not in RESERVED_KEYS:
                    return event.key
                continue
            found = pad_inputs(event)
            if found and kind == "pad":
                for code, down in found[1]:
                    if down and (code in DPAD or code[0] in "ab"):
                        return found[0], code
        screen.fill((12, 14, 32))
        for row, line in enumerate([f"Press the new {what}", f"{tok('ESC')} or click to cancel"]):
            draw_words(line, (WIDTH // 2, 300 + row * 60))
        show()
        clock.tick(30)


def controls_menu():
    """Change which keys and controller buttons do what. Returns False if the window is closed."""
    tab, choice = "pad" if pad_in_use() else "keys", 0
    while True:
        pad = next(iter(pads.values()), None)
        if tab == "keys":
            rows = [(action, key_label(bound_key(action))) for action, _, _ in KEY_ACTIONS]
        else:
            rows = []
            if pad:
                usual = RAW if pad["raw"] else STANDARD
                for job, action in zip(PAD_JOBS + MOVE_JOBS, ACTIONS + list(ARROWS)):
                    code = next((c for c, a in pad_binds(pad["raw"]).items() if a == action), None)
                    name = code_name(code, usual)
                    rows.append((job, name))
        spots = [pygame.Rect(34 + (i // 10) * 272, 128 + (i % 10) * 42, 260, 38) for i in range(len(rows))]
        spots += [pygame.Rect(70, 566, 220, 46), pygame.Rect(310, 566, 220, 46)]  # reset, back
        tabs = {"keys": pygame.Rect(70, 66, 220, 46), "pad": pygame.Rect(310, 66, 220, 46)}
        choice %= len(spots)
        picked = None
        for event in menu_events(len(spots)):
            if event.type == pygame.QUIT:
                return False
            if event.type == MENU_MOVE:
                choice = (choice + event.step) % len(spots)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                spot = to_game(*event.pos)
                tab = next((name for name, rect in tabs.items() if rect.collidepoint(spot)), tab)
                picked = next((i for i, rect in enumerate(spots) if rect.collidepoint(spot)), picked)
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
                    return True
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    choice = (choice + (1 if event.key == pygame.K_DOWN else -1)) % len(spots)
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
                    tab, choice = "pad" if tab == "keys" else "keys", 0
                elif event.key in (MENU_PICK, pygame.K_RETURN):
                    picked = choice
        if picked == len(spots) - 1:
            return True
        if picked == len(spots) - 2:
            if tab == "keys":
                settings["keys"] = {}
            else:
                settings["binds"] = {}
            save_settings()
        elif picked is not None and picked < len(rows):
            choice = picked
            answer = capture(tab)
            if answer is not None and tab == "keys":
                action = KEY_ACTIONS[picked][0]
                keys = {name: bound_key(name) for name, _, _ in KEY_ACTIONS}
                for name in keys:  # a key already in use swaps places
                    if keys[name] == answer:
                        keys[name] = keys[action]
                keys[action] = answer
                settings["keys"] = keys
                save_settings()
            elif answer is not None:
                iid, code = answer
                raw, action = pads[iid]["raw"], (ACTIONS + list(ARROWS))[picked]
                binds = dict(pad_binds(raw))
                old = next((c for c, a in binds.items() if a == action), None)
                other = binds.get(code)
                binds.pop(old, None)
                binds[code] = action
                if old and other and other != action:
                    binds[old] = other
                settings["binds"]["raw" if raw else "standard"] = binds
                save_settings()
            fingers.clear()
            continue
        screen.fill((12, 14, 32))
        title = font.render("CONTROLS", True, (255, 255, 255))
        screen.blit(title, title.get_rect(center=(WIDTH // 2, 36)))
        for name, rect in tabs.items():
            glass_button(rect, "Keyboard" if name == "keys" else "Controller", AQUA if name == tab else PLUM,
                         lit=name == tab, size=28)
        for i, (job, name) in enumerate(rows):
            glass_button(spots[i], job, (MINT, AQUA, PINK, SUN)[i % 4], lit=i == choice, size=22,
                         icon=("key:" if tab == "keys" else "pad:") + name.replace("Button ", ""))
        if not rows:
            none = font.render("No controller connected", True, (200, 200, 230))
            screen.blit(none, none.get_rect(center=(WIDTH // 2, 300)))
        glass_button(spots[-2], "Reset to defaults", SUN, lit=choice == len(spots) - 2, size=24)
        glass_button(spots[-1], "Back", PINK, lit=choice == len(spots) - 1, size=28)
        for row, line in enumerate([f"Click a line, or highlight it and press {tok('ENTER')}",
                                    f"{arrow_tok('Left')}{arrow_tok('Right')} keyboard or controller"]):
            draw_words(line, (WIDTH // 2, 638 + row * 28), (180, 200, 240), ToonFont(None, 22), size=26)
        show()
        clock.tick(30)


PAD_FOR = {"Z": "X", "X": "Y", "C": "LB", "V": "RB", "B": "LT", "N": "RT", "T": "Back",
           "UP": "B", "SPACE": "A", "ENTER": "A", "R": "B", "H": "Y", "ESC": "Start", "TAB": "RB"}
HANGAR_FOR = {"1": "X", "2": "Y", "3": "B", "4": "LB", "5": "RB", "6": "RT", "7": "LT", "8": "Back", "9": "UP", "ENTER": "A", "ESC": "Start"}
using_pad = False  # True while a controller is what you last used


def button_label(action):
    """What the button for this action is called on your controller."""
    pad = next(iter(pads.values()))
    code = next((c for c, a in pad_binds(pad["raw"]).items() if a == action), None)
    if code is None and action in ARROWS:
        return "D-pad " + action.lower()
    return code_name(code or action, RAW if pad["raw"] else STANDARD)


def pad_in_use():
    return using_pad and bool(pads)


def key_name(key, hangar=False):
    """The name to show on screen for a control: a keyboard key or a controller button."""
    if not pad_in_use():
        if touch_mode():
            return {"SPACE": "FIRE", "ENTER": "OK", "ESC": "SET", "J": "JUMP"}.get(key, key)
        if key in KEY_LABELS:
            return key_label(bound_key(KEY_LABELS[key]))
        return {"ENTER": "Enter", "ESC": "Esc"}.get(key, key)
    if key == "DOWN":
        return button_label("DOWN")
    action = (HANGAR_FOR if hangar else PAD_FOR).get(key)
    if side_scrolling:
        action = {"UP": "A", "SPACE": "B"}.get(key, action)
    return button_label(action) if action else key


def button_icon(key, hangar=False):
    """The picture for a control, matching the keyboard or controller you last used."""
    name = key_name(key, hangar)
    if pad_in_use():
        return "pad:" + name.replace("Button ", "")
    return "key:" + name


def move_hint():
    keys = "Stick:" if pad_in_use() else "".join(tok(way) for way in ("UP", "LEFT", "DOWN", "RIGHT"))
    return f"{keys} move   Hold {tok('SPACE')} fire"


WASD = {pygame.K_w: pygame.K_UP, pygame.K_a: pygame.K_LEFT, pygame.K_s: pygame.K_DOWN, pygame.K_d: pygame.K_RIGHT}
ARROW_LETTER = {arrow: letter for letter, arrow in WASD.items()}


# ---- Keyboard: every action can be moved to another key. The rest of the game always sees the same codes. ----
# (action, the code the game listens for, the key it starts on)
KEY_ACTIONS = [
    ("Up", pygame.K_UP, pygame.K_w), ("Down", pygame.K_DOWN, pygame.K_s), ("Left", pygame.K_LEFT, pygame.K_a),
    ("Right", pygame.K_RIGHT, pygame.K_d), ("Fire", pygame.K_SPACE, pygame.K_SPACE), ("Reload", pygame.K_r, pygame.K_r),
    ("Jump", pygame.K_j, pygame.K_j), ("Triple", pygame.K_z, pygame.K_z), ("Slow", pygame.K_x, pygame.K_x),
    ("Shield", pygame.K_c, pygame.K_c), ("Light", pygame.K_v, pygame.K_v), ("Missiles", pygame.K_b, pygame.K_b),
    ("Clone", pygame.K_n, pygame.K_n), ("Heal", pygame.K_h, pygame.K_h), ("Skill tree", pygame.K_t, pygame.K_t),
    ("Status box", pygame.K_i, pygame.K_i), ("Save", pygame.K_k, pygame.K_k),
    ("Starbreaker", pygame.K_g, pygame.K_g), ("Warp out", pygame.K_e, pygame.K_e),
]
KEY_LABELS = {"UP": "Up", "DOWN": "Down", "LEFT": "Left", "RIGHT": "Right", "SPACE": "Fire", "R": "Reload",
              "J": "Jump", "Z": "Triple", "X": "Slow", "C": "Shield", "V": "Light", "B": "Missiles", "N": "Clone",
              "H": "Heal", "T": "Skill tree", "I": "Status box", "K": "Save", "G": "Starbreaker", "E": "Warp out"}
RESERVED_KEYS = [pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_TAB, pygame.K_AC_BACK] + [pygame.K_0 + n for n in range(10)]
PAD_JOBS = ["Fire / OK", "Jump", "Triple", "Slow / dash", "Shield", "Light", "Missiles", "Clone", "Skill tree",
            "Settings"]
MOVE_JOBS = ["Move up", "Move down", "Move left", "Move right"]
menu_open = 0  # menus always use the usual keys, so you can never lock yourself out


def bound_key(action):
    return settings.get("keys", {}).get(action) or next(start for name, _, start in KEY_ACTIONS if name == action)


def key_label(key):
    name = pygame.key.name(key)
    return name.replace("left ", "L ").replace("right ", "R ").title() if len(name) > 1 else name.upper()


def mapped(key):
    """What the game should hear when this key is pressed, or None if the key has been moved away."""
    if menu_open:
        return WASD.get(key, key)
    for action, code, _ in KEY_ACTIONS:
        if bound_key(action) == key:
            return code
    return None if any(start == key for _, _, start in KEY_ACTIONS) else key


# ---- Mouse: left button fires at the cursor; holding the right button moves toward it ----
mouse_mode, cursor = False, (0, 0)
jump_line = [0]  # side-scrolling: a right click higher than this jumps
hot, hot_next = [], []  # clickable places on the screen now showing: (rectangle, key it presses)


def register(rect, key):
    hot_next.append((pygame.Rect(rect), key))  # a click or a tap presses it


def press(key):
    return pygame.event.Event(pygame.KEYDOWN, key=key, unicode="", mod=0)


class Steered:
    """The keys held down, plus the directions that lead to the mouse cursor."""
    def __init__(self, keys, x, y):
        self.keys, self.x, self.y = keys, x, y

    def __getitem__(self, key):
        cx, cy = cursor
        if (key == pygame.K_LEFT and cx < self.x - 14) or (key == pygame.K_RIGHT and cx > self.x + 14):
            return True
        if self.y is not None and ((key == pygame.K_UP and cy < self.y - 14)
                                   or (key == pygame.K_DOWN and cy > self.y + 14)):
            return True
        return self.keys[key]


def steer(keys, x, y=None):
    """Let the mouse move whatever is at (x, y), while the right button is held."""
    return Steered(keys, x, y) if "drag" in fingers and not touch_mode() else keys


def mouse_button(event):
    """A real mouse click: press what is under it, or fire, jump and enter."""
    global mouse_mode, cursor
    x, y = to_game(*event.pos)
    if event.type == pygame.MOUSEBUTTONUP:
        fingers.pop("click" if event.button == 1 else "drag", None)
        return [event]
    if event.button not in (1, 3):
        return []
    if STATUS_RECT.collidepoint(x, y) and pygame.time.get_ticks() - status_seen < 250:
        toggle_status()
        return []
    if y >= HEIGHT:
        return []
    if menu_open:
        return [event]
    if hot:  # a screen with things to click
        picked = [press(key) for rect, key in hot if rect.collidepoint(x, y)] if event.button == 1 else []
        return picked[:1]
    cursor, mouse_mode = (x, y), True
    if event.button == 1:
        fingers["click"] = pygame.K_SPACE
        return [event, press(pygame.K_SPACE)]
    fingers["drag"] = "drag"
    if side_scrolling:
        keys = [JUMP] if y < jump_line[0] else []
    else:
        keys = [pygame.K_UP, pygame.K_DOWN]  # enter a portal or land, if you are under one
    return [press(key) for key in keys]


pad_held = set()  # controller inputs that are already down


def note_pad(event, found):
    """Show controller pictures after a fresh press. A stick that rests off-center or stays held does not count."""
    global using_pad
    for code, down in found[1]:
        key = (found[0], code)
        if not down:
            pad_held.discard(key)
            continue
        if key in pad_held:
            continue
        if event.type in (pygame.CONTROLLERAXISMOTION, pygame.JOYAXISMOTION):
            reach = event.value if event.type == pygame.JOYAXISMOTION else event.value / 32767
            if abs(reach) < 0.75:
                continue  # a small wobble
        pad_held.add(key)
        using_pad = True


def translate(events):
    """Turn taps on the buttons into ordinary key presses."""
    global saw_touch, using_pad, mouse_mode, cursor
    out = []
    for event in events:
        if event.type == SONG_END:  # your song finished: play the next one
            if custom_on and not pygame.mixer.music.get_busy():
                next_song()
            continue
        if event.type == pygame.JOYDEVICEADDED:
            add_pad(event.device_index)
            using_pad = True
            continue
        if event.type == pygame.JOYDEVICEREMOVED:
            pads.pop(event.instance_id, None)
            fingers.clear()
            continue
        if event.type in (getattr(pygame, "WINDOWRESTORED", -9), getattr(pygame, "APP_DIDENTERFOREGROUND", -9)):
            phone_stale[0] = True
        found = pad_inputs(event)
        if found is not None:
            note_pad(event, found)
            for code, down in found[1]:
                mouse_mode = mouse_mode and not down
                out += pad_press(found[0], code, down)
            continue
        if event.type == pygame.MOUSEMOTION and not getattr(event, "touch", False):
            cursor, mouse_mode = to_game(*event.pos), True
            if sum(map(abs, getattr(event, "rel", (0, 0)))) > 3:  # you picked up the mouse
                using_pad = False
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and not getattr(event, "touch", False) \
                and not touch_mode():
            using_pad = False
            out += mouse_button(event)
            continue
        if event.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
            if not saw_touch and settings["controls"] == "Auto" and not ON_PHONE:
                saw_touch = True
                open_window()
            using_pad = False
            finger, (x, y) = event.finger_id, to_game(event.x * window.get_width(), event.y * window.get_height())
        elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP) and not getattr(event, "touch", False):
            using_pad = False
            finger, (x, y) = "mouse", to_game(*event.pos)  # lets you try the buttons with a mouse
        else:
            if event.type == pygame.KEYDOWN:
                using_pad, mouse_mode = False, False
                key = mapped(event.key)
                if key is None:
                    continue
                if key == pygame.K_i:
                    toggle_status()
                if key != event.key:  # keeps the typed letter, for typing a folder name
                    event = pygame.event.Event(pygame.KEYDOWN, dict(event.dict, key=key, pressed=event.key))
            out.append(event)
            continue
        if (event.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN) and STATUS_RECT.collidepoint(x, y)
                and pygame.time.get_ticks() - status_seen < 250):
            toggle_status()
            continue
        if event.type == pygame.FINGERDOWN and 0 <= x < WIDTH and 0 <= y < HEIGHT and not menu_open:
            tapped = [press(key) for rect, key in hot if rect.collidepoint(x, y)]
            if tapped:
                out.append(tapped[0])
                continue
        if event.type == pygame.MOUSEBUTTONDOWN and y < HEIGHT:
            out.append(event)  # a click on the game itself, for on-screen buttons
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


def loudness(name):
    """0 to 1 for "music" or "sound"."""
    return settings[name + "_volume"] / 100 if settings[name] else 0


def set_volume(name, percent):
    """Change the music or effects volume. 0 turns it off."""
    percent = max(0, min(100, percent))
    settings[name] = percent > 0
    if percent:
        settings[name + "_volume"] = percent
    apply_audio()


def volume_of(name):
    return settings[name + "_volume"] if settings[name] else 0


def apply_audio():
    for versions in TRACKS.values():
        for sound in versions:
            sound.set_volume(loudness("music"))
    if pygame.mixer.get_init():
        pygame.mixer.music.set_volume(loudness("music"))
    for sound in SOUNDS.values():
        sound.set_volume(loudness("sound"))


def menu_events(rows):
    """Events for a menu: controller up/down moves the highlight and A picks it."""
    events = []
    for event in real_get():
        found = pad_inputs(event)
        if found is None:
            events += translate([event])
            continue
        note_pad(event, found)
        for code, down in found[1]:
            if not down:
                continue
            action = menu_action(found[0], code)
            if action in ("LEFT", "RIGHT"):
                events.append(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT if action == "LEFT" else pygame.K_RIGHT))
            elif action in ("UP", "DOWN"):
                events.append(pygame.event.Event(MENU_MOVE, step=1 if action == "DOWN" else -1))
            elif action in ("A", "B", "Start"):
                events.append(pygame.event.Event(pygame.KEYDOWN, key=MENU_PICK if action == "A" else pygame.K_ESCAPE))
    return events


def settings_menu():
    """Pauses whatever is happening. Returns False if the window is closed."""
    global menu_open
    menu_open += 1
    try:
        return settings_page()
    finally:
        menu_open -= 1


def settings_page():
    """Pauses whatever is happening. Returns False if the window is closed."""
    frozen = screen.copy()
    fingers.clear()
    choice = 0  # highlighted line, for controllers
    leaving = False  # "Back to desktop" asks twice
    while True:
        for event in menu_events(13):
            if event.type == pygame.QUIT:
                return False
            if event.type == MENU_MOVE:
                choice = (choice + event.step) % 14
                leaving = False
                continue
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:  # click or tap a line
                spot = to_game(*event.pos)
                row = next((i for i in range(14) if pygame.Rect(48, 57 + i * 34, WIDTH - 96, 34).collidepoint(spot)), None)
                if row is None:
                    continue
                choice = row
                event = pygame.event.Event(pygame.KEYDOWN, key=MENU_PICK)
            if event.type != pygame.KEYDOWN:
                continue
            if event.key == MENU_PICK:
                event = pygame.event.Event(pygame.KEYDOWN, 
                                           key=pygame.K_q if choice == 13 else pygame.K_h if choice == 12 else pygame.K_p if choice == 11 else pygame.K_v if choice == 10 else pygame.K_1 + choice if choice < 9 else pygame.K_0)
            if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK, pygame.K_RETURN):
                screen.blit(frozen, (0, 0))
                fingers.clear()
                return True
            if event.key == pygame.K_q:
                if leaving:  # second press: close the game
                    save_settings()
                    return False
                leaving = True
                continue
            leaving = False
            if event.key == pygame.K_h:
                if not show_scores():
                    return False
            elif event.key == pygame.K_v:
                settings["shake"] = not settings["shake"]
                hit_shake[0] = 16 if settings["shake"] else 0  # a taste of it when switched on
            elif event.key == pygame.K_p:
                now = settings["upscaler"]
                settings["upscaler"] = UPSCALERS[(UPSCALERS.index(now) + 1) % len(UPSCALERS) if now in UPSCALERS else 0]
            elif event.key == pygame.K_1:
                settings["controls"] = MODES[(MODES.index(settings["controls"]) + 1) % len(MODES)]
                fingers.clear()
                open_window()
            elif event.key in (pygame.K_2, pygame.K_3):  # each press is quieter, then off, then full
                choice = 1 if event.key == pygame.K_2 else 2
                name = "music" if choice == 1 else "sound"
                set_volume(name, volume_of(name) - 20 if volume_of(name) else 100)
                play_music(wanted)
                sfx("gun")  # hear the new level
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT) and choice in (1, 2):
                name = "music" if choice == 1 else "sound"
                set_volume(name, volume_of(name) + (10 if event.key == pygame.K_RIGHT else -10))
                play_music(wanted)
                sfx("gun")
            elif event.key == pygame.K_7:
                settings["display"] = DISPLAYS[(DISPLAYS.index(settings["display"]) + 1) % len(DISPLAYS)]
                fingers.clear()
                open_window()
            elif event.key == pygame.K_8:
                now, choices = settings["resolution"], resolutions()
                settings["resolution"] = choices[(choices.index(now) + 1) % len(choices) if now in choices else 0]
                fingers.clear()
                open_window()
            elif event.key == pygame.K_9:
                fingers.clear()
                save_settings()
                if not on_title:
                    raise BackToTitle()
                return True
            elif event.key == pygame.K_0:
                if not on_title and not globals().get("in_hangar") and not globals().get("game_over"):
                    globals()["sleep_requested"] = globals()["sleep_to_settings"] = True
                    screen.blit(frozen, (0, 0))
                    fingers.clear()
                    return True
            elif event.key == pygame.K_6:
                if not music_menu():
                    return False
            elif event.key == pygame.K_4:
                settings["pad_type"] = PAD_TYPES[(PAD_TYPES.index(settings["pad_type"]) + 1) % len(PAD_TYPES)]
            elif event.key == pygame.K_5:
                if not controls_menu():
                    return False
            save_settings()
        screen.fill((12, 14, 32))
        kind = pad_type()
        lines = [f"1 - Controls: {settings['controls']}",
                 f"2 - Music volume: {str(volume_of('music')) + '%' if settings['music'] else 'off'}",
                 f"3 - Effects volume: {str(volume_of('sound')) + '%' if settings['sound'] else 'off'}",
                 f"4 - Controller type: {settings['pad_type']}" + (f" ({kind})" if settings["pad_type"] == "Auto" else ""),
                 "5 - Change keys and buttons",
                 "6 - My music",
                 f"7 - Display: {settings['display']}",
                 "8 - Resolution: " + (settings["resolution"] if settings["resolution"] in resolutions()[1:]
                                       else "Auto ({}x{})".format(*pygame.display.get_surface().get_size())),
                 "9 - Back to title",
                 "0 - Save and sleep",
                 f"V - Screen shake: {'On' if settings['shake'] else 'Off'}",
                 f"P - Upscaler: {upscaler_name()}",
                 "H - High scores",
                 "Q - " + ("Quit? Unsaved run is lost" if leaving else "Back to desktop")]
        small = ToonFont(None, 28)
        def write(line, y, color=(255, 255, 255), use=font):
            text = use.render(line, True, color)
            screen.blit(text, text.get_rect(center=(WIDTH // 2, y)))
        write("SETTINGS", 30)
        for row, line in enumerate(lines):
            number, words = line.split(" - ", 1)
            glass_button((48, 57 + row * 34, WIDTH - 96, 34), words, (AQUA, MINT, PINK, SUN, PLUM, AQUA, MINT, PINK, SUN, MINT, AQUA, SUN, MINT, PINK)[row],
                         icon=(button_icon("ENTER") if row == choice else "") if pad_in_use() else "key:" + number,
                         lit=pad_in_use() and row == choice, size=28)
        connected = next(iter(pads.values()))["name"][:30] if pads else "none"
        write(f"{'Phone' if ON_PHONE else 'Computer'}, screen {'{}x{}'.format(*monitor_size())}", 544, use=small)
        write(f"Controller: {connected}", 562, use=small)
        if pads:  # show the layout with this controller's button names
            names = BUTTON_NAMES[kind]
            jobs = ["fire / OK", "jump, wormhole", "triple / special", "slow / dash", "shield / heal",
                    "light beam", "missiles", "clone", "skill tree", "settings"]
            for i, (name, job) in enumerate(zip(names, jobs)):
                draw_words(f"[[pad:{name}]] {job}", color=(180, 200, 240), use=small,
                           left=(40 + (i % 2) * 290, 578 + (i // 2) * 19), size=24)
        else:
            draw_words("Volume: press [[key:2]] or [[key:3]] then [[key:Left]][[key:Right]]", (WIDTH // 2, 609), use=small)
        draw_words(f"[[pad:{button_label('B')}]] back to the game" if pad_in_use()
                   else "[[key:Esc]] or [[key:OK]] back to the game", (WIDTH // 2, 680), use=small)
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
        if key in fingers.values():
            return True
        for action, code, _ in KEY_ACTIONS:
            if code == key:
                spare = key in ARROW_LETTER and key not in {bound_key(name) for name, _, _ in KEY_ACTIONS}
                return self.keys[bound_key(action)] or (spare and self.keys[key])  # an unused arrow still steers
        return self.keys[key]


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


# let the Linux taskbar match this window to its app launcher entry and icon
try:
    pygame.display.set_icon(pygame.image.load(os.path.join(GAME_FOLDER, "icon.png")))
except (OSError, pygame.error):
    pygame.display.set_icon(make_icon(64))
open_window()
pygame.display.set_caption("Void Squadron")
clock = pygame.time.Clock()
font = ToonFont(None, 36)
title_font = ToonFont(None, 60)

# Physics settings - change these to change how the game feels
BOUNCE = 0.6      # how much speed you keep after hitting a wall

# Lasers
BEAM_TIME = 8  # frames a beam stays on (60 = 1 second)
AIM_ASSIST = 40  # how far off a beam can be and still lock on (0 turns it off)
BEAM_GAP = 18  # frames from one shot to the next

# Bosses
SECTOR_LEVELS = 5  # you reach a new galaxy every 5 levels
BOSS_EVERY = 3     # a boss battle on levels 3, 6, 9...
BOSS_AT = 5        # the boss arrives after this many points in its level
BOSS_HEALTH = 5  # the level 1 boss takes 6 hits; each level adds one, up to 45 more
BOSS_SPEED = 0.15

# Levels
START_SPEED = 0.25     # bot speed at level 1
SPEED_PER_LEVEL = 0.1  # extra speed for each new level
POINTS_PER_LEVEL = 10
MAX_LEVEL = 99999
TOP_SPEED = 2.2  # drones stop getting faster here, so very high levels can still be played


def level_of(score):
    return min(MAX_LEVEL, score // POINTS_PER_LEVEL + 1)


# ---- Top score ladder ----
SCORES_FOLDER = os.path.join(GAME_FOLDER, "scores")  # the top scores have a folder of their own
SCORES_FILE = os.path.join(SCORES_FOLDER, "void_top_scores.json")
OLD_SCORES_FILE = os.path.join(GAME_FOLDER, "void_scores.json")  # where earlier versions kept them


def load_scores():
    """The ten best runs, highest first."""
    try:
        with open(SCORES_FILE if os.path.exists(SCORES_FILE) else OLD_SCORES_FILE) as file:
            saved = [{"score": int(e["score"]), "level": int(e["level"]), "pilot": str(e["pilot"]),
                      "run": e.get("run"), "name": str(e.get("name") or "")[:12]} for e in json.load(file)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []  # first run, or an unreadable file
    return sorted(saved, key=lambda e: -e["score"])[:10]


def write_scores(ladder):
    try:
        os.makedirs(SCORES_FOLDER, exist_ok=True)
        with open(SCORES_FILE + ".new", "w") as file:
            json.dump(ladder, file, indent=1)
        os.replace(SCORES_FILE + ".new", SCORES_FILE)  # closing the game mid-write cannot damage it
    except OSError:
        pass  # could not save: the ladder still shows this once


def add_score(score, pilot, run):
    """Save a run's score. Returns (ladder, its place in it or None).

    Called every time the score goes up, so each run keeps a single line that grows."""
    ladder = load_scores()
    mine = next((i for i, other in enumerate(ladder) if other["run"] == run), None)
    if mine is not None:
        if ladder[mine]["score"] >= score:
            return ladder, mine
        del ladder[mine]
    place = next((i for i, other in enumerate(ladder) if score > other["score"]), len(ladder))
    if score <= 0 or place >= 10:
        return ladder, None
    ladder.insert(place, {"score": score, "level": level_of(score), "pilot": pilot, "run": run,
                           "name": settings["player_name"]})
    del ladder[10:]
    write_scores(ladder)
    return ladder, place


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
ENGINES = [("Balanced", 3.2, 0.7), ("Zippy", 5.0, 0.65), ("Glider", 1.4, 0.85)]
BEAM_COLORS = [("Ruby", (255, 40, 90)), ("Cyan", (40, 200, 255)), ("Lime", (90, 240, 70)), ("Violet", (190, 90, 255))]
# (name, hearts, walking speed, frames between shots, color)
# ---- Shooting effects: flashes, sparks, smoke, shell casings, impacts and screen kick ----
# one entry per gun: (flash color, sparks, smoke puffs, casing color, screen kick)
GUN_EFFECTS = [
    ((120, 220, 255), 6, 0, None, 0),                 # laser
    ((255, 210, 110), 4, 2, (230, 180, 70), 1),       # pistol
    ((255, 230, 150), 3, 1, (230, 180, 70), 0),       # SMG
    ((255, 180, 80), 6, 2, (230, 180, 70), 2),        # assault rifle
    ((150, 230, 255), 6, 1, (210, 210, 230), 1),      # burst rifle
    ((255, 150, 60), 18, 7, (220, 60, 60), 7),        # shotgun
    ((255, 255, 220), 12, 5, (230, 180, 70), 6),      # sniper rifle
    ((255, 190, 70), 5, 2, (230, 180, 70), 2),        # machine gun
    ((255, 120, 50), 16, 12, None, 8),                # rocket launcher
]
particles = []  # [x, y, x speed, y speed, life, color, size, gravity]
impacts = []    # [x, y, frames left], in the same positions as the bullets
kick = [0]      # how hard the picture is shaking


def spray(x, y, angle, spread, count, speed, life, color, size, gravity=0.0):
    for _ in range(count):
        way = angle + random.uniform(-spread, spread)
        pace = random.uniform(0.4, 1.0) * speed
        particles.append([x, y, math.cos(way) * pace, math.sin(way) * pace, random.randint(life // 2, life),
                          color, size, gravity])
    del particles[:-300]


def muzzle(kind, x, y, dx, dy, big=1.0):
    """Everything that leaves the gun at the moment it fires, aimed along (dx, dy)."""
    color, sparks, smoke, casing, shake = GUN_EFFECTS[kind]
    angle = math.atan2(dy, dx)
    spray(x, y, angle, 0.6 if kind == 5 else 0.3, sparks, 9 * big, 10, color, 3)
    spray(x, y, angle, 0.9, smoke, 2.5 * big, 30, (150, 146, 170), 6, -0.05)
    if casing:  # thrown out sideways and back, then it falls
        side = -1 if dx >= 0 else 1
        spray(x - dx * 14, y - dy * 14, math.atan2(-3, side * 2), 0.3, 1, 6 * big, 34, casing,
              6 if kind in (5, 6) else 3, 0.45)
    if kind == 8:  # the rocket's back blast
        spray(x - dx * 40, y - dy * 40, angle + math.pi, 0.5, 14, 8, 22, (255, 160, 60), 6)
    if kind == 6:  # a ring of pressure around the muzzle
        for i in range(16):
            spray(x, y, i * math.tau / 16, 0.0, 1, 7, 10, (220, 235, 255), 3)
    kick[0] = max(kick[0], shake)


def smoke_trail(x, y):
    spray(x, y, math.pi / 2, 0.8, 2, 2, 22, (170, 160, 180), 6, -0.03)
    spray(x, y, math.pi / 2, 0.4, 1, 3, 8, (255, 170, 60), 3)


def draw_effects():
    """Move and draw the loose particles. Call once a frame."""
    for p in particles[:]:
        p[0] += p[2]
        p[1] += p[3]
        p[3] += p[7]
        p[4] -= 1
        if p[4] <= 0:
            particles.remove(p)
        else:
            plain["rect"](screen, p[5], (int(p[0]) - p[6] // 2, int(p[1]) - p[6] // 2, p[6], p[6]))


def draw_impact(x, y, left, size=1.0):
    """The burst where a bullet lands: a white pop, then sparks flying outward."""
    reach = (9 - left) * 3 * size
    for i in range(6):
        angle = i * math.tau / 6 + 0.4
        spot = (int(x + math.cos(angle) * reach), int(y + math.sin(angle) * reach))
        plain["rect"](screen, (255, 230, 140), (spot[0] - 2, spot[1] - 2, 5, 5))
    if left > 6:
        pixel_burst(x, y, 10 * size, (255, 200, 90))


def shake_screen():
    """Jolt the picture after a heavy shot, settling quickly."""
    if kick[0] > 0 and settings["shake"]:
        screen.scroll(random.randint(-kick[0], kick[0]), random.randint(-kick[0], kick[0]))
        kick[0] -= 1
    else:
        kick[0] = 0


# ---- Guns: each fires the way that kind of gun does ----
def gun_type(name, delay, mag, reload, speed=16, reach=60, damage=1.0, spread=0.01, pellets=1,
             auto=False, burst=1, pierce=False, blast=0, sound="laser"):
    return dict(name=name, delay=delay, mag=mag, reload=reload, speed=speed, reach=reach, damage=damage,
                spread=spread, pellets=pellets, auto=auto, burst=burst, pierce=pierce, blast=blast, sound=sound)


# delay, reload: frames (60 = 1 second); reach: frames a shot flies; spread: radians each side
GUNS = [
    gun_type("Laser", 18, 0, 0, damage=1),  # the ship's own beam (a simple blaster on foot)
    gun_type("Pistol", 9, 12, 55, speed=17, reach=45, spread=0.012, sound="pistol"),
    gun_type("SMG", 4, 30, 75, speed=15, reach=34, damage=0.4, spread=0.09, auto=True, sound="smg"),
    gun_type("Assault rifle", 6, 30, 105, speed=20, reach=50, damage=0.6, spread=0.02, auto=True, sound="rifle"),
    gun_type("Burst rifle", 24, 24, 100, speed=21, reach=50, damage=0.7, spread=0.012, burst=3, sound="rifle"),
    gun_type("Shotgun", 42, 6, 26, speed=14, reach=26, damage=0.6, spread=0.2, pellets=8, sound="shotgun"),
    gun_type("Sniper rifle", 55, 5, 150, speed=34, reach=30, damage=5, spread=0, pierce=True, sound="sniper"),
    gun_type("Machine gun", 14, 100, 260, speed=18, reach=48, damage=0.4, spread=0.06, auto=True, sound="mg"),
    gun_type("Rocket launcher", 30, 1, 110, speed=3, reach=90, damage=6, spread=0, blast=85, sound="rocket"),
]
# (name, magazine size, reload time, spread, time between shots): each a multiplier
GUN_MODS = [("Standard", 1, 1, 1, 1), ("Extended magazine", 1.5, 1.3, 1, 1),
            ("Compensator", 1, 1, 0.5, 1.15), ("Quick reload", 0.75, 0.65, 1, 1)]


class Firearm:
    """One gun in use: its ammunition, rhythm, reloading and recoil."""
    def __init__(self, slot="gun"):
        self.slot = slot  # "gun" is the ship's weapon, "hand" the character's
        self.build = None
        self.booms = []  # rocket explosions still on screen: [x, y, frames left]

    def fit(self):
        """Pick up whatever is chosen in the hangar, with a full magazine if it changed."""
        mags, quick = (extra["mags"], extra["reload"]) if self.slot == "gun" else (0, 0)  # shop upgrades
        learned = extra["skills"] if self.slot == "gun" else set()
        build = (ship[self.slot], ship["mod"], mags, quick, *(n in learned for n in (28, 29, 58, 59)))
        if build != self.build:
            self.build = build
            self.gun, self.mod = GUNS[build[0]], GUN_MODS[build[1]]
            self.size = max(1, round(self.gun["mag"] * self.mod[1])) if self.gun["mag"] else 0
            self.size += math.ceil(self.size * 0.5 * mags)  # half a magazine more for each level
            self.size += math.ceil(self.size * 0.25) if 28 in learned else 0
            self.size += math.ceil(self.size * 0.25) if 58 in learned else 0
            self.quick = (1 - 0.2 * quick) * (0.85 if 29 in learned else 1) * (0.85 if 59 in learned else 1)
            self.ammo, self.wait, self.loading, self.queued, self.heat, self.flash = self.size, 0, 0, 0, 0.0, 0

    def refill(self):
        self.build = None
        self.booms.clear()
        particles.clear()
        impacts.clear()
        kick[0] = 0
        self.fit()

    def reload_time(self):
        return max(8, int(self.gun["reload"] * self.mod[2] * self.quick))

    def reload(self):
        self.fit()
        if self.size and not self.loading and self.ammo < self.size:
            self.loading, self.queued = self.reload_time(), 0
            sfx("reload")

    def status(self):
        self.fit()
        if not self.size:
            return "Blaster" if self.gun["name"] == "Laser" else self.gun["name"]
        return f"{self.gun['name']}  {self.ammo}/{self.size}" + ("  reloading" if self.loading else "")

    def step(self, pressed, held, x, y, angle, pace=1.0):
        """Run one frame. Returns the new bullets. pace below 1 fires and reloads faster."""
        self.fit()
        gun = self.gun
        self.wait, self.flash = max(0, self.wait - 1), max(0, self.flash - 1)
        if not held:
            self.heat = max(0.0, self.heat - 0.35)  # recoil settles, the machine gun winds down
        if self.loading:
            self.loading -= 1
            if not self.loading:
                if gun["name"] == "Shotgun":  # shells go in one at a time
                    self.ammo += 1
                    sfx("reload")
                    if self.ammo < self.size:
                        self.loading = self.reload_time()
                else:
                    self.ammo = self.size
            if pressed and gun["name"] == "Shotgun" and self.ammo:
                self.loading = 0  # stop loading and shoot
        if self.wait == 20 and gun["name"] == "Shotgun":
            sfx("pump")
        if self.wait == 30 and gun["name"] == "Sniper rifle":
            sfx("bolt")
        shots = []
        if self.queued and not self.wait:  # the rest of a burst
            self.queued -= 1
            shots = self.fire(x, y, angle, pace)
        elif (held if gun["auto"] else pressed) and not self.wait and not self.loading:
            if self.size and not self.ammo:
                sfx("empty")
                self.reload()
            else:
                self.queued = gun["burst"] - 1
                shots = self.fire(x, y, angle, pace)
        if self.size and not self.ammo and not self.loading:
            self.reload()
        return shots

    def fire(self, x, y, angle, pace):
        gun = self.gun
        if self.size:
            if not self.ammo:
                self.queued = 0
                return []
            self.ammo -= 1
        delay, spread = gun["delay"], gun["spread"] * self.mod[3]
        if gun["name"] == "Machine gun":  # starts slow, then winds up
            delay = max(4, delay - int(self.heat))
        elif gun["auto"]:  # the longer you hold it, the more it climbs
            spread *= 1 + min(self.heat, 12) / 4
        self.heat += 1
        self.wait = 3 if self.queued else max(2, int(delay * self.mod[4] * pace))
        self.flash = 4
        sfx(gun["sound"])
        shots = []
        for _ in range(gun["pellets"]):
            way = angle + random.uniform(-spread, spread)
            speed = gun["speed"] * (random.uniform(0.85, 1.1) if gun["pellets"] > 1 else 1)
            shots.append(bullet(x, y, way, speed, gun))
        return shots


def bullet(x, y, angle, speed, gun):
    return {"x": x, "y": y, "vx": math.cos(angle) * speed, "vy": math.sin(angle) * speed, "life": gun["reach"],
            "damage": gun["damage"], "pierce": gun["pierce"], "blast": gun["blast"], "hit": []}


def explode_round(round_, booms):
    """A rocket goes off: from now on it is a blast that reaches everything near it."""
    booms.append([round_["x"], round_["y"], 14])
    sfx("blast")
    kick[0] = 9


def fly(shots, booms):
    """Move every bullet one frame. Rockets speed up, and go off at the end of their flight."""
    for hit in impacts[:]:
        hit[2] -= 1
        if hit[2] <= 0:
            impacts.remove(hit)
    for boom in booms[:]:
        boom[2] -= 1
        if boom[2] <= 0:
            booms.remove(boom)
    for b in shots[:]:
        if b["blast"]:
            pace = math.hypot(b["vx"], b["vy"]) or 1
            gain = min(17, pace + 0.5) / pace
            b["vx"], b["vy"] = b["vx"] * gain, b["vy"] * gain
        b["x"] += b["vx"]
        b["y"] += b["vy"]
        b["life"] -= 1
        if b["life"] <= 0:
            shots.remove(b)
            if b["blast"]:
                explode_round(b, booms)


def near_path(b, x, y, radius):
    """Did the bullet pass within radius of (x, y) this frame? Fast bullets cannot skip over things."""
    along = b["vx"] * b["vx"] + b["vy"] * b["vy"] or 1
    back = max(0.0, min(1.0, ((b["x"] - x) * b["vx"] + (b["y"] - y) * b["vy"]) / along))
    return math.hypot(b["x"] - b["vx"] * back - x, b["y"] - b["vy"] * back - y) < radius


def shot_down(shots, booms, targets, where, radius):
    """The ordinary enemies these bullets destroy. where(target) gives its middle."""
    down = []
    for b in shots[:]:
        for target in targets:
            if target in down or not near_path(b, *where(target), radius):
                continue
            if b["blast"]:
                shots.remove(b)
                explode_round(b, booms)
                down += [t for t in targets if t not in down
                         and math.hypot(where(t)[0] - b["x"], where(t)[1] - b["y"]) < b["blast"]]
                break
            down.append(target)
            impacts.append([*where(target), 9])
            if not b["pierce"]:
                shots.remove(b)
                break
    return down


def shot_boss(shots, booms, test):
    """Damage done to a boss by bullets for which test(bullet) is true."""
    damage = 0
    for b in shots[:]:
        if test(b):
            damage += b["damage"]
            shots.remove(b)
            impacts.append([b["x"], b["y"], 9])
            sfx("hit")
            if b["blast"]:
                explode_round(b, booms)
    return damage


def draw_booms(booms, shift=0):
    for x, y, left in booms:
        pixel_burst(x - shift, y, 20 + (14 - left) * 5, (255, 140, 50))


PILOTS = [
    ("Nova the Ranger", 3, 4, 14, (255, 190, 60)),
    ("Boulder the Guard", 5, 3, 20, (150, 160, 185)),
    ("Pip the Scout", 2, 6, 10, (120, 230, 120)),
    ("Bolt the Robot", 4, 4, 18, (100, 200, 255)),
]
ship = {"hull": 0, "color": 0, "engine": 0, "pilot": 0, "gun": 0, "mod": 0, "beam": 0, "hand": 0}


# pixel ships to match the characters, one per hull, nose up
PIXEL_SHIPS = [
    [  # Interceptor
        ".......l.......", "......lmm......", "......lmm......", ".....lmmmd.....", ".....lvwvd.....",
        "....llvvvdd....", "....lmvvvmd....", "...llmmkmmdd...", "..llmmmkmmmdd..", ".llmmmmkmmmmdd.",
        "lmmmdmmmmmdmmmd", "rmd..mmmmm..dmr", "....gkg.gkg....", "....ggg.ggg...."],
    [  # Heavy
        ".....lmmmd.....", ".....lvwvd.....", "....llvvvdd....", "....lmvvvmd....", ".gg.lmmkmmd.gg.",
        ".gg.lmmkmmd.gg.", "lllllmmkmmddddd", "lmmmmmmkmmmmmmd", "lmrmmmmmmmmmrmd", "dddd.mmmmm.dddd",
        "....lmmmmmd....", "...gkgmmmgkg...", "...ggg...ggg...", "..............."],
    [  # Delta
        ".......l.......", "......lmd......", "......lmd......", ".....lvwvd.....", ".....lvvvd.....",
        "....llvvvdd....", "....lmmkmmd....", "...llmmkmmdd...", "..llmmmkmmmdd..", "..lmmmmkmmmmd..",
        ".llmmrmmmrmmdd.", "llmmmmmmmmmmmdd", "dddd.gkgkg.dddd", ".....ggggg....."],
]
ship_cache = {}


def ship_sprite(color):
    """Your ship in the chosen hull and the given color."""
    key = (ship["hull"], tuple(color))
    if key not in ship_cache:
        ship_cache[key] = pixel_sprite(PIXEL_SHIPS[ship["hull"]], {
            "m": color, "d": shade_of(color, 0.62), "l": shade_of(color, 1.55), "v": (90, 225, 255),
            "w": (255, 255, 255), "k": (52, 36, 70), "g": (170, 176, 196), "r": (235, 64, 80)})
    return ship_cache[key]


def draw_ship(x, y):
    """Draw the fighter using the parts chosen in the hangar."""
    sprite = ship_sprite(COLORS[ship["color"]][1])
    flame = random.randint(2, 4)  # flicker, in pixel blocks
    for side in (-8, 8):
        for i in range(flame):  # blocky exhaust: white hot, then blue
            wide = 6 if i < flame - 1 else 3
            color = (235, 250, 255) if i == 0 else (90, 190, 255) if i == 1 else (70, 110, 230)
            plain["rect"](screen, color, (x + side - wide // 2, y + 17 + i * 5, wide, 5))
    screen.blit(sprite, sprite.get_rect(center=(x, y - 3)))


def life_icon(on_foot, size=3):
    """A small copy of what you are playing: your character on foot, your ship in space."""
    if on_foot:
        key = ("icon", ship["pilot"], size)
        if key not in hero_cache:
            hidden = pygame.Surface((60, 70), pygame.SRCALPHA)
            draw_explorer(30, 45, (1, 0), hidden)
            body = hidden.subsurface(hidden.get_bounding_rect())
            hero_cache[key] = pygame.transform.scale(body, (body.get_width() * size // PIXEL,
                                                            body.get_height() * size // PIXEL))
        return hero_cache[key]
    sprite = ship_sprite(COLORS[ship["color"]][1])
    return pygame.transform.scale(sprite, (sprite.get_width() * size // PIXEL, sprite.get_height() * size // PIXEL))


# ---- Auto save ----
SAVE_FILE = os.path.join(GAME_FOLDER, "void_save.json")
saved_note = 0  # frames left to show the saving proton
SAVE_SHOWS = 150
save_cache = [False, None]  # read the file once, not every frame


def save_run(score, next_boss):
    """Written as each boss battle starts."""
    global saved_note
    data = {"score": score, "next_boss": next_boss, "ship": dict(ship),
            "extra": dict(extra, skills=sorted(extra["skills"]), open=False)}
    try:
        with open(SAVE_FILE, "w") as file:
            json.dump(data, file)
    except OSError:
        return False  # could not save: keep playing
    save_cache[:] = [True, data]
    saved_note = SAVE_SHOWS
    return True


def draw_proton(x, y, frame):
    """The saving icon: a glowing proton with sparks circling it as it floats."""
    y += math.sin(frame / 9) * 5
    pulse = 1 + math.sin(frame / 5) * 0.08
    plain["circle"](screen, (120, 45, 80), (x, int(y)), int(19 * pulse))
    plain["circle"](screen, (255, 80, 120), (x, int(y)), int(14 * pulse))
    plain["circle"](screen, (255, 190, 205), (x - 4, int(y) - 5), 4)
    plain["rect"](screen, (255, 255, 255), (x - 7, int(y) - 1, 15, 3))  # the plus of a proton
    plain["rect"](screen, (255, 255, 255), (x - 1, int(y) - 7, 3, 15))
    for i, (wide, tall) in enumerate(((31, 12), (12, 31))):  # two orbits, each with a moving spark
        pygame.draw.ellipse(screen, (110, 200, 255), (x - wide, int(y) - tall, wide * 2, tall * 2), 1)
        angle = frame / 7 + i * 2.5
        plain["circle"](screen, (170, 255, 255), (int(x + math.cos(angle) * wide), int(y + math.sin(angle) * tall)), 4)


def erase_save():
    """Dying in a void or dark hole takes the saved run too: you start over."""
    try:
        os.remove(SAVE_FILE)
    except OSError:
        pass  # there was no save
    save_cache[:] = [True, None]


INITIALS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "


def pad_keys():
    """The virtual keyboard: (what the key does, where it is). Four rows of nine, then delete and OK."""
    keys = [(c, pygame.Rect(21 + i % 9 * 62, 330 + i // 9 * 62, 58, 56)) for i, c in enumerate(INITIALS[:36])]
    return keys + [("DEL", pygame.Rect(145, 582, 140, 56)), ("OK", pygame.Rect(315, 582, 140, 56))]


def key_move(at, way):
    """Where the highlight on the virtual keyboard goes from key number at."""
    if at >= 36:  # the bottom row
        if way in ("LEFT", "RIGHT"):
            return 73 - at  # delete <-> OK
        col = 2 if at == 36 else 6
        return 27 + col if way == "UP" else col
    row, col = divmod(at, 9)
    if way in ("LEFT", "RIGHT"):
        return row * 9 + (col + (1 if way == "RIGHT" else -1)) % 9
    row += 1 if way == "DOWN" else -1
    if row in (-1, 4):
        return 36 if col <= 4 else 37
    return row * 9 + col


def enter_initials(score, place):
    """The arcade screen: pick three letters. Returns them, or None if the window was closed."""
    global using_pad
    letters = list((str(settings["initials"]) + "   ")[:3].upper())
    slot, cursor_key, ticks = 0, 0, 0
    boxes = [pygame.Rect(130 + i * 120, 290, 100, 120) for i in range(3)]
    ups = [pygame.Rect(box.x, box.y - 70, box.width, 62) for box in boxes]
    downs = [pygame.Rect(box.x, box.bottom + 8, box.width, 62) for box in boxes]
    done_box = pygame.Rect(200, 525, 200, 56)
    small_boxes = [pygame.Rect(160 + i * 100, 205, 80, 92) for i in range(3)]  # above the virtual keyboard
    keys = pad_keys()
    big = ToonFont(None, 90)
    fingers.clear()

    def turn(step):
        at = INITIALS.find(letters[slot])
        letters[slot] = INITIALS[(at + step) % len(INITIALS)]
        sfx("gun")

    def press(what):
        """A key on the virtual keyboard. True when you are finished."""
        nonlocal slot, cursor_key
        sfx("gun")
        if what == "OK":
            return True
        if what == "DEL":
            if slot:
                slot -= 1
                letters[slot] = " "
            else:
                letters[:] = "   "
        else:
            slot = min(slot, 2)
            letters[slot] = what
            slot += 1
            if slot == 3:
                cursor_key = 37  # all three are in: rest on OK
        return False

    while True:
        ticks += 1
        done = False
        for event in real_get():
            if event.type == pygame.QUIT:
                pygame.event.post(event)  # still close the game, once back in the loop
                return None
            if ticks < 40:  # you were probably still firing: ignore that
                pad_inputs(event)
                continue
            found = pad_inputs(event)
            if found is not None:
                for code, down in found[1]:
                    if not down:
                        continue
                    using_pad = True
                    action = menu_action(found[0], code)
                    if action in ARROWS:
                        cursor_key = key_move(cursor_key, action)
                    elif action == "A":
                        done = press(keys[cursor_key][0]) or done
                    elif action == "B":
                        press("DEL")
                    elif action == "Start":
                        done = True
            elif event.type == pygame.KEYDOWN:  # a keyboard can simply type them
                using_pad = False
                slot = min(slot, 2)
                typed = getattr(event, "unicode", "").upper()
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    done = True
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    turn(1 if event.key == pygame.K_UP else -1)
                elif event.key in (pygame.K_LEFT, pygame.K_BACKSPACE):
                    slot = max(0, slot - 1)
                elif event.key == pygame.K_RIGHT:
                    slot = min(2, slot + 1)
                elif len(typed) == 1 and typed in INITIALS and typed != " ":
                    letters[slot] = typed
                    slot = min(2, slot + 1)
            elif (event.type == pygame.MOUSEBUTTONDOWN and not getattr(event, "touch", False)) \
                    or event.type == pygame.FINGERDOWN:
                if event.type == pygame.FINGERDOWN:
                    spot = to_game(event.x * window.get_width(), event.y * window.get_height())
                else:
                    spot = to_game(*event.pos)
                if pad_in_use():
                    for number, (what, rect) in enumerate(keys):
                        if rect.collidepoint(spot):
                            cursor_key = number
                            done = press(what) or done
                    continue
                for i in range(3):
                    for rect, step in ((ups[i], 1), (downs[i], -1), (boxes[i], 0)):
                        if rect.collidepoint(spot):
                            slot = i
                            if step:
                                turn(step)
                done = done or bool(done_box.collidepoint(spot))
        if done:
            sfx("power")
            fingers.clear()
            return "".join(letters).strip() or "???"

        screen.fill((14, 6, 30))
        message_line("NEW HIGH SCORE!", 60)
        message_line(f"Number {place + 1}  -  {score} points", 105)
        message_line("Put in your initials", 150)
        virtual = pad_in_use()  # a controller brings up the virtual keyboard
        for i, box in enumerate(small_boxes if virtual else boxes):
            lit = i == slot
            glass_button(box, "", SUN if lit else PLUM, lit=lit)
            if not virtual:
                for rect, way in ((ups[i], -1), (downs[i], 1)):
                    tip = (rect.centerx, rect.centery + way * 18)
                    pygame.draw.polygon(screen, SUN if lit else (140, 130, 170),
                                        [tip, (rect.centerx - 26, rect.centery - way * 14), (rect.centerx + 26, rect.centery - way * 14)])
            if not (lit and ticks // 20 % 2):  # the letter you are choosing blinks
                label = big.render(letters[i], True, (255, 255, 255))
                screen.blit(label, label.get_rect(center=box.center))
            else:
                screen.fill(SUN, (box.x + 16, box.bottom - 20, box.width - 32, 8))
        small = ToonFont(None, 26)
        if virtual:
            for number, (what, rect) in enumerate(keys):
                lit = number == cursor_key
                glass_button(rect, what, SUN if lit else MINT if what == "OK" else PLUM, lit=lit, size=34)
            a, b = ("[[pad:" + button_label(name).replace("Button ", "") + "]]" for name in ("A", "B"))
            draw_words(f"{a} type   {b} delete", (WIDTH // 2, 670), use=small)
        else:
            glass_button(done_box, "OK", MINT, lit=True, size=34)
            draw_words("Type your letters, or use the arrow keys", (WIDTH // 2, 625), use=small)
            draw_words("[[key:Enter]] done", (WIDTH // 2, 665), use=small)
        pygame.display.flip()
        clock.tick(60)


def show_scores(mine=None, score=None):
    """The top ten until you press something. Returns False if the window is closed."""
    global using_pad
    ladder, ticks = load_scores(), 0
    fingers.clear()
    while True:
        ticks += 1
        leave = False
        for event in real_get():
            if event.type == pygame.QUIT:
                pygame.event.post(event)  # still close the game, once back in the loop
                return False
            found = pad_inputs(event)
            if ticks < 30:  # you may still be pressing the last thing
                continue
            if found is not None:
                for code, down in found[1]:
                    if down and menu_action(found[0], code) in ("A", "B", "Start"):
                        using_pad = leave = True
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                                                                 pygame.K_ESCAPE, pygame.K_AC_BACK):
                using_pad, leave = False, True
            elif (event.type == pygame.MOUSEBUTTONDOWN and not getattr(event, "touch", False) and event.button == 1) \
                    or event.type == pygame.FINGERDOWN:
                leave = True
        if leave:
            fingers.clear()
            return True
        screen.fill((14, 6, 30))
        draw_ladder(ladder, mine, score, "back" if score is None else "continue")
        pygame.display.flip()
        clock.tick(60)


def claim_score(score):
    """Game over: put the run on the list and, if it made the top ten, ask for initials."""
    ladder, place = add_score(score, PILOTS[ship["pilot"]][0], extra["run"])
    if place is not None:
        name = enter_initials(score, place)
        if name is not None:
            ladder[place]["name"] = settings["initials"] = name
            save_settings()
            write_scores(ladder)
    return ladder, place


def creator_line(y):
    """The maker's credit, centered at the top of the game over screens."""
    label = ToonFont(None, 26).render("Game created by Jarron Person", True, (170, 255, 255))
    screen.blit(label, label.get_rect(center=(WIDTH // 2, y)))


def arcade_game_over(where, score):
    """Arcade-style death: GAME OVER drops in a letter at a time and flashes."""
    big = ToonFont(None, 96)
    for t in range(210):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.event.post(event)  # still close the game, once back in the loop
                return
        screen.fill((8, 3, 16))
        for row, word in enumerate(("GAME", "OVER")):
            color = (255, 70, 90) if t < 90 or t // 12 % 2 else (255, 230, 80)
            for i, letter in enumerate(word):
                since = t - (row * 4 + i) * 7  # each letter falls a moment after the last
                if since < 0:
                    continue
                label = big.render(letter, True, color)
                y = 190 + row * 100 - max(0, 14 - since) ** 2 * 2
                screen.blit(label, label.get_rect(center=(WIDTH // 2 + (i - 1.5) * 78, y)))
                if since == 14:
                    sfx("gun")
        if t > 75:
            message_line(f"Lost in {where}", 410)
            message_line(f"Score {score}    Level {level_of(score)}", 460)
        if t > 130 and t // 20 % 2 == 0:
            message_line("Back to level 1", 560)
        for y in range(0, HEIGHT, 6):  # the lines of an old arcade screen
            screen.fill((0, 0, 0), (0, y, WIDTH, 2))
        creator_line(30)  # after the scan lines, so it stays easy to read
        pygame.display.flip()
        clock.tick(60)


def lost_for_good(where):
    """Dying in a void or dark hole: game over, initials, then the title screen and a fresh start."""
    erase_save()
    arcade_game_over(where, score)
    place = claim_score(score)[1]
    show_scores(place, score)
    fingers.clear()
    raise BackToTitle()


def load_save():
    """The saved run, or None if there is none or the file is damaged."""
    if not save_cache[0]:
        data = None
        try:
            with open(SAVE_FILE) as file:
                data = json.load(file)
            int(data["score"]), int(data["next_boss"]), set(data["extra"]["skills"])
            for part, options in (("hull", HULLS), ("color", COLORS), ("engine", ENGINES), ("pilot", PILOTS),
                                  ("gun", GUNS), ("mod", GUN_MODS), ("beam", BEAM_COLORS),
                                  ("hand", GUNS)):
                data["ship"][part] = data["ship"].get(part, 0) % len(options)  # older saves have no guns
        except (OSError, ValueError, KeyError, TypeError):
            data = None
        save_cache[:] = [True, data]
    return save_cache[1]


SHOW_BUTTONS = False  # change to True to see the in-game and touch buttons again
SAVE_BUTTON = pygame.Rect(10, 118, 116, 32)
sleep_requested = False  # set by the Save button
sleep_to_settings = False  # you saved from Settings, so go back there afterwards


def slab(art, color, x, y, wide, tall):
    """A shaded, outlined box in sprite pixels, lit from the top left."""
    art.fill(INK, (x, y, wide, tall))
    art.fill(color, (x + 1, y + 1, wide - 2, tall - 2))
    art.fill(shade_of(color, 1.3), (x + 1, y + 1, wide - 2, 1))
    art.fill(shade_of(color, 1.15), (x + 1, y + 1, 1, tall - 2))
    art.fill(shade_of(color, 0.68), (x + 1, y + tall - 2, wide - 2, 1))
    art.fill(shade_of(color, 0.76), (x + wide - 2, y + 1, 1, tall - 2))


cabin_art = []


def paint_cabin():
    """The parts of the bedroom that never move, one dot for each sprite pixel."""
    wide, tall = WIDTH // PIXEL, HEIGHT // PIXEL
    art = pygame.Surface((wide, tall))
    floor = 157
    art.fill((52, 46, 92))
    for x in range(0, wide, 34):  # riveted wall panels
        slab(art, (60, 54, 104), x, 14, 34, floor - 36)
        for dx, dy in ((3, 17), (30, 17), (3, floor - 27), (30, floor - 27)):
            art.fill((150, 140, 200), (x + dx, dy, 1, 1))
    for x in range(0, wide, 20):  # lower trim
        slab(art, (84, 72, 132), x, floor - 22, 20, 22)
        art.fill((48, 40, 84), (x + 5, floor - 16, 10, 2))
        art.fill((48, 40, 84), (x + 5, floor - 10, 10, 2))
    slab(art, (96, 100, 140), 0, 0, wide, 9)  # ceiling pipes
    slab(art, (130, 100, 150), 0, 9, wide, 6)
    for x in range(12, wide, 46):
        slab(art, (170, 170, 200), x, 0, 5, 16)
    steel = (112, 122, 144)  # one smooth sheet of brushed steel
    for y in range(floor, tall):  # a touch darker towards the front
        art.fill(shade_of(steel, 1.12 - 0.3 * (y - floor) / (tall - floor)), (0, y, wide, 1))
    brush = random.Random(8)
    for _ in range(420):  # short brush strokes
        x, y = brush.randrange(wide), brush.randrange(floor + 2, tall)
        art.fill(shade_of(art.get_at((x, y))[:3], brush.choice((0.92, 1.09))), (x, y, brush.randint(4, 14), 1))
    for left, broad in ((38, 9), (52, 3), (132, 6)):  # slanting reflections
        for y in range(floor + 1, tall):
            x = left - (y - floor) // 2
            for i in range(broad):
                if 0 <= x + i < wide:
                    art.fill(shade_of(art.get_at((x + i, y))[:3], 1.16), (x + i, y, 1, 1))
    art.fill(INK, (0, floor, wide, 1))  # where the floor meets the wall
    art.fill((196, 208, 230), (0, floor + 1, wide, 1))
    plain["circle"](art, INK, (58, 63), 33)  # porthole, with bolts
    plain["circle"](art, (132, 142, 190), (58, 63), 32)
    plain["circle"](art, (176, 188, 232), (57, 62), 30)
    plain["circle"](art, (104, 112, 158), (58, 63), 28)
    plain["circle"](art, INK, (58, 63), 26)
    plain["circle"](art, (10, 12, 36), (58, 63), 25)
    for i in range(8):
        angle = i * math.tau / 8 + 0.4
        bolt = (round(58 + math.cos(angle) * 30), round(63 + math.sin(angle) * 30))
        art.fill(INK, (bolt[0] - 1, bolt[1] - 1, 3, 3))
        art.fill((230, 236, 255), (bolt[0], bolt[1], 1, 1))
    slab(art, (104, 112, 164), 9, 108, 29, 50)  # locker
    art.fill(INK, (23, 110, 1, 46))
    for y in (114, 117, 120):
        art.fill(INK, (13, y, 7, 1))
        art.fill(INK, (27, y, 7, 1))
    slab(art, (255, 210, 90), 19, 132, 3, 6)
    slab(art, (255, 210, 90), 25, 132, 3, 6)
    slab(art, (150, 104, 80), 110, 76, 58, 6)  # shelf: books, a plant and a trophy
    for i, color in enumerate(((235, 80, 100), (90, 190, 255), (255, 200, 70), (130, 220, 140))):
        slab(art, color, 115 + i * 5, 64 + i % 2 * 2, 5, 12 - i % 2 * 2)
    slab(art, (210, 120, 80), 141, 69, 9, 7)
    for dx, dy in ((2, -4), (5, -7), (7, -3), (0, -2), (4, -2)):
        slab(art, (80, 190, 110), 140 + dx, 68 + dy, 4, 4)
    slab(art, (255, 214, 90), 155, 66, 7, 6)
    slab(art, (255, 214, 90), 157, 72, 3, 4)
    slab(art, (230, 230, 245), 104, 26, 34, 28)  # a poster of a ringed planet
    art.fill((30, 24, 66), (107, 29, 28, 22))
    plain["circle"](art, (255, 150, 90), (121, 40), 7)
    plain["circle"](art, (255, 196, 130), (119, 38), 3)
    pygame.draw.line(art, (255, 230, 160), (109, 45), (133, 35))
    slab(art, (120, 100, 170), 183, 100, 4, 57)  # floor lamp
    slab(art, (120, 100, 170), 178, 154, 14, 5)
    for i, half in enumerate(range(5, 12)):
        art.fill((255, 224, 140) if i < 5 else (232, 176, 96), (185 - half, 89 + i * 2, half * 2, 2))
        art.fill(INK, (184 - half, 89 + i * 2, 1, 2))
        art.fill(INK, (185 + half, 89 + i * 2, 1, 2))
    art.fill(INK, (180, 88, 10, 1))
    art.fill(INK, (174, 103, 22, 1))
    slab(art, (170, 70, 120), 62, 157, 52, 8)  # rug
    for x in range(66, 110, 7):
        art.fill((255, 200, 90), (x, 160, 3, 2))
    slab(art, (112, 80, 140), 131, 147, 36, 9)  # the bunk, just your size
    slab(art, (90, 62, 116), 132, 155, 5, 6)
    slab(art, (90, 62, 116), 161, 155, 5, 6)
    slab(art, (112, 80, 140), 164, 132, 6, 28)
    slab(art, (232, 236, 250), 132, 140, 33, 9)
    slab(art, (255, 255, 255), 153, 136, 12, 7)
    return art


def draw_cabin(t):
    """Your sleeping quarters: a porthole on the stars, a locker, a shelf, a lamp and a bunk."""
    if not cabin_art:
        cabin_art.append(paint_cabin())
    art = cabin_art[0].copy()
    for i in range(34):  # stars drifting past the porthole
        x = 34 + (i * 17 + t // (9 + i % 3 * 3)) % 48
        y = 39 + (i * 11) % 48
        if (x - 58) ** 2 + (y - 63) ** 2 < 23 ** 2:
            art.fill((225, 235, 255) if i % 5 else (255, 220, 140), (x, y, 1 + (i % 7 == 0), 1 + (i % 7 == 0)))
    screen.blit(pygame.transform.scale(art, (art.get_width() * PIXEL, art.get_height() * PIXEL)), (0, 0))


def draw_sleeper():
    """You, lying down with your head on the pillow."""
    standing = pygame.Surface((90, 90), pygame.SRCALPHA)
    draw_explorer(45, 55, (0, 1), standing)
    standing = standing.subsurface(standing.get_bounding_rect()).copy()
    lying = pygame.transform.rotate(standing, -90)  # head towards the pillow
    screen.blit(lying, lying.get_rect(midright=(495, 414)))
    draw_blanket()


def draw_blanket():
    """Pulled up to your chin, in your ship's color."""
    color = COLORS[ship["color"]][1]
    art = pygame.Surface((23, 16), pygame.SRCALPHA)
    slab(art, color, 0, 0, 23, 16)
    for x in (6, 12):  # quilting
        art.fill(shade_of(color, 0.82), (x, 1, 1, 14))
    art.fill(shade_of(color, 0.82), (1, 8, 17, 1))
    slab(art, (245, 246, 255), 18, 0, 5, 16)  # the turned-down edge
    for x, y in ((0, 0), (0, 15), (22, 0), (22, 15)):  # round the corners
        art.set_at((x, y), (0, 0, 0, 0))
    screen.blit(pygame.transform.scale(art, (23 * PIXEL, 16 * PIXEL)), (396, 399))


def run_sleep(saved):
    """Walk to the bunk, sleep and wake. No button does anything until it is over.
    Returns False if the window is closed."""
    fingers.clear()
    for t in range(360):  # 6 seconds
        play_music("calm")
        # read the events unfiltered, so that nothing (not even settings) can be triggered
        for event in real_get():
            if event.type == pygame.QUIT:
                return False
        pixelated(lambda: draw_cabin(t))
        if t < 150:  # walk across the cabin
            draw_explorer(int(80 + min(1, t / 150) * 280), 462, (1, 0))
        elif t < 180:  # hop up onto the bunk
            k = (t - 150) / 30
            draw_explorer(int(360 + k * 80), int(462 - k * 40 - math.sin(k * math.pi) * 30), (1, 0))
        else:
            draw_sleeper()
            dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)  # lights down
            dark.fill((5, 5, 30, min(130, (t - 180) * 2)))
            screen.blit(dark, (0, 0))
            for i in range(3):  # sleepy letters floating up
                k = ((t - 180) / 100 + i / 3) % 1
                z = ToonFont(None, int(24 + k * 30)).render("Z", True, (190, 220, 255))
                z.set_alpha(int(255 * (1 - k)))
                screen.blit(z, z.get_rect(center=(474 + math.sin(k * 7) * 16 - k * 60, 384 - k * 140)))
        if t > 200:
            message_line("Game saved. Sleep well!" if saved else "Could not save", 70)
        if t > 330:  # wake up
            fade = pygame.Surface((WIDTH, HEIGHT))
            fade.set_alpha((t - 330) * 8)
            screen.blit(fade, (0, 0))
        pygame.display.flip()
        clock.tick(60)
    real_get()  # throw away anything pressed during the last frame
    fingers.clear()
    return True


def draw_hangar():
    """The screen where you build your ship."""
    paint_hangar()
    lines = [
        "HANGAR",
        f"{key_name('1', True)} - Hull: {HULLS[ship['hull']][0]}",
        f"{key_name('2', True)} - Color: {COLORS[ship['color']][0]}",
        f"{key_name('3', True)} - Engine: {ENGINES[ship['engine']][0]}",
        f"{key_name('4', True)} - Character: {PILOTS[ship['pilot']][0]}",
        f"{key_name('9', True)} - Hand gun: {GUNS[ship['hand']]['name'] if ship['hand'] else 'Blaster'}",
        f"{key_name('6', True)} - Ship gun: {GUNS[ship['gun']]['name']}",
        f"{key_name('7', True)} - Mod: {GUN_MODS[ship['mod']][0]}",
        f"{key_name('8', True)} - Beam: {BEAM_COLORS[ship['beam']][0]}",
        "Hearts {}   Speed {}   Special: {}".format(*PILOTS[ship['pilot']][1:3], SPECIALS[ship['pilot']]),
        f"Press {key_name('ENTER', True)} to launch",
        f"{key_name('ESC')}: settings" if pad_in_use() else "Esc or SET: settings",
    ]
    badges = {1: ("1", AQUA), 2: ("2", PINK), 3: ("3", SUN), 4: ("4", PLUM), 5: ("9", MINT), 6: ("6", AQUA),
              7: ("7", PINK), 8: ("8", SUN), 10: ("ENTER", MINT), 11: ("ESC", PLUM)}
    for row, text in enumerate(lines):
        y = 62 + row * 39
        if row in badges:
            key, tint = badges[row]
            if 1 <= row <= 8:
                text = text.split(" - ", 1)[1]
            elif row == 10:
                text = "Launch"
            else:
                text = "Settings"
            register((70, y - 18, WIDTH - 140, 36), {"ENTER": pygame.K_RETURN, "ESC": pygame.K_ESCAPE}.get(key)
                     or pygame.K_0 + int(key))
            glass_button((70, y - 18, WIDTH - 140, 36), text, tint, icon=button_icon(key, True), lit=row == 10, size=28)
        else:
            label = (title_font if row == 0 else ToonFont(None, 26) if row == 9 else font).render(text, True, MINT if row == 0 else (255, 255, 255))
            screen.blit(label, label.get_rect(center=(WIDTH // 2, y)))
    draw_ship(WIDTH // 2 - 80, 540)
    draw_explorer(WIDTH // 2 + 80, 540, (0, 1))
    pixel_gun(WIDTH // 2 + 80, 546, (1, 0), ship["hand"])
    saved = load_save()
    if saved:
        register((70, 600, WIDTH - 140, 46), pygame.K_5)
        glass_button((70, 600, WIDTH - 140, 46), f"Continue: level {level_of(saved['score'])}", SUN,
                     icon=button_icon("5", True), lit=True)


def draw_glitch_bot(x, y):
    """Enemy drone fighter, nose pointing down, its engine flickering."""
    if (pygame.time.get_ticks() // 120 + x // 7) % 2:
        screen.fill((110, 220, 255), (x - 3, y - 21, 6, 6))
    put(drone_art(), x, y)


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
SKIES = [(46, 62, 150), (104, 52, 150), (146, 58, 112), (26, 108, 138)]
stars = [[random.randrange(WIDTH), random.randrange(HEIGHT), random.randint(1, 3)] for _ in range(60)]
sky = list(SKIES[0])


# ---- Sections of space ----
def sector_number(score):
    return score // (POINTS_PER_LEVEL * SECTOR_LEVELS)


# ---- Music and sound effects (all made from maths, no files needed) ----
SOUNDS, TRACKS = {}, {}
now_playing, wanted, started, turn = None, "calm", 0, {}
custom_on, song_number, song_name = False, -1, ""
# name: (how many tunes, lowest note, seconds per note, wave shape, volume, chance of a rest)
STYLES = {
    "calm": (3, 220.0, 0.55, "soft", 2500, 0.05),
    "battle": (5, 146.8, 0.17, "square", 2000, 0.18),
    "boss": (3, 73.4, 0.13, "square", 3600, 0.05),
    "survival": (3, 110.0, 0.14, "square", 2600, 0.1),
    "surface": (3, 392.0, 0.28, "soft", 2400, 0.1),
    "cave": (3, 98.0, 0.5, "soft", 3000, 0.25),
}


def make_tune(seed, root, pace, shape, volume, rest):
    """Compose an original 32-note loop. The same seed always gives the same tune."""
    pick = random.Random(seed)
    scale = [root * 2 ** (step / 12) for step in (0, 3, 5, 7, 10, 12, 15, 17)]  # minor pentatonic
    spot, phrase = 0, []
    for i in range(8):
        spot = max(0, min(len(scale) - 1, spot + pick.choice([-2, -1, 1, 1, 2, 3])))
        phrase.append(0 if i and pick.random() < rest else scale[spot])
    answer = phrase[:4] + [pick.choice(scale) for _ in range(4)]
    lift = [note * 2 ** (pick.choice([3, 5, 7]) / 12) for note in phrase]
    return synth(phrase + answer + lift + answer, pace, volume, shape)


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


GENRES = ("Dubstep", "Rock", "Techno")
GENRE_SONGS = ["Wobble Reactor", "Bass Meteor", "Gravity Drop",     # dubstep
               "Asteroid Riot", "Chrome Stampede", "Redline Comet",  # rock
               "Circuit Runner", "Laser Grid", "Midnight Voltage"]   # techno
CLASSIC_SONGS = 20  # the melodies that were here first come before these in the list

# twenty more original loops: the game picks one for each level
LEVEL_SONGS = ["Ion Trail", "Glass Comet", "Night Engine", "Solar Kite", "Deep Signal", "Neon Orbit",
               "Iron Halo", "Star Ferry", "Quiet Thrust", "Ember Run", "Pulse Garden", "Far Relay",
               "Cobalt Rush", "Moon Ladder", "Static Bloom", "Drift Parade", "Zero Hour Glide", "Prism Chase",
               "Long Way Out", "Last Beacon"] + GENRE_SONGS
SCALES = [(0, 3, 5, 7, 10, 12, 15, 17),  # minor pentatonic
          (0, 2, 4, 7, 9, 12, 14, 16),  # major pentatonic
          (0, 2, 3, 5, 7, 9, 10, 12),  # dorian
          (0, 2, 4, 6, 7, 9, 11, 12),  # lydian
          (0, 2, 3, 5, 7, 8, 11, 12)]  # harmonic minor
level_tune, tune_level = None, 0


# ---- Dubstep, rock and techno loops, all original and made from maths ----
beat_cache = {}


def note_hz(root, step):
    return root * 2 ** (step / 12)


def drum(kind, rate):
    """One hit of a drum, as numbers between -1 and 1."""
    if (kind, rate) not in beat_cache:
        pick = random.Random(kind)
        length = {"kick": 0.22, "snare": 0.20, "hat": 0.05, "crash": 0.6}[kind]
        out, phase, last = [], 0.0, 0.0
        for i in range(int(rate * length)):
            t = i / rate
            fade = 1 - t / length
            noise = pick.uniform(-1, 1)
            if kind == "kick":
                phase += (45 + 120 * math.exp(-t * 35)) / rate
                wave = math.sin(math.tau * phase) * fade
            elif kind == "snare":
                phase += 185 / rate
                wave = (noise * 0.75 + math.sin(math.tau * phase) * 0.45) * fade * fade
            else:  # hats and cymbals keep only the bright part of the noise
                wave, last = (noise - last) * 0.5 * fade ** 2, noise
            out.append(wave)
        beat_cache[(kind, rate)] = out
    return beat_cache[(kind, rate)]


def voice(kind, pitch, length, rate, wobbles=0):
    """One note: a distorted guitar, a bass, a synth stab or a wobbling dubstep bass."""
    key = (kind, round(pitch, 2), length, rate, wobbles)
    if key not in beat_cache:
        out, low = [], 0.0
        total = int(rate * length)
        for i in range(total):
            t = i / rate
            saw = (pitch * t) % 1 * 2 - 1
            edge = min(1.0, i / 80, (total - i) / 200)
            if kind == "guitar":  # root, fifth and octave, pushed hard until they growl
                wave = saw + (pitch * 1.498 * t) % 1 * 2 - 1 + 0.5 * ((pitch * 2.004 * t) % 1 * 2 - 1)
                low += (math.tanh(wave * 3.5) - low) * 0.45
                wave = low * (1 - 0.35 * i / total)
            elif kind == "bass":
                low += (saw - low) * 0.18
                wave = low * 1.6 * (1 - 0.6 * i / total)
            elif kind == "stab":
                wave = (saw + (pitch * 1.007 * t) % 1 * 2 - 1) * 0.5 * math.exp(-t * 14)
            elif kind == "acid":
                low += (saw - low) * (0.05 + 0.6 * math.exp(-t * 22))
                wave = math.tanh(low * 2.5)
            else:  # wobble: a filter opening and closing in time with the beat
                swing = 0.5 - 0.5 * math.cos(math.tau * wobbles * i / total)
                both = saw + (0.6 if (pitch * 0.5 * t) % 1 < 0.5 else -0.6)
                low += (both - low) * (0.015 + 0.32 * swing * swing)
                wave = math.tanh(low * 2.8) * (0.45 + 0.55 * swing)
            out.append(wave * edge)
        beat_cache[key] = out
    return beat_cache[key]


def make_genre_song(number):
    """A four bar loop on a grid of sixteen steps to the bar."""
    rate, _, channels = pygame.mixer.get_init()
    genre, take = divmod(number, 3)
    pick = random.Random(f"genre song {number}")
    speed = (140, 132, 130)[genre] + take * 4
    step = int(rate * 15 / speed)  # samples in a sixteenth note
    total = step * 64
    mix = [0.0] * total

    def put(sound, at, loud):
        at = at * step % total
        first = min(len(sound), total - at)
        mix[at:at + first] = [a + b * loud for a, b in zip(mix[at:at + first], sound)]
        if first < len(sound):  # a tail that runs past the end carries on at the start
            rest = sound[first:]
            mix[:len(rest)] = [a + b * loud for a, b in zip(mix, rest)]

    def long(steps):
        return steps * step / rate

    root = note_hz(55.0, (0, 3, -2)[take])
    roots = [0, 0, pick.choice((3, 5)), pick.choice((-2, 7))]
    riff = sorted(pick.sample(range(1, 16), 5))
    for bar in range(4):
        start, key = bar * 16, roots[bar]
        if genre == 0:  # dubstep: half time, a huge snare and a wobbling bass
            put(drum("kick", rate), start, 1.0)
            put(drum("kick", rate), start + 10, 0.8)
            put(drum("snare", rate), start + 8, 0.95)
            for beat in range(0, 16, 2):
                put(drum("hat", rate), start + beat, 0.25)
            for half, offset in ((0, 0), (8, pick.choice((0, 3, 7, -2)))):
                wobbles = pick.choice((2, 3, 4, 6))
                put(voice("wobble", note_hz(root, key + offset), long(8), rate, wobbles), start + half, 0.62)
        elif genre == 1:  # rock: backbeat drums, driving bass and power chords
            for beat in (0, 6, 8):
                put(drum("kick", rate), start + beat, 0.95)
            for beat in (4, 12):
                put(drum("snare", rate), start + beat, 0.8)
            for beat in range(0, 16, 2):
                put(drum("hat", rate), start + beat, 0.3)
                put(voice("bass", note_hz(root, key), long(2), rate), start + beat, 0.38)
            for beat, steps, offset in ((0, 3, 0), (3, 3, 0), (6, 2, 3), (8, 4, 5), (12, 2, 3), (14, 2, 0)):
                put(voice("guitar", note_hz(root * 2, key + offset), long(steps), rate), start + beat, 0.3)
        else:  # techno: a kick on every beat, offbeat hats and a squelching line
            for beat in range(0, 16, 4):
                put(drum("kick", rate), start + beat, 1.0)
                put(drum("hat", rate), start + beat + 2, 0.45)
                put(voice("bass", note_hz(root, key), long(2), rate), start + beat + 2, 0.45)
            for beat in (4, 12):
                put(drum("snare", rate), start + beat, 0.35)
            for i, beat in enumerate(riff):
                offset = (0, 12, 3, 7, 10)[(i + take) % 5]
                put(voice("acid", note_hz(root * 2, key + offset), long(1), rate), start + beat, 0.34)
            if bar % 2:
                for offset in (0, 3, 7):
                    put(voice("stab", note_hz(root * 4, key + offset), long(3), rate), start + 7, 0.15)
    put(drum("crash", rate), 0, 0.3)
    loud = 6500 / max(max(mix), -min(mix))
    samples = array.array("h")
    for value in mix:
        samples.extend([int(value * loud)] * channels)
    beat_cache.clear()  # only the finished loop needs to be kept
    return pygame.mixer.Sound(buffer=samples.tobytes())


def genre_track(genre, level):
    """The name of this level's loop in one style, composed the first time it is wanted."""
    number = CLASSIC_SONGS + GENRES.index(genre) * 3 + level % 3
    return ready_track(number)


def ready_track(number):
    name = f"level {number}"
    if name not in TRACKS:
        TRACKS[name] = [make_level_song(number)]
        TRACKS[name][0].set_volume(loudness("music"))
    return name


def make_level_song(number):
    """A melody over its own bass line. Each number has its own key, speed, scale and sound."""
    if number >= CLASSIC_SONGS:
        return make_genre_song(number - CLASSIC_SONGS)
    pick = random.Random(f"level song {number}")
    root = 110.0 * 2 ** ((number * 5 % 12) / 12)
    scale = [root * 2 ** (step / 12) for step in SCALES[number % len(SCALES)]]
    pace = 0.14 + (number * 7 % 20) * 0.008
    spot = pick.randrange(4)

    def phrase():
        nonlocal spot
        notes = []
        for i in range(8):
            spot = max(0, min(7, spot + pick.choice([-3, -2, -1, 0, 1, 1, 2, 3])))
            notes.append(0 if i % 2 and pick.random() < 0.2 else scale[spot] * 2)
        return notes

    first, second = phrase(), phrase()
    melody = first + second + first + phrase()
    bass = []
    for bar in range(4):
        low = scale[pick.choice([0, 0, 2, 3, 4])] / 2
        bass += [low, 0, low, low * 1.5 if number % 3 == 0 else low] * 2
    shape = "square" if number % 2 else "soft"
    lead = array.array("h", synth(melody, pace, 1700 if shape == "square" else 2600, shape).get_raw())
    under = array.array("h", synth(bass, pace, 1500, "soft").get_raw())
    return pygame.mixer.Sound(buffer=array.array("h", (a + b for a, b in zip(lead, under))).tobytes())


def pick_level_song(level):
    """Each new level takes the next style: rock, techno, dubstep, then one of the melodies."""
    global level_tune, tune_level
    if level != tune_level:
        tune_level = level
        style = ("Rock", "Techno", "Dubstep", None)[(level - 1) % 4]
        if style:
            first = CLASSIC_SONGS + GENRES.index(style) * 3
            choices = range(first, first + 3)
        else:
            choices = range(CLASSIC_SONGS)
        level_tune = random.choice([i for i in choices if i != level_tune])
    return ready_track(level_tune)


def load_ready_audio():
    """Load the music and sounds the APK build made in advance. False if there are none."""
    try:
        with zipfile.ZipFile(os.path.join(GAME_FOLDER, "audio.dat")) as pack:
            for item in sorted(pack.namelist()):
                kind, name, _ = item.split("/")
                sound = pygame.mixer.Sound(io.BytesIO(pack.read(item)))
                if kind == "sfx":
                    SOUNDS[name] = sound
                else:
                    TRACKS.setdefault(name, []).append(sound)
        return True
    except (OSError, ValueError, zipfile.BadZipFile, pygame.error):
        TRACKS.clear()
        SOUNDS.clear()
        return False


def gun_noise(length, volume, sharp=1.0, thump=0.0, weight=0.0, echo=0.0, seed=1):
    """A gunshot: a sharp crack of noise, a low thump under it and, for big guns, an echo.
    sharp near 1 is bright and snappy, near 0 is muffled. thump is the pitch of the low punch."""
    rate, _, channels = pygame.mixer.get_init()
    pick = random.Random(seed)
    total, smooth, raw = int(rate * length), 0.0, []
    for i in range(total):
        t = i / total
        smooth += (pick.uniform(-1, 1) - smooth) * (sharp * (1 - 0.75 * t))
        wave = smooth * math.exp(-6 * t)
        if thump:
            wave += weight * math.sin(math.tau * thump * (1 - 0.4 * t) * i / rate) * math.exp(-5 * t)
        raw.append(wave)
    if echo:
        back = int(rate * echo)
        for i in range(back, total):
            raw[i] += raw[i - back] * 0.35
    samples = array.array("h")
    for i, wave in enumerate(raw):
        fade = min(1.0, (total - i) / 200)
        samples.extend([int(max(-1.0, min(1.0, wave * fade)) * volume)] * channels)
    return pygame.mixer.Sound(buffer=samples.tobytes())


def make_audio():
    try:
        pygame.mixer.quit()
        pygame.mixer.init(22050, -16, 1, 512)
        pygame.mixer.set_reserved(1)  # channel 0 is just for music
        if ON_PHONE and load_ready_audio():
            return
        for name, (versions, root, pace, shape, volume, rest) in STYLES.items():
            TRACKS[name] = [make_tune(f"{name}{i}", root, pace, shape, volume, rest) for i in range(versions)]
        SOUNDS["laser"] = synth([900], 0.12, 2500, "square", -0.6)
        SOUNDS["gun"] = synth([500], 0.09, 3000, "square", -0.5)
        SOUNDS["boom"] = synth([1], 0.22, 4000, "noise")
        SOUNDS["hurt"] = synth([200], 0.35, 5000, "square", -0.6)
        SOUNDS["missile"] = synth([180], 0.4, 3500, "square", 1.5)
        SOUNDS["power"] = synth([523, 659, 784], 0.08, 4000)
        SOUNDS["pistol"] = gun_noise(0.22, 9000, 0.75, 150, 0.6, seed=2)
        SOUNDS["smg"] = gun_noise(0.10, 6500, 0.9, 190, 0.35, seed=3)
        SOUNDS["rifle"] = gun_noise(0.24, 9000, 0.65, 100, 0.8, seed=4)
        SOUNDS["mg"] = gun_noise(0.16, 8500, 0.45, 75, 0.9, seed=5)
        SOUNDS["shotgun"] = gun_noise(0.55, 13000, 0.4, 58, 1.0, 0.09, seed=6)
        SOUNDS["sniper"] = gun_noise(0.9, 13000, 0.85, 70, 0.8, 0.17, seed=7)
        SOUNDS["rocket"] = synth([90, 130, 190], 0.16, 5000, "noise")
        SOUNDS["blast"] = gun_noise(0.8, 14000, 0.16, 45, 1.0, 0.11, seed=8)
        SOUNDS["pump"] = synth([260, 0, 190], 0.045, 3500, "square")
        SOUNDS["bolt"] = synth([900, 0, 0, 600], 0.035, 2600, "square")
        SOUNDS["hit"] = gun_noise(0.07, 4000, 0.6, seed=9)
        SOUNDS["reload"] = synth([180, 0, 320], 0.05, 3000, "square")
        SOUNDS["empty"] = synth([1400], 0.03, 2000, "square")
    except pygame.error:
        print("No sound device found - playing without sound.")


def sfx(name):
    if name in SOUNDS:
        SOUNDS[name].play()


def got_hit():
    """The player was hurt: the warning sound, and a jolt if screen shake is on."""
    sfx("hurt")
    if settings["shake"]:
        hit_shake[0] = 16


def song_choices():
    """What the song picker offers: the game's choice, a whole style, or one song."""
    return ["Auto"] + list(GENRES) + ["Classic"] + LEVEL_SONGS


def chosen_track(level):
    """The track for your pick in Settings, or None to leave it to the game."""
    song = settings.get("song", "Auto")
    if song in GENRES:
        return genre_track(song, level)
    if song == "Classic":
        return ready_track(level % CLASSIC_SONGS)
    if song in LEVEL_SONGS:
        return ready_track(LEVEL_SONGS.index(song))
    return None


def song_title(choice):
    if choice == "Auto":
        return "Game picks"
    return f"All {choice}" if choice in GENRES or choice == "Classic" else choice


def song_picker():
    """Scroll the list and pick what plays. Returns False if the window is closed."""
    choices = song_choices()
    spot = choices.index(settings["song"]) if settings["song"] in choices else 0
    rows = 8
    while True:
        top = max(0, min(len(choices) - rows, spot - rows // 2))
        for event in menu_events(rows):
            if event.type == pygame.QUIT:
                return False
            picked = None
            if event.type == MENU_MOVE:
                spot = (spot + event.step) % len(choices)
                continue
            if event.type == pygame.MOUSEWHEEL:
                spot = max(0, min(len(choices) - 1, spot - event.y))
                continue
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
                return True
            if event.key in (pygame.K_UP, pygame.K_DOWN):
                spot = (spot + (1 if event.key == pygame.K_DOWN else -1)) % len(choices)
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):  # a page at a time
                spot = max(0, min(len(choices) - 1, spot + (rows if event.key == pygame.K_RIGHT else -rows)))
            elif event.key in (MENU_PICK, pygame.K_RETURN):
                picked = spot
            elif pygame.K_1 <= event.key < pygame.K_1 + rows:  # a number key, click or tap
                picked = top + event.key - pygame.K_1
            if picked is not None and picked < len(choices):
                spot = picked
                settings["song"] = choices[picked]
                settings["music_source"], settings["music"] = "Game", True
                play_music(wanted)
                save_settings()
        top = max(0, min(len(choices) - rows, spot - rows // 2))
        screen.fill((12, 14, 32))

        def write(line, y, color=(255, 255, 255), use=font):
            text = use.render(line, True, color)
            screen.blit(text, text.get_rect(center=(WIDTH // 2, y)))

        write("CHOOSE A SONG", 60)
        small = ToonFont(None, 26)
        write(f"Playing: {song_title(settings['song'])}", 105, (170, 240, 120), small)
        for row, choice in enumerate(choices[top:top + rows]):
            here = top + row == spot
            rect = (60, 135 + row * 56, WIDTH - 120, 50)
            register(rect, pygame.K_1 + row)
            glass_button(rect, song_title(choice), MINT if choice == settings["song"] else PINK if here else AQUA,
                         icon=(button_icon("ENTER") if here else "") if pad_in_use() else f"key:{row + 1}",
                         lit=here or choice == settings["song"])
        draw_words(f"{spot + 1} of {len(choices)}    {arrow_tok('Up')}{arrow_tok('Down')} scroll",
                   (WIDTH // 2, 600), (170, 190, 230), small)
        register((0, 620, WIDTH, 60), pygame.K_ESCAPE)
        draw_words(f"[[pad:{button_label('B')}]] back" if pad_in_use() else "[[key:Esc]] back", (WIDTH // 2, 650), use=small)
        show()
        clock.tick(30)


battle_song = None  # the level tune to hold on to when "keep song" is on
SONG_SECONDS = 60   # a song is about this long: whole turns of its loop, then the next one
song_length, songs_done = 0, 0


def play_music(name):
    """Called often. Picks a new tune when the scene changes, or after a while."""
    global now_playing, wanted, started, custom_on, battle_song, song_length, songs_done, level_tune
    wanted = name
    if not pygame.mixer.get_init():
        return
    if settings["music_source"] == "Folder" and settings["music"]:
        if custom_on or next_song():
            return  # your own songs are playing
    elif custom_on:
        custom_on = False
        pygame.mixer.music.stop()
        now_playing = None
    now = pygame.time.get_ticks()
    over = name in STYLES and now_playing is not None and now - started >= song_length
    if over:  # that song has finished: move along
        songs_done += 1
        if now_playing == battle_song:
            level_tune = random.choice([i for i in range(len(LEVEL_SONGS)) if i != level_tune])
            battle_song = None
    picked = chosen_track((1 if settings["keep_song"] else level_of(globals().get("score", 0))) + songs_done) if settings["music"] and name in STYLES else None
    if picked:
        name = picked  # the song you chose plays in every scene
    elif settings["music"]:
        level = level_of(globals().get("score", 0))
        if name == "battle":
            if not settings["keep_song"] or battle_song not in TRACKS:
                battle_song = pick_level_song(level)
            name = battle_song
        elif name == "boss":  # bosses trade between dubstep and rock
            name = genre_track(("Dubstep", "Rock")[level // 3 % 2], level // 3 + songs_done)
        elif name == "survival":
            name = genre_track("Techno", level + songs_done)
    if name in TRACKS and (name != now_playing or over):
        turn[name] = turn.get(name, -1) + 1
        pygame.mixer.Channel(0).play(TRACKS[name][turn[name] % len(TRACKS[name])], loops=-1)
        length = TRACKS[name][turn[name] % len(TRACKS[name])].get_length()
        song_length = int(1000 * length * max(1, round(SONG_SECONDS / max(length, 0.1))))
        now_playing, started = name, now


def song_list():
    """The music files in your folder."""
    try:
        folder = settings["music_folder"]
        return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                      if f.lower().endswith((".mp3", ".ogg", ".wav", ".flac")))
    except OSError:
        return []


def next_song():
    """Play the next file from your folder. Returns False if none will play."""
    global song_number, song_name, custom_on, now_playing
    songs = song_list()
    for _ in songs:  # skip over any file that will not load
        song_number = (song_number + 1) % len(songs)
        try:
            pygame.mixer.music.load(songs[song_number])
            pygame.mixer.music.play()
        except pygame.error:
            continue
        pygame.mixer.music.set_endevent(SONG_END)
        pygame.mixer.Channel(0).stop()
        song_name, custom_on, now_playing = os.path.basename(songs[song_number]), True, None
        return True
    song_name, custom_on = "", False
    return False


def type_folder():
    """Type or edit the folder path. Returns False if the window is closed."""
    text = settings["music_folder"]
    pygame.key.start_text_input()
    real_get()  # throw away the key press that opened this screen
    small = ToonFont(None, 26)
    while True:
        for event in real_get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.TEXTINPUT:
                text += event.text
                continue
            if event.type != pygame.KEYDOWN:
                event = next(iter(translate([event])), None)  # touch or controller
                if event is None:
                    continue
            if event.key == pygame.K_RETURN:
                settings["music_folder"] = os.path.expanduser(text.strip()) or DEFAULT_FOLDER
                return True
            if event.key == pygame.K_ESCAPE:
                return True
            if event.key == pygame.K_BACKSPACE:
                text = text[:-1]
        screen.fill((12, 14, 32))
        parts = [text[i:i + 48] for i in range(0, len(text), 48)] or [""]
        for row, line in enumerate(["Type your music folder:", ""] + parts
                                   + ["", "Enter to save, Esc to cancel", "~ means your home folder"]):
            if line == "Enter to save, Esc to cancel":
                draw_words("[[key:Enter]] to save    [[key:Esc]] to cancel", (WIDTH // 2, 200 + row * 32), use=small)
                continue
            label = small.render(line, True, (255, 255, 255))
            screen.blit(label, label.get_rect(center=(WIDTH // 2, 200 + row * 32)))
        show()
        clock.tick(30)


def save_settings():
    try:
        with open(SETTINGS_FILE, "w") as file:
            json.dump(settings, file)
    except OSError:
        pass  # could not save: the choice still works until you quit


def skip_song():
    """The Next song button: your folder's next file, or the game's next tune."""
    global song_length
    if not settings["music"]:
        return
    if custom_on:
        next_song()
        return
    if settings["song"] in LEVEL_SONGS:  # one chosen song: move your choice down the list
        settings["song"] = LEVEL_SONGS[(LEVEL_SONGS.index(settings["song"]) + 1) % len(LEVEL_SONGS)]
    else:
        song_length = 0  # count this one as finished
    play_music(wanted)


def playing_title():
    """What to call the game tune you are hearing."""
    name = str(now_playing)
    if name.startswith("level "):
        return LEVEL_SONGS[int(name[6:])]
    return f"{name.title()} tune {turn.get(name, 0) % len(TRACKS[name]) + 1}" if name in TRACKS else ""


def music_menu():
    """Choose between the game's music and your own. Returns False if the window is closed."""
    global song_number
    choice = 0
    while True:
        for event in menu_events(5):
            if event.type == pygame.QUIT:
                return False
            if event.type == MENU_MOVE:
                choice = (choice + event.step) % 5
                continue
            if event.type != pygame.KEYDOWN:
                continue
            key = pygame.K_1 + choice if event.key == MENU_PICK else event.key
            if key in (pygame.K_ESCAPE, pygame.K_AC_BACK, pygame.K_RETURN):
                return True
            if key == pygame.K_1:
                settings["music_source"] = "Folder" if settings["music_source"] == "Game" else "Game"
                if settings["music_source"] == "Folder":
                    try:
                        os.makedirs(settings["music_folder"], exist_ok=True)
                    except OSError:
                        pass  # the screen will show that no songs were found
                play_music(wanted)
            elif key == pygame.K_4:
                if not song_picker():
                    return False
            elif key == pygame.K_5:
                settings["keep_song"] = not settings["keep_song"]
                play_music(wanted)
            elif key == pygame.K_2:
                skip_song()
            elif key == pygame.K_3:
                if not type_folder():
                    return False
                if custom_on:
                    pygame.mixer.music.stop()
                    play_music("off")  # forget the old folder's song
                    song_number = -1
                    next_song()
                elif settings["music_source"] == "Folder":
                    play_music(wanted)
            save_settings()
        screen.fill((12, 14, 32))
        small = ToonFont(None, 26)
        def write(line, y, color=(255, 255, 255), use=font):
            text = use.render(line, True, color)
            screen.blit(text, text.get_rect(center=(WIDTH // 2, y)))
        write("MY MUSIC", 80)
        source = "my folder" if settings["music_source"] == "Folder" else "game tunes"
        for row, line in enumerate([f"1 - Play: {source}", "2 - Next song", "3 - Change folder (keyboard)", "4 - Choose a song",
                                    f"5 - Keep song: {'on' if settings['keep_song'] else 'off'}"]):
            number, words = line.split(" - ", 1)
            register((60, 120 + row * 52, WIDTH - 120, 46), pygame.K_1 + row)
            glass_button((60, 120 + row * 52, WIDTH - 120, 46), words, (MINT, PINK, SUN, AQUA, MINT)[row],
                         icon=(button_icon("ENTER") if row == choice else "") if pad_in_use() else "key:" + number,
                         lit=pad_in_use() and row == choice)
        folder = settings["music_folder"]
        write("Folder:", 390, (170, 190, 230), small)
        for row in range(0, len(folder), 34):
            write(folder[row:row + 34], 418 + row // 34 * 26, use=small)
        count = len(song_list())
        if not settings["music"]:
            status = "Music is turned off in Settings"
        elif custom_on:
            status = f"Now playing: {song_name[:40]}"
        elif settings["music_source"] == "Game" and playing_title():
            status = f"Now playing: {playing_title()}"
        else:
            status = f"{count} songs found" if count else "No songs yet: add mp3, ogg, wav or flac files"
        write(status, 510, (170, 240, 120), small)
        register((0, 620, WIDTH, 60), pygame.K_ESCAPE)
        draw_words(f"[[pad:{button_label('B')}]] back" if pad_in_use() else "[[key:Esc]] or [[key:OK]] back",
                   (WIDTH // 2, 650), use=small)
        show()
        clock.tick(30)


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
BRIGHT_STARS = {"Betelgeuse", "Rigel", "Dubhe", "Alkaid", "Schedar", "Caph", "Deneb", "Albireo",
                "Vega", "Acrux", "Gacrux"}
PLANETS = [("Mercury", (150, 140, 130), 16), ("Venus", (230, 200, 130), 24), ("Earth", (60, 120, 210), 26),
           ("Mars", (190, 90, 55), 20), ("Jupiter", (200, 160, 120), 50), ("Saturn", (215, 190, 130), 40),
           ("Uranus", (140, 210, 215), 32), ("Neptune", (70, 100, 210), 32)]
GALAXIES = ["Milky Way", "Andromeda", "Triangulum", "Whirlpool", "Pinwheel", "Sombrero"]
small_font = ToonFont(None, 20)


def sky_label(text, x, y, color=(170, 185, 215)):
    label = small_font.render(text, True, color)
    screen.blit(label, label.get_rect(center=(x, y)))


def shadow_box(area):
    """A see-through dark panel with a drop shadow, on the pixel grid."""
    left, top = area.left // 3 * 3, area.top // 3 * 3
    wide, tall = -(-area.width // 3) * 3, -(-area.height // 3) * 3
    panel_art = pygame.Surface((wide + 9, tall + 9), pygame.SRCALPHA)
    panel_art.fill((0, 0, 0, 90), (9, 9, wide, tall))        # the shadow it casts
    panel_art.fill((12, 8, 34, 165), (0, 0, wide, tall))     # the box
    for edge in ((3, 0, wide - 6, 3), (3, tall - 3, wide - 6, 3), (0, 3, 3, tall - 6), (wide - 3, 3, 3, tall - 6)):
        panel_art.fill((150, 140, 210, 210), edge)
    screen.blit(panel_art, (left, top))


def holo_halo(area):
    """The star map's hologram: a beam from a little projector, a glowing disc and a turning halo."""
    ticks = pygame.time.get_ticks()
    glow = 0.9 + 0.1 * math.sin(ticks / 90) * math.sin(ticks / 370)  # a faint flicker
    art = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    cyan = (90, 235, 255)

    def shade(alpha):
        return (*cyan, int(alpha * glow))

    ring = area.inflate(34, 40)
    ring.left = max(ring.left, 6)
    cx, cy, rx, ry = ring.centerx, ring.centery, ring.width / 2, ring.height / 2
    base = max(ring.bottom + 30, 542)  # the projector sits on the lip of the dashboard
    for spread, alpha in ((1.0, 36), (0.62, 40), (0.3, 48)):  # the beam fanning up from the projector
        plain["polygon"](art, shade(alpha), [(cx - 9, base), (cx + 9, base),
                                             (cx + rx * spread, cy + ry * 0.45), (cx - rx * spread, cy + ry * 0.45)])
    plain["ellipse"](art, (16, 54, 92, 250), ring)  # solid, so nothing outside shows through the map
    for y in range(ring.top + 4 + ticks // 90 % 6, ring.bottom - 3, 6):  # scan lines creeping down
        half = rx * math.sqrt(max(0.0, 1 - ((y - cy) / ry) ** 2))
        art.fill((26, int(82 * glow), int(122 * glow), 250), (int(cx - half), y, int(half * 2), 2))
    plain["ellipse"](art, shade(70), ring.inflate(10, 10), 6)   # the soft edge of the halo
    plain["ellipse"](art, shade(235), ring, 3)
    for i in range(12):  # bright ticks travelling round the ring
        angle = i * math.tau / 12 + ticks / 1400
        long = 9 if i % 3 == 0 else 4
        a = (cx + math.cos(angle) * (rx + 3), cy + math.sin(angle) * (ry + 3))
        b = (cx + math.cos(angle) * (rx + 3 + long), cy + math.sin(angle) * (ry + 3 + long))
        pygame.draw.line(art, shade(220), a, b, 3)
    plain["ellipse"](art, (30, 40, 70, 255), (cx - 24, base - 6, 48, 15))  # the projector
    plain["ellipse"](art, shade(255), (cx - 24, base - 6, 48, 15), 2)
    plain["ellipse"](art, (225, 255, 255, 255), (cx - 9, base - 3, 18, 7))
    screen.blit(art, (0, 0))


def draw_space(score):
    """Each level shows a new planet out of the window."""
    number = score // POINTS_PER_LEVEL
    planet, color, size = PLANETS[number % len(PLANETS)]
    draw_planet(planet, 440, 190, size, color)
    sky_label(planet, 440, 190 + size + 14)


def draw_hologram(score):
    """Each level shows a new constellation on the dashboard's holographic star map."""
    number = score // POINTS_PER_LEVEL

    name, stars_in_it, lines = CONSTELLATIONS[number % len(CONSTELLATIONS)]
    spots = [(82 + sx * 75, 370 + sy * 70) for _, sx, sy in stars_in_it]  # small, in the bottom left corner of the glass
    area = small_font.render(name.upper(), True, (190, 250, 255)).get_rect(midleft=(34, 348))
    for (star, _, _), (x, y) in zip(stars_in_it, spots):
        area.union_ip((x - 8, y - 8, 16, 16))
        if star in BRIGHT_STARS:
            area.union_ip(small_font.render(star, True, (170, 185, 215)).get_rect(center=(x, y + 10)))
    holo_halo(area)
    for i, j in lines:
        (ax, ay), (bx, by) = spots[i], spots[j]
        steps = max(1, int(math.hypot(bx - ax, by - ay) // 7))
        for n in range(1, steps):  # a dotted line of pixels
            screen.fill((80, 210, 240), ((ax + (bx - ax) * n / steps) // 3 * 3, (ay + (by - ay) * n / steps) // 3 * 3, 3, 3))
    for (star, _, _), (x, y) in zip(stars_in_it, spots):
        screen.fill((80, 210, 240), (x // 3 * 3 - 3, y // 3 * 3 - 3, 9, 9))  # glow round each star
        screen.fill((240, 255, 255), (x // 3 * 3, y // 3 * 3, 3, 3))
        if star in BRIGHT_STARS:  # naming every star would be unreadable at this size
            sky_label(star, x, y + 10)
    title = small_font.render(name.upper(), True, (190, 250, 255))
    screen.blit(title, title.get_rect(midleft=(34, 348)))


def draw_sky(score):
    """Fade toward the current sky color and drift the stars downward."""
    target = SKIES[(score // POINTS_PER_LEVEL) % len(SKIES)]
    for i in range(3):
        sky[i] += (target[i] - sky[i]) * 0.02
    space_backdrop([round(c) for c in sky])
    for star in stars:
        star[1] = (star[1] + star[2] * 0.4) % HEIGHT  # bigger stars move faster
        draw_star(star[0], star[1], star[2])
    draw_space(score)


# ---- Wormhole ----
def new_warp():
    return {"mode": None,     # None, "enter", "bonus" or "leave"
            "portal": None,   # [x, y] while a wormhole is on screen
            "wait": 900,      # frames until the next wormhole (60 = 1 second)
            "timer": 0, "items": [], "rapid": 0, "spare": 0, "message": ""}


WARP_OUT_BUTTON = pygame.Rect(WIDTH - 210, 10, 200, 46)


def draw_portal(x, y, size, tick):
    """The wormhole: a swirl of blue-violet rings around a bright throat."""
    def paint(art, c):
        r = size / PIXEL
        for ring, color in enumerate(((60, 30, 150), (90, 70, 215), (100, 130, 250), (120, 200, 255))):
            k = 1 - ring * 0.2
            wobble = math.sin(tick / 8 + ring) * r * 0.05
            plain["ellipse"](art, color, (c - r * k - wobble, c - r * k * 0.82 + wobble,
                                          (r * k + wobble) * 2, (r * k * 0.82 - wobble) * 2))
        dot = max(1, round(r / 24))
        for arm in range(6):
            for i in range(20):
                k = i / 20
                angle = arm * math.tau / 6 + k * 3 - tick / 12
                reach = r * (1 - k * 0.8)
                art.fill((230, 245, 255) if i % 3 == 0 else (170, 180, 255),
                         (round(c + math.cos(angle) * reach), round(c + math.sin(angle) * reach * 0.82), dot, dot))
        plain["ellipse"](art, (240, 252, 255), (c - r * 0.2, c - r * 0.16, r * 0.4, r * 0.32))

    pixel_blit(x, y, size * 1.15, paint)


def draw_cutscene(t, title):
    """t counts from 0 to 180 (3 seconds)."""
    screen.fill((5, 0, 20))
    center = (WIDTH // 2, HEIGHT // 2)
    for i in range(14):  # rings rushing toward you
        radius = (t * 7 + i * 40) % 560
        offset = math.sin(t / 15 + i) * radius / 12
        pygame.draw.circle(screen, (80 + i * 12, 60, 220), (center[0] + offset, center[1]), radius + 2, 2)
    draw_ship(WIDTH // 2, int(HEIGHT - 80 - (HEIGHT / 2 - 80) * t / 180))
    message_line(title, 90)
    button_prompt("ENTER", "to skip", (WIDTH // 2, HEIGHT - 30))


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


def under_cursor(player_x, targets):
    """The enemy the mouse is pointing at in the cockpit view, if any."""
    best, nearest = None, 0
    for e in targets:
        if 0 < e["y"] < HEIGHT - 100:
            sx, sy, k = project(e["x"], e["y"], player_x)
            gap = math.hypot(cursor[0] - sx, cursor[1] - sy)
            if gap < max(45, 130 * k) and (best is None or gap < nearest):
                best, nearest = e, gap
    return best


def draw_cockpit():
    """Show the same battle from the pilot's seat."""
    far = HEIGHT - 70  # how far ahead your weapons reach
    if active["V Light"] and not game_over:
        spread = 75 if 39 in extra["skills"] else 0
        pygame.draw.polygon(screen, (170, 220, 255), [(150 - spread, HEIGHT), (450 + spread, HEIGHT),
                                                      (315 + spread // 5, HORIZON), (285 - spread // 5, HORIZON)])
    for i, (lean, time_left) in enumerate(shots):
        if time_left > 0 and not game_over:
            end = project(player_x + lean * far, 0, player_x)[:2]
            path = [end]
            if beam_target and i == len(shots) // 2:  # both guns meet exactly on the target
                path.insert(0, project(beam_target[0], beam_target[1], player_x)[:2])
            for gun in (80, WIDTH - 80):
                points = [(gun, HEIGHT - 110)] + path
                pixel_beam(points, BEAM_COLORS[ship["beam"]][1])
            if len(path) > 1:
                pixel_burst(path[0][0], path[0][1], 8 + time_left * 1.5, (255, 90, 120))
    if beacon and not game_over:
        bx, by = project(beacon[0], beacon[1], player_x)[:2]
        for i in range(16):  # a ring of blinking landing lights
            angle = i * math.tau / 16
            spot = (bx + math.cos(angle) * 30, by + math.sin(angle) * 30)
            lit = (i + pygame.time.get_ticks() // 120) % 4 == 0
            screen.fill(INK, (spot[0] - 5, spot[1] - 5, 12, 12))
            screen.fill((235, 255, 240) if lit else (90, 230, 150), (spot[0] - 2, spot[1] - 2, 6, 6))
        draw_words(f"Press {tok('DOWN')} to land", (WIDTH // 2, 256), (150, 255, 190))
    if warp["portal"] and not game_over:
        sx, sy, k = project(warp["portal"][0], warp["portal"][1], player_x)
        draw_portal(sx, sy, max(8, 90 * k), pygame.time.get_ticks() // 16)
        button_prompt("UP", "to enter", (max(110, min(WIDTH - 110, sx)), 282), (210, 180, 255))
    if rift["spot"] and not game_over:
        sx, sy, k = project(rift["spot"][0], rift["spot"][1], player_x)
        draw_void_rift(sx, sy, max(8, 75 * k), pygame.time.get_ticks() // 16)
        button_prompt("UP", "to enter the void", (WIDTH // 2, 278), (130, 255, 225), ToonFont(None, 22))
        risk = ToonFont(None, 24).render("Bonus battle - 3 hits ends your run", True, (255, 130, 150))
        screen.blit(risk, risk.get_rect(center=(WIDTH // 2, 300)))
    if hole["spot"] and not game_over:
        sx, sy, k = project(hole["spot"][0], hole["spot"][1], player_x)
        draw_dark_hole(sx, sy, max(8, 75 * k), pygame.time.get_ticks() // 16)
        button_prompt("UP", "to enter the dark hole", (WIDTH // 2, 278), (200, 160, 255), ToonFont(None, 22))
        risk = ToonFont(None, 24).render("Bonus loot - dying ends your run", True, (255, 210, 120))
        screen.blit(risk, risk.get_rect(center=(WIDTH // 2, 300)))
    if boss:
        sx, sy, k = project(boss["x"], boss["y"], player_x)
        art = boss["art"]
        size = (max(8, int(art.get_width() * 4.6 * k)), max(8, int(art.get_height() * 4.6 * k)))
        screen.blit(pygame.transform.scale(art, size), pygame.Rect((0, 0), size).move(sx - size[0] // 2, sy - size[1] // 2))
        pygame.draw.rect(screen, (80, 30, 30), (110, 128, 280, 12))
        pygame.draw.rect(screen, (255, 70, 90), (110, 128, max(0, 280 * boss["health"] / boss["max"]), 12))
        label = ToonFont(None, 24).render(boss["name"], True, boss["color"])
        screen.blit(label, label.get_rect(center=(250, 154)))
    else:
        for blob in sorted(blobs, key=lambda b: b["y"]):  # nearest drawn last
            if blob["y"] > 0:
                sx, sy, k = project(blob["x"], blob["y"], player_x)
                put(drone_art(), sx, sy - 4 * k, k * 2.1)
    if ship["gun"] and not game_over:
        color = BEAM_COLORS[ship["beam"]][1]
        for i, b in enumerate(slugs):
            def seen(x, y):
                sx, sy, k = project(x, y, player_x)
                gone = max(0.0, min(1.0, (HEIGHT - 70 - y) / 220))
                return ((80 if i % 2 else WIDTH - 80) * (1 - gone) + sx * gone,
                        (HEIGHT - 110) * (1 - gone) + sy * gone), k
            head, k = seen(b["x"], b["y"])
            if b["blast"]:
                smoke_trail(head[0], head[1])
                draw_rocket(head[0], head[1], b["vx"], b["vy"], max(0.4, k * 1.4))
            else:
                tail = seen(b["x"] - b["vx"] * 1.6, b["y"] - b["vy"] * 1.6)[0]
                long = 4 if ship["gun"] == 6 else 1  # the sniper leaves a long streak
                if long > 1:
                    far_tail = seen(b["x"] - b["vx"] * 4, b["y"] - b["vy"] * 4)[0]
                    pygame.draw.line(screen, (220, 235, 255), far_tail, head, 3)
                pygame.draw.line(screen, color, tail, head, max(3, int(9 * k)))
                pixel_shot(head[0], head[1], color, max(4, int(12 * k)))
        for x, y, left in arsenal.booms:
            sx, sy, k = project(x, y, player_x)
            pixel_burst(sx, sy, max(8, (20 + (14 - left) * 5) * k * 1.3), (255, 140, 50))
        for x, y, left in impacts:
            sx, sy, k = project(x, y, player_x)
            draw_impact(sx, sy, left, max(0.5, k * 1.6))
        if arsenal.flash:
            for gun_x in (80, WIDTH - 80):
                if arsenal.flash == 4 and not extra["open"]:
                    muzzle(ship["gun"], gun_x, HEIGHT - 116, 0.35 if gun_x < WIDTH // 2 else -0.35, -1, 1.5)
                pixel_burst(gun_x, HEIGHT - 116, 8 + arsenal.flash * 3, GUN_EFFECTS[ship["gun"]][0])
    if active["N Clone"]:
        clone_x = WIDTH - player_x
        sx, sy, k = project(clone_x, HEIGHT - 170, player_x)
        twin = ship_sprite((70, 170, 255))
        twin = pygame.transform.scale(twin, (max(1, int(twin.get_width() * k)), max(1, int(twin.get_height() * k))))
        screen.blit(twin, twin.get_rect(center=(sx, sy)))
        for lean, time_left in shots:
            if time_left > 0 and not game_over:
                end = project(clone_x + lean * far, 0, player_x)[:2]
                pixel_beam([(sx, sy), end], (60, 180, 255), 9)
    for x, y, vx, vy in missiles:
        sx, sy, k = project(x, y, player_x)
        draw_rocket(sx, sy, vx, vy, max(0.35, k * 1.3))
    if not ship["gun"] and not game_over and any(t == BEAM_TIME - 1 for _, t in shots):
        for gun_x in (80, WIDTH - 80):
            muzzle(0, gun_x, HEIGHT - 116, 0.35 if gun_x < WIDTH // 2 else -0.35, -1, 1.5)
    draw_effects()
    shake_screen()  # before the frame, so only the view outside jolts
    if ship["gun"] and not game_over:
        message_line(arsenal.status(), HEIGHT - 196)
    if active["C Shield"]:
        draw_cockpit_aura()  # before the frame, so the glass and dashboard sit in front of it
    draw_hologram(score)  # inside the cockpit, so nothing outside can pass in front of it
    draw_cockpit_frame()


BLOCK = DOT  # how chunky the pixels are
late_labels = []  # lettering drawn after the pixels, so it stays easy to read
late_badges = []  # button pictures, drawn after the pixels too


def pixelated(draw):
    """Run a drawing function, then redraw what it made as big square pixels."""
    global screen
    real, layer = screen, pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    screen = layer
    try:
        draw()
    finally:
        screen = real
    small = pygame.transform.scale(layer, (WIDTH // BLOCK, HEIGHT // BLOCK))
    screen.blit(pygame.transform.scale(small, (small.get_width() * BLOCK, small.get_height() * BLOCK)), (0, 0))


def draw_cockpit_frame():
    late_labels.clear()
    late_badges.clear()
    draw_cockpit_parts()
    for icon, where in late_badges:  # the key or controller button that works each one
        badge = pygame.Surface((80, 32), pygame.SRCALPHA)
        draw_badge(badge, icon, 32)
        badge = badge.subsurface(badge.get_bounding_rect())
        box = screen.blit(badge, badge.get_rect(center=where))
        if hasattr(screen, "text_boxes"):
            screen.text_boxes.append(box)  # keep it crisp, like lettering


def draw_cockpit_parts():
    """Cockpit and hands, painted small and blown up like the characters: outlined and shaded."""
    trim = COLORS[ship["color"]][1]  # your ship color
    art = pygame.Surface((WIDTH // PIXEL, HEIGHT // PIXEL + 1), pygame.SRCALPHA)
    steel = (62, 68, 94)
    for near, far, inward in ((8, 3, 1), (WIDTH - 8, WIDTH - 3, -1)):  # canopy struts and corner braces
        panel(art, [(far - 12 * inward, 0), (far + 9 * inward, 0), (near + 9 * inward, 594), (near - 12 * inward, 594)], steel)
        line(art, shade_of(trim, 0.6), (far + 9 * inward, 20), (near + 9 * inward, 588), 6)
        line(art, trim, (far + 6 * inward, 20), (near + 6 * inward, 588), 3)
        panel(art, [(far, 0), (far + 76 * inward, 0), (far + 62 * inward, 18), (far + 18 * inward, 62), (far, 76)], steel)
        for dx, dy in ((18, 10), (44, 8), (12, 34), (10, 56)):
            rivet(art, far + dx * inward, dy)
        for y in range(110, 560, 75):
            rivet(art, far + (near - far) * y / 590, y)
    panel(art, [(60, -3), (WIDTH - 60, -3), (WIDTH - 72, 12), (72, 12)], steel)
    line(art, trim, (76, 10), (WIDTH - 76, 10), 3)
    draw_console(art, trim)
    draw_yoke(art, trim)
    screen.blit(pygame.transform.scale(art, (art.get_width() * PIXEL, art.get_height() * PIXEL)), (0, 0))


GLOW = (90, 215, 255)


def small(point):
    return (round(point[0] / PIXEL), round(point[1] / PIXEL))


def line(art, color, start, end, width):
    pygame.draw.line(art, color, small(start), small(end), max(1, round(width / PIXEL)))


def panel(art, corners, color):
    """A metal plate: lit along its top and left edges, shadowed below, with a dark outline."""
    points = [small(p) for p in corners]
    plain["polygon"](art, color, points)
    mx = sum(x for x, _ in points) / len(points)
    my = sum(y for _, y in points) / len(points)
    for first, second in zip(points, points[1:] + points[:1]):
        dx, dy = (first[0] + second[0]) / 2 - mx, (first[1] + second[1]) / 2 - my
        inset = [(x + (1 if x < mx else -1), y + (1 if y < my else -1)) for x, y in (first, second)]
        pygame.draw.line(art, shade_of(color, 1.35 if dx + dy * 2 < 0 else 0.62), inset[0], inset[1])
    plain["polygon"](art, INK, points, 1)


def rivet(art, x, y):
    spot = small((x, y))
    art.fill(INK, (spot[0] - 1, spot[1] - 1, 3, 3))
    art.fill((190, 196, 226), (spot[0] - 1, spot[1] - 1, 2, 2))


def button(art, x, y, radius, color):
    """A domed button in a dark socket."""
    spot, r = small((x, y)), max(2, round(radius / PIXEL))
    plain["circle"](art, INK, spot, r + 1)
    plain["circle"](art, shade_of(color, 0.6), spot, r)
    plain["circle"](art, color, (spot[0] - 1, spot[1] - 1), max(1, r - 1))
    art.fill((255, 255, 255), (spot[0] - r // 2 - 1, spot[1] - r // 2 - 1, 2 if r > 3 else 1, 1))


def monitor(art, corners, t):
    """A dark glass screen in a bevelled bezel, with scan lines and a glint."""
    mx = sum(x for x, _ in corners) / len(corners)
    my = sum(y for _, y in corners) / len(corners)
    panel(art, [(x + (7 if x > mx else -7), y + (6 if y > my else -6)) for x, y in corners], (86, 94, 130))
    points = [small(p) for p in corners]
    plain["polygon"](art, (8, 26, 48), points)
    left, right = min(x for x, _ in corners), max(x for x, _ in corners)
    top, bottom = min(y for _, y in corners), max(y for _, y in corners)
    for y in range(top + 6, bottom - 3, 9):
        line(art, (14, 44, 72), (left + 15, y), (right - 15, y), 3)
    sweep = top + 4 + (t // 3) % max(1, bottom - top - 8)
    line(art, (30, 90, 130), (left + 12, sweep), (right - 12, sweep), 3)
    plain["polygon"](art, GLOW, points, 1)
    line(art, (190, 240, 255), (left + 18, top + 5), (left + 40, top + 5), 3)


def draw_console(art, trim):
    """The instrument panel: three screens and a light for each ability."""
    t = pygame.time.get_ticks() // 16
    body = [(0, 588), (50, 564), (200, 537), (400, 537), (550, 564), (WIDTH, 588)]
    panel(art, [(0, HEIGHT)] + body + [(WIDTH, HEIGHT)], (48, 52, 80))
    for first, second in zip(body, body[1:]):  # padded lip with a trim stripe
        line(art, INK, (first[0], first[1] + 3), (second[0], second[1] + 3), 15)
        line(art, (92, 100, 140), (first[0], first[1]), (second[0], second[1]), 9)
        line(art, shade_of(trim, 0.65), (first[0], first[1] + 9), (second[0], second[1] + 9), 3)
        line(art, shade_of(trim, 1.4), (first[0], first[1] - 2), (second[0], second[1] - 2), 3)
    for x in (16, 70, 196, 404, 530, 584):
        rivet(art, x, 690)

    monitor(art, [(236, 547), (364, 547), (382, 567), (372, 612), (228, 612), (218, 567)], t)
    for radius in (27, 18):
        plain["circle"](art, (50, 140, 190), small((300, 579)), radius // PIXEL, 1)
    for i in range(12):
        angle = i * math.tau / 12 + t / 90
        line(art, GLOW, (300 + math.cos(angle) * 21, 579 + math.sin(angle) * 21),
             (300 + math.cos(angle) * 27, 579 + math.sin(angle) * 27), 3)
    line(art, (255, 160, 70), (300, 579), (300 + velocity * 3, 561), 4)

    monitor(art, [(80, 567), (188, 559), (199, 580), (190, 620), (64, 624), (59, 587)], t)
    for i in range(8):  # engine bars, built from lit segments
        high = 12 + int(18 * abs(math.sin(t / 14 + i * 0.8)))
        color = GLOW if i % 3 else (255, 160, 70)
        for level in range(0, high, 6):
            spot = small((80 + i * 13, 609 - level))
            art.fill(color, (spot[0], spot[1], 3, 1))
    monitor(art, [(412, 559), (520, 567), (541, 587), (536, 624), (410, 620), (401, 580)], t)
    for radius in (24, 15, 6):
        plain["circle"](art, (50, 140, 190), small((472, 592)), radius // PIXEL, 1)
    line(art, GLOW, (472, 592), (472 + math.cos(t / 20) * 24, 592 + math.sin(t / 20) * 24), 3)
    for i, color in enumerate(((255, 160, 70), (230, 240, 255), (90, 170, 250))):
        for x in (38, 562):
            button(art, x, 594 + i * 13, 6, color if (t // 30 + i) % 3 else (70, 80, 112))

    for x in (96, 504):  # a shelf under the ability buttons
        panel(art, [(x - 68, 622), (x + 68, 622), (x + 72, 678), (x - 72, 678)], (38, 42, 66))
    # ability buttons: green is ready, yellow is on, grey is recharging
    for i, name in enumerate(ABILITIES):
        x = 52 + i * 44 if i < 3 else 460 + (i - 3) * 44
        lit = (255, 225, 80) if active[name] else (96, 102, 130) if cooldown[name] else (90, 240, 170)
        button(art, x, 638, 18, lit)
        ability_symbol(art, name, small((x, 638)))
        late_badges.append((button_icon(name[0]), (x, 668)))


# a picture for each ability, stamped on its button
ABILITY_SYMBOLS = {
    "Z": ["...#...", "#..#..#", "#..#..#", ".#.#.#.", ".#.#.#.", "..###..", "...#..."],  # three shots
    "X": ["#######", ".#...#.", "..#.#..", "...#...", "..###..", ".#####.", "#######"],  # hourglass
    "C": ["#######", "#.....#", "#..#..#", "#.###.#", ".#.#.#.", "..#.#..", "...#..."],  # shield
    "V": ["#..#..#", ".#.#.#.", "..###..", "#######", "..###..", ".#.#.#.", "#..#..#"],  # burst of light
    "B": ["...#...", "..###..", "..#.#..", "..###..", ".#####.", "##.#.##", "...#..."],  # missile
    "N": ["####...", "#..#...", "#.#####", "###...#", "..#...#", "..#...#", "..#####"],  # two of you
}


def ability_symbol(art, name, spot):
    for y, row in enumerate(ABILITY_SYMBOLS[name[0]]):
        for x, mark in enumerate(row):
            if mark == "#":
                art.fill(INK, (spot[0] - 3 + x, spot[1] - 3 + y, 1, 1))


GLOVE = [  # a left hand wrapped round the grip
    "....llll.......", "...lmmmmm......", "..llmmmmllll...", ".llmmmmlmmmmm..", ".lmmmmmkkkkkkd.",
    ".lmmmmmlmmmmmmd", ".lmmmmmkkkkkkkd", ".lmmmmmlmmmmmmd", ".lmmmmmkkkkkkd.", ".lmmmmmlmmmmmd.",
    "..dmmmmmkkkkd..", "..ddmmmmmddd...", "..kgggggggk....", "..ceeeeeeeec...", "..cccccccccc...",
]


def glove_art(color):
    def make():
        art = pixel_sprite(GLOVE, tones(color, g=(200, 206, 232), c=(46, 62, 118), e=(88, 116, 196)))
        return pygame.transform.scale(art, (art.get_width() // PIXEL, art.get_height() // PIXEL))
    return cached(("glove", tuple(color)), make)


def draw_yoke(art, trim):
    """The steering wheel, and your gloved hands on it. It leans as you steer."""
    lean = max(-0.5, min(0.5, velocity * 0.07))
    hub = pygame.math.Vector2(300, 638)

    def at(x, y):
        return hub + pygame.math.Vector2(x, y).rotate_rad(lean) * 0.86

    panel(art, [(268, HEIGHT), (283, 640), (317, 640), (332, HEIGHT)], (40, 44, 68))  # column
    rim = [at(*p) for p in ((-96, -58), (-108, -10), (-92, 34), (-45, 52), (45, 52), (92, 34), (108, -10), (96, -58))]
    for width, color, lift in ((24, INK, 0), (18, (58, 64, 92), 0), (6, (116, 126, 170), 4)):
        for first, second in zip(rim, rim[1:]):
            line(art, color, (first.x - lift / 2, first.y - lift), (second.x - lift / 2, second.y - lift), width)
        for point in rim:
            plain["circle"](art, color, small((point.x - lift / 2, point.y - lift)), max(1, width // 6))
    for end in ((-102, -8), (102, -8), (0, 50)):  # spokes
        line(art, INK, hub, at(*end), 27)
        line(art, (78, 86, 122), hub, at(*end), 20)
        line(art, (140, 150, 194), hub + (0, -7), at(*end) + (0, -7), 3)
        line(art, GLOW, at(end[0] * 0.42, end[1] * 0.42), at(end[0] * 0.74, end[1] * 0.74), 4)
    for x in (-62, -42, 42, 62):  # thumb buttons
        spot = at(x, -14)
        button(art, spot.x, spot.y, 9, (255, 160, 70) if abs(x) > 50 else GLOW)
    # the ship's power core: a violet crystal held in a six-sided mount that leans with the wheel
    def ring(reach, turn=0):
        return [at(math.cos(math.tau * i / 6 + turn) * reach, math.sin(math.tau * i / 6 + turn) * reach)
                for i in range(6)]
    for reach, color in ((37, trim), (29, (38, 32, 70))):
        panel(art, [(point.x, point.y) for point in ring(reach)], color)
    for point in ring(33):  # bolts holding the mount
        plain["circle"](art, (255, 214, 110), small((point.x, point.y)), 1)
    pulse = pygame.time.get_ticks() // 260 % 4  # the crystal breathes
    glow = [(150, 92, 232), (172, 112, 246), (196, 138, 255), (172, 112, 246)][pulse]
    top, right, bottom, left = at(0, -25), at(15, 0), at(0, 25), at(-15, 0)
    panel(art, [(top.x, top.y), (right.x, right.y), (bottom.x, bottom.y), (left.x, left.y)], glow)
    for first, second in ((top, at(0, 0)), (left, at(0, 0)), (at(0, 0), right), (at(0, 0), bottom)):  # facets
        line(art, (228, 196, 255), first, second, 3)
    line(art, (255, 250, 255), at(-7, -7), at(-2, -15), 4)

    color = PILOTS[ship["pilot"]][4]
    for side in (-1, 1):
        grip = at(side * 103, -28)
        elbow = pygame.math.Vector2(300 + side * 140, HEIGHT + 55)
        wrist = grip + (elbow - grip).normalize() * 24
        across = (elbow - grip).normalize().rotate(90)
        panel(art, [wrist + across * 18, elbow + across * 40, elbow - across * 40, wrist - across * 18], (46, 64, 122))
        for k in (0.3, 0.55):  # creases in the sleeve
            fold = wrist.lerp(elbow, k)
            line(art, (30, 40, 84), fold + across * (14 + 16 * k), fold - across * (6 * k), 4)
        hand = glove_art(color)
        if side > 0:
            hand = pygame.transform.flip(hand, True, False)
        hand = pygame.transform.rotate(hand, -round(math.degrees(lean) / 6) * 6)
        art.blit(hand, hand.get_rect(center=small((grip.x, grip.y + 6))))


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
    # page 4
    "GUNNERY": ["Big magazines", "Quick hands", "Armor piercer"],   # 28 29 30
    "DEFENSE": ["Slow bosses", "Safe return", "Thick shield"],      # 31 32 33
    "BOUNTY": ["Shop discount", "Extra credits", "Boss bounty"],    # 34 35 36
    # page 5
    "BEAM": ["Fast missiles", "Long beam", "Wide light"],           # 37 38 39
    "EXPLORER": ["Tough suit", "Cave hunter", "Loot finder"],       # 40 41 42
    # page 6
    "TRIPLE": ["Triple charge", "Triple time", "Triple power"],     # 43 44 45
    "TIME": ["Slow charge", "Slow time", "Boss freeze"],            # 46 47 48
    "GUARD": ["Shield charge", "Shield time", "Shield refill"],     # 49 50 51
    # page 7
    "LIGHT": ["Light charge", "Hot light", "Light refill"],         # 52 53 54
    "ARSENAL": ["Warheads", "Missile refill", "Clone charge"],      # 55 56 57
    "AMMO": ["Deep magazine", "Speed loader", "Sharpshooter"],      # 58 59 60
    # page 8
    "BANK": ["Rich bosses", "Lucky score", "Member price"],         # 61 62 63
    "LIVES": ["Spare life", "Second spare", "Life saver"],          # 64 65 66
    "HERO": ["Big heart", "Quick boots", "Rapid blaster"],          # 67 68 69
    # page 9
    "HUNTER": ["Warden breaker", "Special charge", "Dash charge"],  # 70 71 72
}
CHARGE_SKILLS = {"Z Triple": 43, "X Slow": 46, "C Shield": 49, "V Light": 52, "N Clone": 57}  # recharge sooner
LASTING_SKILLS = {"Z Triple": (44, 1.5), "X Slow": (47, 1.5), "C Shield": (50, 1.25)}          # run longer
TREE_PAGES = (len(TREE) + 2) // 3


def tree_columns():
    """How many branches are on the page you are looking at."""
    return len(list(TREE)[extra["page"] * 3:][:3])


def store_price(number):
    price = STORE[number][1]
    price = price * 4 // 5 if 34 in extra["skills"] else price
    return price * 9 // 10 if 63 in extra["skills"] else price


def new_extra():
    return {"lives": 0, "next_life": LIFE_EVERY, "credits": 0, "points": 0, "skills": set(), "open": False, "page": 0,
            "artifacts": 0, "mags": 0, "reload": 0, "run": time.time_ns()}


def points_left(score):
    """One skill point for each level gained, minus the ones spent."""
    return score // POINTS_PER_LEVEL + extra["points"] - len(extra["skills"])


def buy(number, score):
    """Skills are numbered 1-9: 1-3 lasers, 4-6 abilities, 7-9 survival."""
    needs_previous = (number - 1) % 3 != 0
    if number > len(TREE) * 3 or number in extra["skills"] or points_left(score) < 1:
        return
    if needs_previous and number - 1 not in extra["skills"]:
        return
    extra["skills"].add(number)
    if number in (7, 64, 65):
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
            register((x - 92, y - 40, 184, 80), pygame.K_0 + number - first)
            glass_button((x - 92, y - 40, 184, 80), "", MINT if owned else AQUA if unlocked else (100, 90, 130),
                         lit=owned or (bool(pads) and number - first - 1 == tree_cursor))
            small = ToonFont(None, 26).render(name, True, color)
            screen.blit(small, small.get_rect(center=(x, y + 16)))
            if not pad_in_use() or number - first - 1 == tree_cursor:
                badge = button_icon("ENTER") if pad_in_use() else f"key:{number - first}"
                glass_button((x - 22, y - 34, 44, 32), "", AQUA, icon=badge)
            if pads and number - first - 1 == tree_cursor:  # controller cursor
                pygame.draw.rect(screen, (255, 230, 80), (x - 98, y - 46, 196, 92), 3, border_radius=12)
            number += 1
    back = f"[[pad:{button_label('B')}]]" if pad_in_use() else tok("T")
    draw_words(f"Page {extra['page'] + 1}/{TREE_PAGES}    {tok('TAB')} next page    {back} back",
               (WIDTH // 2, HEIGHT - 50), (200, 200, 230))
    register((0, HEIGHT - 72, WIDTH // 2 + 60, 44), pygame.K_TAB)
    register((WIDTH // 2 + 60, HEIGHT - 72, WIDTH // 2 - 60, 44), pygame.K_t)


# ---- On foot ----
# our own pixel characters, facing right. Letters pick a color; "." is empty.
# m main, d main in shadow, l main highlight, s skin, v visor, w white, k dark, g metal, r red, b boots
PIXEL_HEROES = [
    [  # Nova: a ranger with a swept helmet and a star badge
        ".....rr.......", "....rlm.......", "...mmmmmm.....", "..mllmmmmm....", "..mlmvvvvvv...",
        "..mmmvwvvvv...", "..dmmmsssss...", "...ddsssss....", "....kkkkk.....", "...mllmmmd....",
        "..smmmwmmdg...", "..smmwwwmdgg..", "...dmmwmmd....", "....ddddd....."],
    [  # Boulder: a wide guard in heavy armour
        "....mmmmmm....", "...mllmmmmm...", "...mlvvvvvm...", "...mmvwwvvm...", "...dmmmmmmd...",
        ".gggkkkkkkggg.", "glllmmmmmmllmg", "glmmmmrrmmmmdg", "gmmmmrrrrmmmdg", ".ssmmmrrmmdss.",
        ".sskkkkkkkkss.", "...mmmmmmmd...", "...ddddddd....", "..............."],
    [  # Pip: a small hooded scout with a scarf
        "......m.......", ".....mmm......", "....mlmmm.....", "...mllmmmm....", "...mlssssm....",
        "...msskwskm...", "...dmsssssm...", "....rrrrrr....", "..rrrmmmmr....", ".rr.mlmmmd....",
        "....smmmmds...", "....kkkkkk....", "....dmmmmd....", ".............."],
    [  # Bolt: a round-headed robot
        "......r.......", "......g.......", "...gggggg.....", "..gwwggggg....", "..gwkkkkkkk...",
        "..gggkvvkvk...", "..ggggggggg...", "....kkkkk.....", "...mllmmmm....", "..gmmwvwmdg...",
        "..gmmvvvmdgg..", "...mmmmmmd....", "....kddkk.....", ".............."],
]
LEGS = [["....mm..mm....", "....dd..dd....", "....bbb.bbb..."],   # standing
        [".....mmmm.....", "...dd....mm...", "..bbb.....bbb."]]   # striding
PIXEL = 3
hero_cache = {}


def shade_of(color, k):
    """k below 1 darkens a color, above 1 mixes it toward white."""
    return tuple(int(c * k) if k <= 1 else int(c + (255 - c) * (k - 1)) for c in color)


def pixel_sprite(rows, colors):
    """Turn a letter grid into a picture with a thick dark outline."""
    wide = max(len(row) for row in rows)
    art = pygame.Surface((wide + 2, len(rows) + 2), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, letter in enumerate(row):
            if letter != ".":
                art.set_at((x + 1, y + 1), colors[letter])
    solid = pygame.mask.from_surface(art)
    for x in range(art.get_width()):
        for y in range(art.get_height()):
            if not solid.get_at((x, y)) and any(
                    0 <= x + dx < art.get_width() and 0 <= y + dy < art.get_height() and solid.get_at((x + dx, y + dy))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                art.set_at((x, y), INK)
    return pygame.transform.scale(art, (art.get_width() * PIXEL, art.get_height() * PIXEL))


# ---- World art: the same letter grids, outlines and three-tone shading as the characters ----
art_cache = {}
DRONE = [".d...........d.", "dmd...ggg...dmd", "dmmd.gmmmg.dmmd", "dllmmmlllmmmlld", ".dlmmwwmwwmmld.",
         "..dmmwkmkwmmd..", "...dmmmmmmmd...", "....dmmymmd....", ".....dmymd.....", "......dmd......",
         ".......d......."]
ALIENS = [  # one crystal creature for each row of the swarm
    ["....lm.....", "...llmm....", "..llmmmm...", ".lwkmmwkm..", ".lwwmmwwmd.", "llmmmmmmmdd", ".lmkkkkmmd.",
     "..lmmmmdd..", "...lmmdd...", "..d..d..d.."],
    ["l.........d", "ll.......dd", ".llmmmmmmd.", ".lmmmmmmmd.", "lmwkmmmwkmd", "lmwwmmmwwmd", ".mmmmkmmmd.",
     "..dmmmmmd..", "..d.ddd.d..", ".d.......d."],
    [".....l.....", "....lmd....", "..llmmmdd..", ".lmmmmmmmd.", "lmmwkmwkmmd", "lmmwwmwwmmd", "dmmmmmmmmmd",
     ".dmmkkkmmd.", "..ddmmmdd..", "....ddd...."],
    ["..lllllmm..", ".llmmmmmmd.", "llmmmmmmmmd", "lwwkmmmwwkd", "lwwwmmmwwwd", "mmmmmmmmmmd", ".dmmmmmmmd.",
     ".md.mmd.dm.", "md..md..dmd"],
]
WASP = ["....a...a....", ".....a.a.....", "....mmmmm....", "...mwkmkwm...", "...mmmmmmm...", "....kkkkk....",
        "...lmmmmmd...", "...kkkkkkk...", "...lmmmmmd...", "....kkkkk....", ".....mmd.....", "......k......"]
WINGS = [["ll.........ll", "lvvl.....lvvl", ".lvvl...lvvl.", "..lvvl.lvvl..", "...lvl.lvl..."],
         [".............", ".............", "lll.......lll", "lvvvll.llvvvl", ".llvvl.lvvll."]]
ROCKET = [".w.", "wwd", "lmd", "lmd", "lmd", "kmk", "rmr", "r.r", ".y."]


def tones(color, **extra):
    colors = {"m": color, "l": shade_of(color, 1.5), "d": shade_of(color, 0.6), "w": (255, 255, 255),
              "k": (52, 36, 70)}
    colors.update(extra)
    return colors


def cached(key, make):
    if key not in art_cache:
        if len(art_cache) > 500:
            art_cache.clear()
        art_cache[key] = make()
    return art_cache[key]


def put(art, x, y, scale=1):
    if scale != 1:
        art = pygame.transform.scale(art, (max(1, round(art.get_width() * scale)),
                                           max(1, round(art.get_height() * scale))))
    screen.blit(art, art.get_rect(center=(int(x), int(y))))


def drone_art():
    return cached("drone", lambda: pixel_sprite(DRONE, tones((232, 74, 100), g=(176, 182, 204), y=(255, 220, 90))))


def orb_art(radius, color, kind=""):
    """A shaded ball, lit from the top left. radius is in art pixels."""
    def make():
        size = radius * 2 + 3
        art = pygame.Surface((size, size), pygame.SRCALPHA)
        dice = random.Random(radius * 31 + sum(color))
        spots = [(dice.uniform(-0.6, 0.6), dice.uniform(-0.6, 0.6), dice.uniform(0.12, 0.3)) for _ in range(6)]
        for y in range(size):
            for x in range(size):
                dx, dy = (x - radius - 1) / (radius + 0.4), (y - radius - 1) / (radius + 0.4)
                if dx * dx + dy * dy > 1:
                    continue
                base = color
                if kind == "bands" and int((dy + 1 + math.sin(dx * 4) * 0.05) * 5) % 2:
                    base = shade_of(color, 0.76)
                if kind == "rock" and any(math.hypot(dx - sx, dy - sy) < r for sx, sy, r in spots):
                    base = shade_of(color, 0.78)
                if kind == "land" and any(math.hypot(dx - sx, dy - sy) < r * 1.5 for sx, sy, r in spots):
                    base = (90, 190, 100)
                light = math.hypot(dx + 0.4, dy + 0.4) + ((x + y) % 2) * 0.09  # dithered edges
                k = 1.45 if light < 0.35 else 1.0 if light < 0.95 else 0.7 if light < 1.35 else 0.48
                art.set_at((x, y), shade_of(base, k))
        solid = pygame.mask.from_surface(art)
        for x in range(size):
            for y in range(size):
                if not solid.get_at((x, y)) and any(
                        0 <= x + a < size and 0 <= y + b < size and solid.get_at((x + a, y + b))
                        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    art.set_at((x, y), INK)
        return pygame.transform.scale(art, (size * PIXEL, size * PIXEL))
    return cached(("orb", radius, tuple(color), kind), make)


def draw_orb(x, y, size, color, kind=""):
    """size is the radius on screen."""
    put(orb_art(max(1, round(size / PIXEL)), color, kind), x, y)


def draw_planet(name, x, y, size, color):
    radius = max(3, round(size / PIXEL))

    def ring(front):
        def paint(art, c):
            for i in range(160):
                angle = i * math.tau / 160
                if (math.sin(angle) > 0) != front:
                    continue
                for reach, shade in ((1.9, 0.75), (1.75, 1.2), (1.6, 1.0)):
                    art.fill(shade_of((214, 190, 140), shade),
                             (round(c + math.cos(angle) * radius * reach), round(c + math.sin(angle) * radius * reach * 0.3), 2, 2))
        pixel_blit(x, y, size * 2.1, paint)

    if name == "Saturn":
        ring(False)
    kind = ("bands" if name in ("Jupiter", "Saturn", "Neptune", "Uranus") else
            "land" if name == "Earth" else "rock")
    draw_orb(x, y, size, color, kind)
    if name == "Saturn":
        ring(True)


def draw_star(x, y, size, tint=(225, 225, 255)):
    """Square pixel stars: a dot, a little cross, or a twinkling sparkle."""
    x, y = int(x) // PIXEL * PIXEL, int(y) // PIXEL * PIXEL
    if size <= 1:
        screen.fill(shade_of(tint, 0.6), (x, y, 3, 3))
        return
    long = 3
    if size >= 3:
        long = 6 if (pygame.time.get_ticks() // 300 + x) % 4 else 3
        tint = (255, 240, 170)
    edge = shade_of(tint, 0.55)
    screen.fill(edge, (x - long, y, long * 2 + 3, 3))
    screen.fill(edge, (x, y - long, 3, long * 2 + 3))
    screen.fill(tint, (x, y, 3, 3))


def nebula():
    """Dithered gas clouds that brighten whatever sky color is behind them."""
    def make():
        dice = random.Random(12)
        wide, tall = WIDTH // PIXEL, HEIGHT // PIXEL + 1
        clouds = [(dice.uniform(0, wide), dice.uniform(0, tall), dice.uniform(25, 60),
                   dice.choice([(30, 12, 44), (8, 28, 40), (40, 8, 30)])) for _ in range(9)]
        art = pygame.Surface((wide, tall))
        for y in range(tall):
            for x in range(wide):
                total = [0, 0, 0]
                for cx, cy, r, color in clouds:
                    d = math.hypot(x - cx, (y - cy) * 1.7) / r
                    if d < 1:
                        step = int((1 - d) * 3 + ((x + y) % 2) * 0.5)  # bands with checkered edges
                        total = [total[i] + color[i] * step // 3 for i in range(3)]
                art.set_at((x, y), [min(255, c) for c in total])
        return pygame.transform.scale(art, (wide * PIXEL, tall * PIXEL))
    return cached("nebula", make)


def space_backdrop(color):
    screen.fill(color)
    screen.blit(nebula(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)


def pixel_beam(points, color, width=12):
    """A laser with a dark edge, a colored body and a white-hot middle."""
    for wide, paint in ((width, shade_of(color, 0.45)), (width - 4, color), (3, (255, 240, 245))):
        pygame.draw.lines(screen, paint, False, points, max(3, wide))


def pixel_burst(x, y, size, color):
    """A square-edged fireball: rings of blocks, white in the middle."""
    reach = max(PIXEL, size)

    def paint(art, c):
        r = reach / PIXEL
        for k, shade in ((1.0, shade_of(color, 0.7)), (0.75, color), (0.5, (255, 220, 110)), (0.25, (255, 252, 225))):
            points = [(c + math.cos(i * math.tau / 16) * r * k * (1 if i % 2 == 0 else 0.7),
                       c + math.sin(i * math.tau / 16) * r * k * (1 if i % 2 == 0 else 0.7)) for i in range(16)]
            plain["polygon"](art, shade, points)

    pixel_blit(x, y, reach * 1.1, paint)


def draw_rocket(x, y, vx, vy, scale=1.0):
    art = cached("rocket", lambda: pixel_sprite(ROCKET, tones((190, 196, 220), r=(235, 64, 80), y=(255, 200, 70))))
    turn = round(math.degrees(math.atan2(vx, -vy)) / 15) * 15
    put(cached(("rocket", turn), lambda: pygame.transform.rotate(art, -turn)), x, y, scale)


def paint_hangar():
    """The bay behind the hangar menu: riveted wall panels, lamps and a lit landing deck."""
    def make():
        art = pygame.Surface((WIDTH // PIXEL, HEIGHT // PIXEL + 1))
        art.fill((40, 30, 80))
        for row in range(0, 160, 32):
            for col in range(0, 200, 40):
                slab(art, (58, 44, 108), col, row, 40, 32)
                for dx, dy in ((3, 3), (35, 3), (3, 27), (35, 27)):
                    art.fill((140, 126, 196), (col + dx, row + dy, 2, 2))
        for x in (8, 186):
            slab(art, (86, 90, 128), x, 0, 7, 196)
            for y in range(12, 190, 24):
                slab(art, (120, 235, 255) if y % 48 == 12 else (255, 190, 90), x + 1, y, 5, 8)
        slab(art, (92, 98, 134), 0, 196, 200, 38)
        for x in range(0, 200, 12):  # warning stripes along the deck's edge
            plain["polygon"](art, (255, 205, 70), [(x, 197), (x + 6, 197), (x + 2, 202), (x - 4, 202)])
        for x in (73, 127):
            plain["ellipse"](art, INK, (x - 24, 188, 48, 14))
            plain["ellipse"](art, (120, 235, 255), (x - 22, 189, 44, 11))
            plain["ellipse"](art, (60, 70, 120), (x - 18, 191, 36, 7))
        return pygame.transform.scale(art, (art.get_width() * PIXEL, art.get_height() * PIXEL))
    screen.blit(cached("hangar", make), (0, 0))


def draw_explorer(x, y, facing, surface=None):
    """Draw your character. (x, y) is the middle of the body."""
    pilot = ship["pilot"]
    step = (int(x + y) // 14) % 2  # the legs move as you walk
    key = (pilot, step, facing[0] < 0)
    if key not in hero_cache:
        main = PILOTS[pilot][4]
        colors = {"m": main, "d": shade_of(main, 0.62), "l": shade_of(main, 1.5), "s": HERO_SKIN[pilot],
                  "y": (255, 210, 70), "h": (110, 62, 44), "v": (90, 225, 255), "w": (255, 255, 255), "k": (52, 36, 70), "g": (170, 176, 196),
                  "r": (235, 64, 80), "b": (96, 58, 54)}
        rows = [row[:14] for row in PIXEL_HEROES[pilot]]
        rows = [row for row in rows if row.strip(".")] + LEGS[step]
        sprite = pixel_sprite(rows, colors)
        hero_cache[key] = pygame.transform.flip(sprite, facing[0] < 0, False)
    sprite = hero_cache[key]
    (surface or screen).blit(sprite, sprite.get_rect(midbottom=(x, y + 20)))


BUG = [".k.........k.", "..k.......k..", "...mmmmmmm...", "..mllmmmmmm..", ".mllmmmmmmmm.",
       ".mwwmmmmmwwm.", ".mwkmmmmmkwm.", "..mmmmmmmmm..", "..dkkwkwkkd..", ".dd.dd.dd.dd."]
bug_cache = []


def draw_bug(x, y):
    """The crawling creatures, centred on (x, y)."""
    if not bug_cache:
        body = (190, 80, 205)
        bug_cache.append(pixel_sprite(BUG, {"m": body, "d": shade_of(body, 0.6), "l": shade_of(body, 1.45),
                                            "w": (255, 255, 255), "k": (52, 36, 70)}))
        bug_cache.append(pygame.transform.flip(bug_cache[0], True, False))
    sprite = bug_cache[(pygame.time.get_ticks() // 220) % 2]
    screen.blit(sprite, sprite.get_rect(center=(x, y - 1)))


def draw_aura(x, y, radius):
    """A soft, breathing energy glow with wisps rising off it."""
    t = pygame.time.get_ticks() / 1000
    reach = int(radius * 1.7)
    glow = pygame.Surface((reach * 2, reach * 2), pygame.SRCALPHA)
    breathe = 1 + math.sin(t * 5) * 0.07
    for i in range(9, 0, -1):  # many faint circles make a soft edge
        plain["circle"](glow, (90, 210, 255, 13), (reach, reach), radius * breathe * (0.6 + i * 0.09))
    for i in range(14):  # flickering tongues of light
        angle = i * math.tau / 14 + t * 0.9
        length = radius * (1.25 + 0.3 * math.sin(t * 9 + i * 2.3))
        points = [(reach + math.cos(angle + side) * radius * 0.82, reach + math.sin(angle + side) * radius * 0.82)
                  for side in (-0.16, 0.16)]
        points.insert(1, (reach + math.cos(angle) * length, reach + math.sin(angle) * length - radius * 0.2))
        plain["polygon"](glow, (130, 230, 255, 70), points)
    for i in range(10):  # sparks drifting upward
        rise = (t * 0.7 + i * 0.137) % 1
        spot = (reach + math.sin(i * 2.4 + t) * radius * 0.9, reach + radius * (0.8 - rise * 2))
        plain["circle"](glow, (220, 250, 255, int(230 * (1 - rise))), spot, max(1, radius / 16))
    fade = pygame.Surface(glow.get_size(), pygame.SRCALPHA)  # thin out below the middle
    for row in range(reach * 2):
        keep = 255 if row <= reach else max(0, int(255 * (1 - (row - reach) / (radius * 0.6))))
        plain["rect"](fade, (255, 255, 255, keep), (0, row, reach * 2, 1))
    glow.blit(fade, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(glow, (x - reach, y - reach))


shield_strip = []
SHIELD_DEPTH = HEIGHT * 5 // 100  # the shield covers the top 5% of the glass


def draw_cockpit_aura():
    """A thin band of energy outside the glass, along the top edge."""
    t = pygame.time.get_ticks() / 1000

    def edge(x):  # a gentle curve, deepest in the middle
        return SHIELD_DEPTH - 10 * ((x - WIDTH / 2) / (WIDTH / 2)) ** 2

    if not shield_strip:
        art = pygame.Surface((WIDTH, SHIELD_DEPTH + 2), pygame.SRCALPHA)
        for x in range(WIDTH):
            for y in range(int(edge(x))):  # brightest at the lower edge
                art.set_at((x, y), (90, 210, 255, int(60 + 140 * (y / edge(x)) ** 2)))
            art.set_at((x, int(edge(x))), (215, 250, 255, 240))
            art.set_at((x, int(edge(x)) - 1), (215, 250, 255, 240))
        shield_strip.append(art)
    shield_strip[0].set_alpha(int(205 + 50 * math.sin(t * 5)))
    screen.blit(shield_strip[0], (0, 0))
    for i in range(14):  # glints running along the strip
        x = (i * 47 + t * 60) % WIDTH
        y = edge(x) * (0.35 + 0.35 * ((i * 0.31) % 1))
        plain["polygon"](screen, (225, 252, 255), [(x - 2, y), (x, y - 6), (x + 2, y), (x, y + 6)])


def corner_line(text, y):
    """A smaller message in the top left; the status box has the right."""
    label = ToonFont(None, 28).render(text, True, (255, 255, 255))
    screen.blit(label, label.get_rect(topleft=(10, y)))


def button_prompt(key, after, center, color=(255, 255, 255), use=None):
    """"Press ... to shop", with a picture of the button."""
    draw_words(f"Press {tok(key)} {after}", center, color, use)


def tok(key, hangar=False):
    """A button picture to put inside a sentence: draw_words() turns it into the drawing."""
    name = key_name(key, hangar)
    return f"[[{'pad' if pad_in_use() else 'key'}:{name.replace('Button ', '') if pad_in_use() else name}]]"


def arrow_tok(way):
    """An arrow for moving through menus: the D-pad on a controller, else the arrow key."""
    return f"[[pad:D-pad {way.lower()}]]" if pad_in_use() else tok(way.upper())


def draw_words(text, center=None, color=(255, 255, 255), use=None, left=None, size=None):
    """A line of words with button pictures in it. left=(x, middle y) lines it up on the left."""
    use = use or font
    size = size or max(28, use.get_height() + 6)
    parts = []  # (picture, is it a button)
    for i, chunk in enumerate(text.replace("]]", "[[").split("[[")):
        if i % 2:
            badge = pygame.Surface((170, size), pygame.SRCALPHA)
            draw_badge(badge, chunk, size)
            parts.append((badge.subsurface(badge.get_bounding_rect()), True))
        elif chunk.strip():
            parts.append((use.render(chunk.strip(), True, color), False))
    gaps = [3 if one[1] and two[1] else 7 for one, two in zip(parts, parts[1:])] + [0]
    x, y = left if left else (center[0] - (sum(q.get_width() for q, _ in parts) + sum(gaps)) // 2, center[1])
    for (picture, button), gap in zip(parts, gaps):
        box = screen.blit(picture, picture.get_rect(midleft=(x, y)))
        if button:
            screen.text_boxes.append(box)  # keep the button crisp, like the words
        x = box.right + gap


def message_line(text, y):
    draw_words(text, (WIDTH // 2, y))


def landing_cutscene(planet, ground):
    """Land, open the hatch, step out. Returns False if the window is closed."""
    for t in range(210):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                return True
        space_backdrop((12, 10, 30))
        for star in stars:
            draw_star(star[0], star[1] * 0.75, star[2])
        for x in range(0, WIDTH, 48):
            screen.blit(block(ground, 16, 12, x, crust=shade_of(ground, 1.6)), (x, 547))
            for y in range(583, HEIGHT, 36):
                screen.blit(block(shade_of(ground, 0.75), 16, 12, x + y), (x, y))
        height = min(490, 80 + t * 4)
        draw_ship(WIDTH // 2, height)
        if t > 130:
            draw_explorer(WIDTH // 2 + min(90, t - 130), 535, (1, 0))
        message_line(f"Landing on {planet}..." if t < 105 else f"Welcome to {planet}", 120)
        button_prompt("ENTER", "to skip", (WIDTH // 2, HEIGHT - 30))
        pygame.display.flip()
        clock.tick(60)
    return True


CAVE_LENGTH = 3180  # how long the side-scrolling cavern is
BOSS_ROOM = 780     # how wide the boss room at the end is
WARDEN_HEALTH = 14  # how much the cavern boss can take
WARDEN_DAMAGE = 2  # what one of your shots takes off it


# ---- Explorer abilities (on foot) ----
# Z = your character's special, X = dash, C = heal
SPECIALS = ["Star burst", "Stone guard", "Time freeze", "Chain zap"]  # same order as PILOTS


# ---- Fifteen more characters: (name, hearts, speed, fire gap, color), special, skin, picture ----
MORE_PILOTS = [
    (("Vex the Thief", 3, 6, 12, (120, 90, 170)), 2, (236, 180, 136), [
        ".....mmmm.....", "....mllmmm....", "...mmmmmmmm...", "...mssssssm...", "...dkkkkkkd...",
        "...dkwkkwkd...", "....sssss.....", ".....rrr......", "...mmrrrmm....", "..smmmrmmms...",
        "..smmmmmmms...", "....kkyykk....", "....dmmmmd....", ".............."]),
    (("Orla the Medic", 5, 4, 18, (232, 236, 250)), 1, (250, 214, 184), [
        "....wwwwww....", "...wwwrrwww...", "...wwrrrrww...", "...hhwrrwhh...", "...hssssssh...",
        "...hsksskhh...", "....sssss.....", "......s.......", "...mmmrmmm....", "..smmrrrmms...",
        "..smmmrmmms...", "....kkkkkk....", "....mmmmmm....", "...dmmmmmmd..."]),
    (("Dax the Gunner", 4, 3, 10, (110, 130, 70)), 0, (186, 128, 92), [
        "....dddddd....", "...dmmmmmmd...", "..dmmllmmmmd..", "..dkkkkkkkkd..", "...ssssssss...",
        "...ssksskss...", "...skkkkkks...", "....kkkkk.....", ".ggmmmmmmmgg..", ".gsmyyyyymsg..",
        "..smmmmmmms...", "....kggggk....", "....mmmmmm....", ".............."]),
    (("Mira the Pilot", 3, 5, 12, (255, 130, 60)), 3, (206, 148, 102), [
        "....mmmmmm....", "...mmwwwwmm...", "..mmvvvvvvmm..", "..hmvwvvvvmh..", "..hhsssssshh..",
        "..hhsksskshh..", "..h..ssss..h..", "......ss......", "....gmmmmg....", "...mmgmmgmm...",
        "...smmggmms...", "....kkkkkk....", "....mmddmm....", ".............."]),
    (("Tor the Miner", 5, 3, 18, (170, 110, 60)), 1, (236, 180, 136), [
        ".....yyyy.....", "....ywwyyy....", "...yywwyyyy...", "..yyyyyyyyyy..", "...ssssssss...",
        "...sskssks....", "...hhhhhhhh...", "..hhhhhhhhhh..", "..mhhhhhhhhm..", ".smmmhhhhmmms.",
        ".smmmmhhmmmms.", "...kkkyykkk...", "....ddmmdd....", ".............."]),
    (("Juno the Mage", 2, 4, 9, (150, 80, 220)), 2, (150, 98, 68), [
        "........m.....", "......mmm.....", ".....mmym.....", "....mmmmmm....", ".mmmmmmmmmmm..",
        "...hsssssh....", "...hsksskh....", "....sssss.....", "....mmymm.....", "...mmmymmm....",
        "..smmyyymms...", "...mmmymmm....", "..mmmmmmmmm...", "..ddddddddd..."]),
    (("Rook the Knight", 5, 3, 16, (170, 180, 205)), 1, (250, 214, 184), [
        "......rr......", ".....rrr......", "....mmmmmm....", "...mllllmmm...", "...mkkkkkkm...",
        "...mmmkkmmm...", "...dmmkkmmd...", "....dmmmmd....", ".llmmmrrmmmll.", ".lsmmrrrrmmsl.",
        "..smmmrrmmms..", "....ggyygg....", "....mmddmm....", ".............."]),
    (("Sable the Ninja", 2, 6, 10, (70, 70, 100)), 3, (236, 180, 136), [
        ".....mmmm.....", "....mmmmmm....", "...mmmmmmmm...", "...rrrrrrrrrr.", "...sskssksrr..",
        "...mmmmmmm.r..", "...dmmmmmd....", "....ddddd.....", "...gmmmmmm....", "..smgmmmmms...",
        "..smmgmmmms...", "....rrrrrr....", "....mmmmmm....", ".............."]),
    (("Quill the Scholar", 3, 4, 14, (60, 140, 130)), 0, (206, 148, 102), [
        ".....hhhh.....", "....hhhhhhh...", "...hhhhhhhhh..", "...hhsssssdh..", "...gggssggg...",
        "...gkgggkg....", "...sgggsggg...", ".....srrs.....", "...mmwwwmm....", "..mmmmwmmmm...",
        "..smyyymmms...", "...myyymmm....", "...mmmmmmm....", ".............."]),
    (("Fen the Diver", 4, 4, 16, (40, 150, 190)), 2, (250, 196, 150), [
        "....gggggg....", "...gmmmmmmg...", "..gmvvvvvvmg..", "..gvwwvvvvvg..", "..gvwvssvvvg..",
        "..gmvkvvkvmg..", "..gmmvvvvmmg..", "...ggggggg....", ".yyggmmmmgg...", ".yysmmggmms...",
        ".yysmmmmmms...", "....kkkkkk....", "....dmmmmd....", ".............."]),
    (("Ember the Smith", 4, 4, 14, (220, 80, 50)), 0, (104, 68, 50), [
        "...r..rr..r...", "...rrrrrrrr...", "..rrrrrrrrrr..", "..rrsssssrrr..", "...ssksssks...",
        "...ssssssss...", "....ssrrs.....", "......ss......", "...ssbbbbss...", "..sssbbbbsss..",
        "..ss.bggb.ss..", "....bbbbbb....", "....mmmmmm....", ".............."]),
    (("Kip the Cat", 3, 6, 14, (230, 150, 60)), 3, (255, 232, 204), [
        "..mm......mm..", "..mrm....mrm..", "..mmmmmmmmmm..", "..mmmmmmmmmm..", "..mkwmmmmkwm..",
        "..mkkmmmmkkm..", "..mmsssrssmm..", "...mmsssssm...", "....rryrr..m..", "...mmssmmm.m..",
        "...smsssmsm...", "....mssmmm....", "....mmmmmm....", ".............."]),
    (("Zed the Alien", 3, 4, 11, (190, 190, 220)), 2, (130, 220, 120), [
        "...y......y...", "...s......s...", "....ssssss....", "...ssssssss...", "..ssssssssss..",
        "..skkssssskk..", "..skwkssskwk..", "...sssssssss..", ".....ssss.....", "...mmmyymmm...",
        "..smmmmmmmms..", "....gggggg....", "....mmddmm....", ".............."]),
    (("Hollis the Captain", 4, 4, 13, (50, 70, 160)), 0, (150, 98, 68), [
        "....mmmmmm....", "...mmmyymmm...", "..mmmmmmmmmm..", "..kkkkkkkkkkk.", "...ssssssss...",
        "...sskssksh...", "...shhhhhhs...", "....hhhhh.....", ".yymmwwwmmyy..", ".ysmmmymmmsy..",
        "..smmmymmms...", "....kkyykk....", "....mmddmm....", ".............."]),
    (("Wren the Archer", 3, 5, 12, (80, 150, 70)), 3, (236, 180, 136), [
        "......m.......", ".....mmm....w.", "....mllmmm..g.", "...mmmmmmmm.g.", "...hsssssdh.g.",
        "...hsksskhh.g.", "...h.ssss.hbg.", "...hh.ss...b..", "...mmbmmmm.b..", "..smmmbmmms...",
        "..smmmmbmms...", "....kkkkbk....", "....dmmmmd....", ".............."]),
]

# twenty more, each put together from a head and a body
NEW_HEADS = {
    "visor": ["....gggggg....", "...gmmmmmmg...", "..gmmmmmmmmg..", "..kvvvvvvvvk..", "...vwwvvvvv...", "...ssssssss...", "....skkks....."],
    "straw": ["......yy......", "....yyyyyy....", "...yyrrrryy...", ".yyyyyyyyyyyy.", "...hsssssh....", "...sksssks....", "....sssss....."],
    "buns": ["..hh......hh..", ".hhhh....hhhh.", "..hhhhhhhhhh..", "...hhhhhhhh...", "...hsssssshh..", "...sskssksh...", "....ssrss....."],
    "goggles": ["....hhhhhh....", "...hhhhhhhh...", "..kkkkkkkkkk..", "..kwwkkkwwkk..", "...kkssssk....", "...sskssks....", "....sssss....."],
    "bald": [".....ssss.....", "....ssssss....", "...sswsssss...", "...ssssssss...", "...sskssks....", "...ssssssss...", "....sskks....."],
    "toque": ["...wwwwwwww...", "..wwwwwwwwww..", "...wwwwwwww...", "...gggggggg...", "...hsssssh....", "...sksssks....", "....ssrss....."],
    "eyepatch": [".....mmmm.....", "...mmmyymmm...", "..mmmmmmmmmm..", "...rrrrrrrr...", "...skkssssh...", "...skkssksh...", "....shhhs....."],
    "antlers": [".bb........bb.", "..b.b....b.b..", "...bbb..bbb...", "....hhhhhh....", "...hsssssshh..", "...sskssksh...", "....sssss....."],
    "jester": [".y..........y.", ".mm........rr.", "..mmm....rrr..", "...mmmmrrrr...", "...ssssssss...", "...skwsskws...", "....srrrs....."],
    "dome": ["....wwwwww....", "...wggggggw...", "..wgvvvvvvgw..", "..wgvwvvvvgw..", "..wgvsssssgw..", "..wgvksskvgw..", "...wggggggw..."],
}
NEW_BODIES = {
    "jacket": [".....rrr......", "...mmkwkmm....", "..mmmkwkmmm...", "..smmkwkmms...", "..smmmkmmms...", "....kkyykk....", "....dmmmmd...."],
    "overalls": ["......ss......", "...wwgwwgww...", "..wwwggggwww..", "..swggyyggws..", "..sgggggggs...", "....gggggg....", "....ggddgg...."],
    "robe": [".....yyy......", "...mmmymmm....", "..mmmmymmmm...", "..smmmymmms...", "..mmmyyymmm...", "..mmmmymmmm...", "..ddddddddd..."],
    "armor": [".....ggg......", "..gglllllgg...", "..gmmlllmmg...", "..smmrlrmms...", "..smmmrmmms...", "....gkggkg....", "....mmddmm...."],
    "apron": [".....rr.......", "...mmwwwmm....", "..mmwwwwwmm...", "..smwwkwwms...", "..smwwwwwms...", "....wwwwww....", "....mmddmm...."],
    "vest": ["......ss......", "...wmmsmmw....", "..wwmmsmmww...", "..swmmymmws...", "..smmmymmms...", "....bbyybb....", "....kkkkkk...."],
}
for name, hearts, speed, gap, color, special, skin, head, body in (
        ("Nyx the Hacker", 3, 5, 11, (90, 220, 170), 2, (236, 180, 136), "visor", "jacket"),
        ("Bram the Farmer", 5, 3, 17, (80, 110, 200), 1, (206, 148, 102), "straw", "overalls"),
        ("Lyra the Singer", 3, 5, 13, (230, 80, 170), 3, (150, 98, 68), "buns", "robe"),
        ("Oz the Tinker", 3, 4, 12, (180, 130, 60), 0, (250, 214, 184), "goggles", "apron"),
        ("Pax the Monk", 4, 5, 14, (230, 130, 40), 2, (186, 128, 92), "bald", "robe"),
        ("Cora the Chef", 4, 4, 14, (200, 60, 60), 1, (250, 196, 150), "toque", "apron"),
        ("Ivo the Pirate", 4, 4, 13, (150, 40, 50), 0, (206, 148, 102), "eyepatch", "vest"),
        ("Tess the Racer", 2, 6, 10, (240, 60, 60), 3, (236, 180, 136), "visor", "vest"),
        ("Moss the Druid", 4, 3, 13, (70, 140, 80), 2, (104, 68, 50), "antlers", "robe"),
        ("Finn the Jester", 2, 6, 11, (130, 80, 210), 3, (250, 214, 184), "jester", "jacket"),
        ("Noor the Explorer", 4, 4, 14, (220, 225, 240), 0, (186, 128, 92), "dome", "armor"),
        ("Gus the Fisher", 5, 3, 18, (230, 200, 60), 1, (250, 196, 150), "straw", "jacket"),
        ("Yuki the Frost", 3, 4, 11, (120, 200, 240), 2, (250, 214, 184), "buns", "armor"),
        ("Axel the Welder", 5, 3, 16, (110, 120, 140), 1, (150, 98, 68), "goggles", "overalls"),
        ("Sol the Drifter", 3, 5, 12, (170, 100, 50), 3, (206, 148, 102), "straw", "vest"),
        ("Bix the Droid", 4, 4, 12, (90, 170, 190), 0, (170, 185, 210), "dome", "jacket"),
        ("Kade the Hunter", 4, 5, 12, (100, 90, 60), 0, (104, 68, 50), "eyepatch", "armor"),
        ("Vera the Doctor", 4, 4, 15, (236, 240, 250), 1, (236, 180, 136), "toque", "jacket"),
        ("Rhea the Ranger", 3, 6, 13, (60, 130, 110), 3, (150, 98, 68), "antlers", "vest"),
        ("Zane the Drummer", 3, 5, 9, (60, 60, 90), 2, (186, 128, 92), "jester", "vest")):
    MORE_PILOTS.append(((name, hearts, speed, gap, color), special, skin,
                        NEW_HEADS[head] + NEW_BODIES[body] + [".............."]))
HERO_SPECIAL = [0, 1, 2, 3]  # which of the four special moves each character has
HERO_SKIN = [(250, 196, 150)] * 4
for stats, special, skin, art in MORE_PILOTS:
    PILOTS.append(stats)
    PIXEL_HEROES.append(art)
    HERO_SPECIAL.append(special)
    HERO_SKIN.append(skin)
    SPECIALS.append(SPECIALS[special])


def new_powers(hearts):
    return {"Z": 0, "X": 0, "C": 0, "guard": 0, "freeze": 0, "dash": 0, "flash": 0,
            "max": hearts, "revived": False}


def use_power(p, key, hearts, here, enemies, spot):
    """Use an ability if it is ready. spot(enemy) gives that enemy's (x, y). Returns your hearts."""
    skills, pilot = extra["skills"], HERO_SPECIAL[ship["pilot"]]
    if key == pygame.K_z and p["Z"] == 0:
        p["Z"] = int((420 if 20 in skills else 600) * (0.8 if 71 in skills else 1))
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
        p["X"] = int((60 if 22 in skills else 120) * (0.75 if 72 in skills else 1))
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
        draw_aura(x, y - 4, 34)
    if not SHOW_BUTTONS:
        return
    for row, (key, name) in enumerate((("Z", SPECIALS[ship["pilot"]]), ("X", "Dash"), ("C", "Heal"))):
        status = f"{p[key] // 60 + 1}s" if p[key] else "ready"
        glass_button((10, 112 + row * 29, 200, 27), f"{name}: {status}", (110, 100, 140) if p[key] else MINT,
                     icon=button_icon(key), size=21)
    if side_scrolling:
        jump = "key:JUMP" if touch_mode() and not pad_in_use() else "key:" + key_label(bound_key("Up")) if not pad_in_use() else button_icon("UP")
        glass_button((10, 112 + 3 * 29, 120, 30), "jump", AQUA, icon=jump, size=23)


# ---- Pixel-art scenery for the planets ----
scene_cache = {}


def block(color, wide, tall, seed, crust=None):
    """A chunky stone block, wide x tall in pixel-art squares, lit from the top left."""
    key = ("block", tuple(color), wide, tall, seed, crust and tuple(crust))
    if key not in scene_cache:
        dice = random.Random(seed)
        art = pygame.Surface((wide, tall))
        art.fill(color)
        for _ in range(wide * tall // 9):  # speckles and pits
            x, y, k = dice.randrange(wide), dice.randrange(tall), dice.choice((0.75, 0.86, 1.15))
            art.fill(shade_of(color, k), (x, y, dice.choice((1, 2)), 1))
        art.fill(shade_of(color, 1.3), (1, 1, wide - 2, 1))
        art.fill(shade_of(color, 1.18), (1, 1, 1, tall - 2))
        art.fill(shade_of(color, 0.65), (1, tall - 2, wide - 2, 1))
        art.fill(shade_of(color, 0.72), (wide - 2, 1, 1, tall - 2))
        pygame.draw.rect(art, INK, art.get_rect(), 1)
        if crust:  # a bright, uneven top layer you can stand on
            art.fill(crust, (0, 0, wide, 2))
            art.fill(shade_of(crust, 1.45), (0, 0, wide, 1))
            for x in range(1, wide - 1, 3):
                art.fill(crust, (x, 2, 1, dice.randrange(1, 3)))
            art.fill(INK, (0, 0, 1, tall))
        scene_cache[key] = pygame.transform.scale(art, (wide * PIXEL, tall * PIXEL))
    return scene_cache[key]


def spike(color, wide, tall, down):
    """A stepped pixel stalactite (down) or stalagmite."""
    key = ("spike", tuple(color), wide, tall, down)
    if key not in scene_cache:
        rows = []
        for row in range(tall):
            half = max(1, round(wide / 2 * (1 - row / tall)))
            left = wide // 2 - half
            line = ["."] * wide
            for x in range(left, min(wide, left + half * 2)):
                line[x] = "l" if x < left + half * 0.6 else "d" if x > left + half * 1.4 else "m"
            rows.append("".join(line))
        art = pixel_sprite(rows, {"m": color, "l": shade_of(color, 1.25), "d": shade_of(color, 0.65)})
        scene_cache[key] = art if down else pygame.transform.flip(art, False, True)
    return scene_cache[key]


GEM = ["...l...", "..llm..", "..llm..", ".llmmd.", ".llmmd.", "..lmd..", "..lmd..", "...d..."]


def crystal_prop(color):
    key = ("gem", tuple(color))
    if key not in scene_cache:
        scene_cache[key] = pixel_sprite(GEM, {"m": color, "l": shade_of(color, 1.6), "d": shade_of(color, 0.6)})
    return scene_cache[key]


CHEST = ["...kkkkkkkkkk...", "..kwwwwwwwwwwk..", ".kyyyyyyyyyyyyk.", ".kyooooooooooyk.", ".kkkkkkggkkkkkk.",
         ".kbbbbgwwgbbbbk.", ".kyooogkkgoooyk.", ".kyoooooooooyyk.", ".kyoooooooooyyk.", ".kkkkkkkkkkkkkk."]
OPEN_CHEST = ["..kyyyyyyyyyyk..", "..kooooooooook..", "..kkkkkkkkkkkk..", "................", ".kkkkkkkkkkkkkk.",
              ".kwywywwywywywk.", ".kyooooooooooyk.", ".kyoooooooooyyk.", ".kyoooooooooyyk.", ".kkkkkkkkkkkkkk."]


def draw_chest(rect, opened=False):
    key = ("chest", opened)
    if key not in scene_cache:
        scene_cache[key] = pixel_sprite(OPEN_CHEST if opened else CHEST, {
            "k": (52, 36, 70), "y": (240, 178, 50), "o": (160, 88, 48), "b": (105, 58, 42),
            "w": (255, 236, 150), "g": (185, 190, 205)})
    art = scene_cache[key]
    screen.blit(art, art.get_rect(midbottom=(rect.centerx, rect.bottom + 3)))


def boulder(color):
    """A rock that fills a 60 x 45 space."""
    key = ("boulder", tuple(color))
    if key not in scene_cache:
        dice = random.Random(7)
        rows = []
        for y in range(13):
            line = ""
            for x in range(18):
                inside = ((x - 8.5) / 9) ** 2 + ((y - 7) / 7) ** 2 <= 1.08 + dice.random() * 0.08
                light = (x - 8.5) / 9 + (y - 7) / 7 + dice.random() * 0.35
                line += "." if not inside else "l" if light < -0.6 else "d" if light > 0.55 else "m"
            rows.append(line)
        art = pixel_sprite(rows, {"m": color, "l": shade_of(color, 1.35), "d": shade_of(color, 0.62)})
        scene_cache[key] = art
    return scene_cache[key]


def surface_ground(color):
    """The whole top-down floor, drawn once per planet."""
    key = ("ground", tuple(color))
    if key not in scene_cache:
        dice = random.Random(sum(color))
        art = pygame.Surface((WIDTH // PIXEL, HEIGHT // PIXEL + 1))
        art.fill(color)
        wide, tall = art.get_size()
        for _ in range(520):  # soil patches
            art.fill(shade_of(color, dice.choice((0.9, 0.94, 1.07))),
                     (dice.randrange(wide), dice.randrange(tall), dice.randrange(2, 8), dice.randrange(1, 4)))
        for _ in range(16):  # craters
            x, y, r = dice.randrange(wide), dice.randrange(tall), dice.randrange(4, 10)
            plain["ellipse"](art, shade_of(color, 1.28), (x - r, y - r * 0.6, r * 2, r * 1.2))
            plain["ellipse"](art, shade_of(color, 0.6), (x - r + 1, y - r * 0.6 + 1, r * 2 - 2, r * 1.2 - 2))
            plain["ellipse"](art, shade_of(color, 0.76), (x - r + 2, y - r * 0.6 + 3, r * 2 - 4, r * 1.2 - 5))
        for _ in range(130):  # pebbles
            x, y = dice.randrange(wide), dice.randrange(tall)
            art.fill(INK, (x, y + 1, 3, 2))
            art.fill(shade_of(color, 1.35), (x, y, 3, 2))
        art = pygame.transform.scale(art, (wide * PIXEL, tall * PIXEL))
        cliff = shade_of(color, 0.62)
        for y in range(0, HEIGHT, 48):  # cliff walls down both sides
            art.blit(block(cliff, 5, 16, y), (-3, y))
            art.blit(block(cliff, 5, 16, y + 1), (WIDTH - 12, y))
        pad = (90, 96, 120)  # your landing pad
        for i in range(3):
            art.blit(block(pad, 12, 8, i, crust=(255, 205, 70)), (WIDTH // 2 - 54 + i * 36, 662))
        scene_cache[key] = art
    return scene_cache[key]


def cave_sky(color):
    """Bands of color behind the cave, darker toward the top."""
    key = ("sky", tuple(color))
    if key not in scene_cache:
        art = pygame.Surface((WIDTH, HEIGHT))
        for i in range(14):
            mix = 0.07 + i * 0.022
            art.fill([int(INK[c] * (1 - mix) + color[c] * mix) for c in range(3)], (0, i * 51, WIDTH, 51))
        scene_cache[key] = art
    return scene_cache[key]


def draw_cave(cam, floor, color, rock, pits, ledges):
    screen.blit(cave_sky(color), (0, 0))
    far = shade_of(rock, 0.45)
    for i in range(40):  # far spires drift slowly, which gives depth
        x = i * 130 - cam // 4
        if -90 < x < WIDTH:
            art = spike(far, 22, 40 + (i * 37) % 55, False)
            screen.blit(art, art.get_rect(midbottom=(x + 30, floor)))
    mid = shade_of(rock, 0.6)
    for i in range(20):  # nearer brick pillars with glowing crystals
        x = i * 290 - cam // 2
        if -70 < x < WIDTH:
            height = 150 + (i * 83) % 210
            for y in range(floor - 36, floor - height, -36):
                screen.blit(block(mid, 18, 12, i + y), (x, y))
            gem = crystal_prop(shade_of(color, 1.15) if i % 2 else (90, 225, 255))
            screen.blit(gem, gem.get_rect(midbottom=(x + 27, floor - height + 40)))
    for i in range(0, CAVE_LENGTH, 48):  # ceiling
        x = i - cam
        if -60 < x < WIDTH:
            art = spike(rock, 16, 10 + (i // 48 * 7) % 17, True)
            screen.blit(art, (x, 12))
            screen.blit(block(rock, 16, 8, i), (x, 0))
    for i in range(0, CAVE_LENGTH + 48, 48):  # ground
        x = i - cam
        if -48 < x < WIDTH:
            screen.blit(block(rock, 16, 10, i, crust=color), (x, floor))
            screen.blit(block(shade_of(rock, 0.75), 16, 10, i + 3), (x, floor + 30))
    for pit in pits:
        hole = pit.move(-cam, 0)
        plain["rect"](screen, (12, 4, 22), hole)
        for i in range(4):  # a warm glow far below
            plain["rect"](screen, (45 + i * 40, 8 + i * 14, 30), (hole.x, HEIGHT - 32 + i * 8, hole.width, 8))
        for side in (hole.left - 3, hole.right):
            plain["rect"](screen, INK, (side, floor, 3, HEIGHT - floor))
    for ledge in ledges:
        x = ledge.left - cam
        if -ledge.width < x < WIDTH:
            screen.set_clip((x, ledge.top, ledge.width, 24))
            for i in range(0, ledge.width, 45):
                screen.blit(block(shade_of(rock, 1.15), 15, 8, ledge.left + i, crust=color), (x + i, ledge.top))
            screen.set_clip(None)
            plain["rect"](screen, INK, (x, ledge.top, ledge.width, 24), 3)


WARDEN = [  # the cavern boss, facing right
    ".....c.......c.......c..........", "....ccc.....ccc.....ccc.........", "....ccc.....ccc.....ccc.........",
    "...ccccc...ccccc...ccccc........", "......mmmmmmmmmmmmmm............", "....mmlllllllllmmmmmmm..........",
    "...mlllmmmmmmmmmmmmmmmm..nnnn...", "..mllmmmmmkmmmmmkmmmmmm.nnnnnnn.", "..mlmmmmmmkmmmmmkmmmmmmnnwwnnwwn",
    "..mmmmmmmmkmmmmmkmmmmmmnnwknnwkn", "..dmmmmmmmkmmmmmkmmmmmmnnnnnnnnn", "..ddmmmmmmkmmmmmkmmmmmdnnnnnnnn.",
    "...dddddddddddddddddddd..kwkwk..", "....dddddddddddddddddd..........", "....gg...gg......gg...gg........",
    "...gg...gg........gg...gg.......", "..ggg..ggg........ggg..ggg......",
]


def draw_warden(x, feet, facing, color, hurt):
    """The cavern boss: a huge armoured crystal beetle."""
    key = ("warden", tuple(color), facing < 0, bool(hurt))
    if key not in scene_cache:
        shell = (150, 70, 170)
        colors = {"c": color, "m": shell, "l": shade_of(shell, 1.4), "d": shade_of(shell, 0.62), "n": (112, 54, 138),
                  "k": (52, 36, 70), "w": (255, 255, 255), "g": (200, 170, 225)}
        if hurt:
            colors = {letter: (255, 255, 255) for letter in colors}
        scene_cache[key] = pygame.transform.flip(pixel_sprite(WARDEN, colors), facing < 0, False)
    art = scene_cache[key]
    screen.blit(art, art.get_rect(midbottom=(x, feet + 4)))


def pixel_shot(x, y, color, size=10):
    """A square pixel bullet with a white centre."""
    plain["rect"](screen, INK, (x - size // 2 - 2, y - size // 2 - 2, size + 4, size + 4))
    plain["rect"](screen, color, (x - size // 2, y - size // 2, size, size))
    plain["rect"](screen, (255, 255, 255), (x - size // 4, y - size // 4, size // 2, size // 2))


# Each gun seen from the side, pointing right. K dark metal, M metal, H highlight, W wood, G glow, R red, O olive
HAND_GUNS = [
    ["MMMMG", "KK..."],                                  # blaster
    ["HHHH", "KW.."],                                    # pistol
    [".HHH..", "KMMMMK", ".WK..."],                      # SMG
    ["...K.....", "WMMMMMKKK", "W.W.KW..."],             # assault rifle
    ["..G.....", "MMMMMMKK", "K.WK...."],                # burst rifle
    ["WKMMMMMMM", "W.K.WWKK."],                          # shotgun
    ["...KGK.....", "WWMMMMKKKKK", "W..K......."],       # sniper rifle
    ["..HH......", "KMMMMKKKKK", "KMMMMKKKKK", ".W.OO.K..."],  # machine gun
    ["...K....R.", "KOOOOOOORR", "...W.W...."],          # rocket launcher
]
GUN_PAINT = {"K": (62, 66, 88), "M": (128, 136, 162), "H": (200, 208, 230), "W": (156, 98, 58),
             "G": (90, 225, 255), "R": (240, 70, 90), "O": (110, 138, 70)}
hand_gun_cache = {}


def pixel_gun(x, y, facing, kind, flash=0):
    """The gun the character holds, pointing the way they face. It kicks back and flashes when fired."""
    dx, dy = facing
    key = (kind, dx, dy)
    if key not in hand_gun_cache:
        art = pixel_sprite(HAND_GUNS[kind], GUN_PAINT)
        if dx < 0:
            art = pygame.transform.flip(art, True, False)
        elif dy:
            art = pygame.transform.rotate(art, -90 if dy > 0 else 90)
        hand_gun_cache[key] = art
    art = hand_gun_cache[key]
    long = max(art.get_size())
    kick = flash + (3 if flash and kind in (5, 6, 8) else 0)  # the big guns kick harder
    hold = 3 + long // 2 - kick
    screen.blit(art, art.get_rect(center=(x + dx * hold, y + dy * hold)))
    if flash and kind:
        tip = hold + long // 2 + 2
        pixel_burst(x + dx * tip, y + dy * tip, 2 + flash * (2 if kind in (5, 6, 8) else 1), (255, 190, 80))


def run_caverns(planet, color, hearts, speed, fire_gap, dark=False):
    """Side-scroller: run right, jump and shoot. Returns the prize, or None if closed."""
    rock = tuple(c // 2 for c in color)
    floor = 640
    pits = [pygame.Rect(left, floor, 90, 60) for left in (640, 1340, 2170)]
    ledges = [pygame.Rect(x, y, 170, 16) for x, y in (
        (330, 540), (790, 540), (980, 440), (1180, 350), (1520, 530),
        (1750, 430), (1960, 340), (2340, 540), (2530, 450))]
    # each crawler is [x, height of its feet, left end, right end, direction]
    crawlers = [[(left + right) // 2, top, left, right, random.choice([-1, 1])] for top, left, right in
                [(floor, 400, 600), (floor, 780, 1150), (440, 980, 1150), (floor, 1480, 1900),
                 (340, 1960, 2130), (floor, 2320, 2600), (floor, 2650, 2850)]]
    if dark:  # the dark hole's version: more crawlers
        crawlers += [[(left + right) // 2 + 40, top, left, right, random.choice([-1, 1])] for top, left, right in
                     [(floor, 780, 1150), (floor, 1480, 1900), (540, 2340, 2510), (floor, 2320, 2600)]]
    warden_full = WARDEN_HEALTH * 8 // 5 if dark else WARDEN_HEALTH
    chest = pygame.Rect(CAVE_LENGTH - 110, floor - 36, 50, 36)
    parked_x = 60
    arena = CAVE_LENGTH - BOSS_ROOM  # where the boss room starts
    boss = {"x": CAVE_LENGTH - 120.0, "feet": float(floor), "fall": 0.0, "facing": -1,
            "health": warden_full, "hurt": 0}
    orbs, fighting, t = [], False, 0  # orbs are the boss's shots: [x, y, x speed, y speed]
    x, feet, fall, facing, grounded = 140, floor, 0.0, 1, True
    grace = 0  # you can still jump for a moment after running off an edge
    safe_x, safe, left_ship = x, 60, False
    powers = new_powers(hearts)

    def spot(c):
        return (c[0], c[1] - 11)

    weapon, bullets = Firearm("hand"), []
    while True:
        play_music("cave")
        pulled = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                w_key = getattr(event, "pressed", None) == bound_key("Up")  # W, but not the Up arrow or D-pad
                if (event.key == JUMP or (event.key == pygame.K_UP and w_key)) and (grounded or grace):
                    fall, grace = -12.0, 0
                if event.key == pygame.K_SPACE:
                    pulled = True
                if event.key == pygame.K_r:
                    weapon.reload()
                before = powers["Z"]
                hearts = use_power(powers, event.key, hearts, (x, feet - 18), crawlers, spot)
                if fighting and powers["Z"] > before:  # your special also hurts the boss
                    boss["health"] -= 4 * (WARDEN_DAMAGE + (41 in extra["skills"]) + (70 in extra["skills"]))

        keys = steer(pygame.key.get_pressed(),
                     x - int(max(arena if fighting else 0, min(CAVE_LENGTH - WIDTH, x - WIDTH // 2))))
        step = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
        if step:
            facing = step
            x = max(20, min(CAVE_LENGTH - 20, x + step * speed))
        if powers["dash"]:
            x = max(20, min(CAVE_LENGTH - 20, x + facing * 12))

        if fighting:
            x = max(arena + 20, x)  # the door shuts behind you
        elif x > arena + 90 and boss["health"] > 0:
            fighting = True
            crawlers[:] = [c for c in crawlers if c[0] < arena]
            sfx("hurt")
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
        grace = 10 if grounded else max(0, grace - 1)
        if grounded and feet == floor and not any(pit.left - 40 < x < pit.right + 40 for pit in pits):
            safe_x = x  # where you come back after a fall
        if feet > HEIGHT + 40:
            hearts, safe = hearts - 1, 75
            x, feet, fall = safe_x, floor, 0.0
            sfx("hurt")

        safe = max(0, safe - 1)
        jump_line[0] = feet - 70
        if mouse_mode and (pulled or keys[pygame.K_SPACE]):  # turn toward the cursor to shoot
            facing = 1 if cursor[0] + int(max(arena if fighting else 0, min(CAVE_LENGTH - WIDTH, x - WIDTH // 2))) > x else -1
        bullets += weapon.step(pulled, keys[pygame.K_SPACE], x + facing * 24, feet - 18,
                               0 if facing > 0 else math.pi, fire_gap / 14)
        fly(bullets, weapon.booms)
        for hit in shot_down(bullets, weapon.booms, crawlers, lambda c: (c[0], c[1] - 11), 24):
            crawlers.remove(hit)
            sfx("boom")
        for c in crawlers:
            c[0] += c[4] * (0 if powers["freeze"] else 2.2 if dark else 1.2)
            if not c[2] + 15 < c[0] < c[3] - 15:
                c[4] *= -1
            if safe == 0 and not powers["freeze"] and math.hypot(c[0] - x, (c[1] - 11) - (feet - 18)) < 26:
                hearts, safe = hearts - 1, 75
                sfx("hurt")

        hearts, safe = tick_powers(powers, hearts, safe, (x, feet - 18), crawlers, spot)
        t += 1
        if fighting:
            boss["hurt"] = max(0, boss["hurt"] - 1)
            damage = shot_boss(bullets, weapon.booms, lambda b: abs(b["x"] - boss["x"]) < 50
                               and boss["feet"] - 95 < b["y"] < boss["feet"])
            if damage:
                boss["health"] -= (WARDEN_DAMAGE + (41 in extra["skills"]) + (70 in extra["skills"])) * damage
                boss["hurt"] = 5
                sfx("boom")
            if not powers["freeze"]:
                boss["facing"] = 1 if x > boss["x"] else -1
                boss["x"] = max(arena + 60, min(CAVE_LENGTH - 60, boss["x"] + boss["facing"] * 1.5))
                if t % 150 == 0 and boss["feet"] == floor:
                    boss["fall"] = -13.0  # leap
                boss["fall"] += 0.6
                boss["feet"] = min(floor, boss["feet"] + boss["fall"])
                if t % (50 if dark else 80) == 0:  # spit an orb at you
                    start = (boss["x"] + boss["facing"] * 50, boss["feet"] - 40)
                    dist = math.hypot(x - start[0], feet - 18 - start[1]) or 1
                    orbs.append([start[0], start[1], (x - start[0]) / dist * 4.5, (feet - 18 - start[1]) / dist * 4.5])
                if safe == 0 and abs(x - boss["x"]) < 52 and abs(feet - boss["feet"]) < 55:
                    hearts, safe = hearts - 1, 75
                    sfx("hurt")
            for orb in orbs[:]:
                orb[0] += orb[2]
                orb[1] += orb[3]
                if safe == 0 and math.hypot(orb[0] - x, orb[1] - (feet - 18)) < 20:
                    orbs.remove(orb)
                    hearts, safe = hearts - 1, 75
                    sfx("hurt")
                elif not (arena < orb[0] < CAVE_LENGTH and 0 < orb[1] < HEIGHT):
                    orbs.remove(orb)
            if boss["health"] <= 0:
                fighting, boss["health"] = False, 0
                orbs.clear()
                sfx("power")
        if boss["health"] <= 0 and chest.colliderect((x - 14, feet - 36, 28, 36)):  # you beat it
            sfx("power")
            return 2 if 18 in extra["skills"] and not dark else 1
        if x > parked_x + 80:
            left_ship = True
        if hearts <= 0 and dark:  # dying in a dark hole ends the whole run
            view = int(max(arena if fighting else 0, min(CAVE_LENGTH - WIDTH, x - WIDTH // 2)))
            return -1 if explode(int(x - view), int(feet - 18)) else None
        if hearts <= 0 and extra["lives"]:  # spend an extra life and carry on
            extra["lives"] -= 1
            hearts, safe = powers["max"], 150
            sfx("power")
        at_ship = left_ship and abs(x - parked_x) < 35 and feet == floor
        if hearts <= 0 or (at_ship and boss["health"] <= 0):  # no takeoff until the boss is beaten
            return 0

        # the camera follows you, and stays inside the boss room once the door has shut
        cam = int(max(arena if fighting else 0, min(CAVE_LENGTH - WIDTH, x - WIDTH // 2)))
        draw_cave(cam, floor, color, rock, pits, ledges)
        if boss["health"] <= 0:
            draw_chest(chest.move(-cam, 0))
        else:
            draw_warden(int(boss["x"] - cam), int(boss["feet"]), boss["facing"], color, boss["hurt"])
        for ox, oy, _, _ in orbs:
            pixel_shot(ox - cam, oy, (255, 90, 160), 14)
        draw_ship(parked_x - cam, floor - 28)
        for cx, top, _, _, _ in crawlers:
            draw_bug(cx - cam, top - 11)
        for shot in bullets:
            pixel_shot(shot["x"] - cam, shot["y"], (90, 225, 255), 7)
        draw_booms(weapon.booms, cam)
        for hx, hy, left in impacts:
            draw_impact(hx - cam, hy, left)
        if weapon.flash == 4:
            muzzle(ship["hand"], int(x - cam) + facing * 34, feet - 14, facing, 0)
        for shot in bullets:
            if shot["blast"]:
                smoke_trail(shot["x"] - cam, shot["y"])
        draw_effects()
        kick[0] = 0  # the view stays steady on foot
        message_line(weapon.status(), HEIGHT - 58)
        if safe % 10 < 5:
            sx = int(x - cam)
            draw_explorer(sx, int(feet - 18), (facing, 0))
            pixel_gun(sx, feet - 14, (facing, 0), ship["hand"], weapon.flash)
        draw_status(hearts, True)
        draw_powers(powers, int(x - cam), int(feet - 18))
        if at_ship and boss["health"] > 0:
            message_line("Ship locked: beat the boss first!", HEIGHT // 3)
        corner_line("Beat the Cave Warden!" if fighting else
                    "Open the chest!" if boss["health"] <= 0 else "Head right to the boss", 52)
        if fighting:
            pygame.draw.rect(screen, (80, 30, 30), (60, 130, 300, 12))
            pygame.draw.rect(screen, (255, 70, 90), (60, 130, 300 * boss["health"] / warden_full, 12))
        pygame.draw.rect(screen, (80, 80, 110), (60, 105, 300, 6))  # progress bar
        pygame.draw.circle(screen, (255, 230, 80), (60 + int(300 * x / CAVE_LENGTH), 108), 7)
        message_line(f"{planet} Caverns", HEIGHT - 30)
        pygame.display.flip()
        clock.tick(60)


# ---- Ship explosion ----
def explode(x, y):
    """Blow the ship apart at (x, y). Returns False if the window is closed."""
    backdrop, lettering = screen.copy(), list(shown_words)
    color = COLORS[ship["color"]][1]
    sparks = []  # each is [x, y, x speed, y speed, size, color]
    for i in range(140):
        angle, pace = random.uniform(0, math.tau), random.uniform(1, 11)
        sparks.append([x, y, math.cos(angle) * pace, math.sin(angle) * pace, random.uniform(3, 9),
                       random.choice([(255, 240, 170), (255, 150, 40), (255, 70, 40), color])])
    sfx("boom")
    sfx("hurt")
    for t in range(80):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
        shake = max(0, 30 - t) // 3 if settings["shake"] else 0
        screen.fill((0, 0, 0))
        screen.blit(backdrop, (random.randint(-shake, shake), random.randint(-shake, shake)))
        screen.text_boxes.extend(lettering)
        if t < 30:  # shockwave ring of blocks
            for i in range(36):
                angle = i * math.tau / 36
                reach, big = 10 + t * 11, max(3, 12 - t // 3)
                screen.fill((255, 220, 150), (x + math.cos(angle) * reach - big // 2,
                                              y + math.sin(angle) * reach - big // 2, big, big))
        if t < 18:  # fireball
            pixel_burst(x, y, 24 + t * 6, (255, 130, 40))
        for spark in sparks:
            spark[0] += spark[2]
            spark[1] += spark[3]
            spark[2] *= 0.96
            spark[3] *= 0.96
            spark[4] *= 0.96
            if spark[4] > 0.6:
                side = max(1, round(spark[4] * 2 / PIXEL)) * PIXEL
                screen.fill(spark[5], (spark[0] // 3 * 3, spark[1] // 3 * 3, side, side))
        pygame.display.flip()
        clock.tick(60)
    screen.blit(backdrop, (0, 0))
    return True


# ---- Free-flight survival ----
SURVIVAL_ENEMIES = 12  # at level 1
SURVIVAL_MORE = 4      # extra enemies for every level after that
SURVIVAL_SPEED = 6.5  # top speed
SURVIVAL_GRIP = 0.35  # 0 to 1: higher turns and stops faster
SURVIVAL_BOLTS = 10   # shots in each ring around the ship
SURVIVAL_RELOAD = 18  # frames between rings (60 = 1 second)


def run_survival(name, level):
    """Fly anywhere and destroy every enemy. Returns lives won, or None if the window is closed."""
    fingers.clear()
    waiting = min(80, SURVIVAL_ENEMIES + SURVIVAL_MORE * (level - 1))  # enemies still to arrive
    pos = pygame.math.Vector2(WIDTH / 2, HEIGHT / 2)
    speed = pygame.math.Vector2(0, 0)
    aim = pygame.math.Vector2(0, -1)
    hearts, reload, safe = 3, 0, 120
    bolts, hunters = [], []  # bolts: [position, velocity]; hunters: position
    for t in range(10**9):
        play_music("survival")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None

        keys = steer(pygame.key.get_pressed(), pos.x, pos.y)
        push = pygame.math.Vector2(keys[pygame.K_RIGHT] - keys[pygame.K_LEFT],
                                   keys[pygame.K_DOWN] - keys[pygame.K_UP])
        if push:
            aim = push.normalize()
        target = aim * SURVIVAL_SPEED if push else pygame.math.Vector2(0, 0)
        speed += (target - speed) * SURVIVAL_GRIP
        pos += speed
        pos.x = max(20, min(WIDTH - 20, pos.x))
        pos.y = max(20, min(HEIGHT - 20, pos.y))

        reload, safe = max(0, reload - 1), max(0, safe - 1)
        if keys[pygame.K_SPACE] and reload == 0:  # hold Space to keep firing
            for i in range(SURVIVAL_BOLTS):  # a ring of shots, evenly spaced
                way = aim.rotate(i * 360 / SURVIVAL_BOLTS)
                bolts.append([pos + way * 30, way * 12])
            reload = SURVIVAL_RELOAD
            sfx("gun")
        if waiting and t > 60 and t % max(18, 55 - level * 3) == 0:  # they arrive faster on later levels
            waiting -= 1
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
                got_hit()
        if hearts <= 0:  # three hits in the void ends the whole run
            pygame.draw.circle(screen, (10, 8, 28), pos, 36)  # the ship is gone
            return -1 if explode(int(pos.x), int(pos.y)) else None

        space_backdrop((10, 8, 28))
        for star in stars:  # the stars slide as you fly, so it feels like moving
            star[0] = (star[0] - speed.x * star[2] * 0.3) % WIDTH
            star[1] = (star[1] - speed.y * star[2] * 0.3) % HEIGHT
            draw_star(star[0], star[1], star[2])
        for hunter in hunters:
            draw_glitch_bot(int(hunter.x), int(hunter.y))
        for bolt in bolts:
            draw_orb(bolt[0].x, bolt[0].y, 6, (255, 60, 110))
        if safe % 10 < 5:  # your ship, turned to face the way you are steering
            turn = math.degrees(math.atan2(aim.x, -aim.y))
            turned = pygame.transform.rotate(ship_sprite(COLORS[ship["color"]][1]), -round(turn / 15) * 15)
            screen.blit(turned, turned.get_rect(center=pos))
        draw_status(hearts, False)
        message_line(f"Enemies: {waiting + len(hunters)}", 40)
        message_line(f"{name} Galaxy", HEIGHT - 30)
        if t < 180:
            message_line(move_hint(), HEIGHT // 3)
        pygame.display.flip()
        clock.tick(60)
        if not waiting and not hunters:
            sfx("power")
            return 1


# ---- Crystal Swarm: a marching fleet every few levels ----


def draw_crystal(x, y, row, frame):
    """Each row is a different crystal creature that hops as it marches."""
    color = [(255, 110, 190), (170, 130, 255), (90, 220, 255), (120, 240, 160)][row % 4]
    put(cached(("alien", row % 4), lambda: pixel_sprite(ALIENS[row % 4], tones(color))), x, y - frame * 3)


BLAST_REACH = 76  # how far an exploding alien takes its neighbors with it


def draw_blast(x, y, age):
    """A blocky fireball that grows and fades."""
    reach = BLAST_REACH * min(1, (age + 4) / 16)
    for i in range(16):
        angle = i * math.tau / 16 + i % 3 * 0.2
        for k, color, size in ((1.0, (255, 80, 60), 10), (0.66, (255, 160, 40), 12), (0.33, (255, 240, 150), 14)):
            size = max(3, int(size * (1 - age / 24)))
            plain["rect"](screen, color, (x + math.cos(angle) * reach * k - size // 2,
                                          y + math.sin(angle) * reach * k - size // 2, size, size))


def run_fleet(level):
    """Returns lives won, or None if the window is closed."""
    if not hyperspace("Crystal Swarm"):
        return None
    aliens = [[75 + col * 56, 110 + row * 46, row] for row in range(4) for col in range(8)]
    total = len(aliens)
    shields = [pygame.Rect(left + c * 12, 540 + r * 12, 11, 11)
               for left in (80, 260, 440) for r in range(3) for c in range(7)]
    x, hearts, safe, reload, march, frame = WIDTH / 2, 3, 60, 0, 1, 0
    mine, theirs = [], []  # shots, each [x, y]
    blasts = []  # explosions: [x, y, age]
    for t in range(10**9):
        play_music("battle")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
        keys = steer(pygame.key.get_pressed(), x)
        x = max(30, min(WIDTH - 30, x + (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * 6))
        reload, safe = max(0, reload - 1), max(0, safe - 1)
        if t > 90 and keys[pygame.K_SPACE] and reload == 0:
            mine.append([x, HEIGHT - 80])
            reload = 18
            sfx("gun")

        if t > 90:  # a short pause so you can read the title
            # the fleet speeds up as it gets smaller, and on later levels
            pace = 0.35 + 1.8 * (1 - len(aliens) / total) + min(level, 30) * 0.03
            for alien in aliens:
                alien[0] += march * pace
            if any(not 30 < alien[0] < WIDTH - 30 for alien in aliens):
                march = 1 if min(a[0] for a in aliens) <= 30 else -1
                for alien in aliens:
                    alien[1] += 18
                frame = 1 - frame
            if t % max(25, 75 - level * 4) == 0:  # the lowest alien in a column fires
                column = random.choice(aliens)[0]
                shooter = max((a for a in aliens if abs(a[0] - column) < 20), key=lambda a: a[1])
                theirs.append([shooter[0], shooter[1] + 20])

        for shots, speed in ((mine, -10), (theirs, 4.5)):
            for shot in shots[:]:
                shot[1] += speed
                block = next((b for b in shields if b.collidepoint(shot[0], shot[1])), None)
                if block:
                    shields.remove(block)
                    shots.remove(shot)
                elif not 0 < shot[1] < HEIGHT:
                    shots.remove(shot)
        for shot in mine[:]:
            hit = next((a for a in aliens if math.hypot(a[0] - shot[0], a[1] - shot[1]) < 20), None)
            if hit:
                if len(aliens) < total / 2:  # more than half gone: your ammo now explodes
                    caught = [a for a in aliens if math.hypot(a[0] - hit[0], a[1] - hit[1]) <= BLAST_REACH]
                    for alien in caught:
                        aliens.remove(alien)
                    blasts.append([hit[0], hit[1], 0])
                else:
                    aliens.remove(hit)
                mine.remove(shot)
                sfx("boom")
        for shot in theirs[:]:
            if safe == 0 and abs(shot[0] - x) < 24 and abs(shot[1] - (HEIGHT - 40)) < 24:
                theirs.remove(shot)
                hearts, safe = hearts - 1, 75
                got_hit()
        if not aliens:
            sfx("power")
            return 1
        lowest = max(a[1] for a in aliens)
        if hearts <= 0 or lowest > HEIGHT - 90:  # three hits, or the fleet lands: the run is over
            return -1 if explode(int(x), HEIGHT - 40) else None

        space_backdrop((8, 8, 24))
        for star in stars:
            draw_star(star[0], star[1], star[2])
        for ax, ay, row in aliens:
            draw_crystal(int(ax), int(ay), row, frame)
        for block in shields:
            screen.fill((60, 160, 156), block.inflate(1, 1))
            screen.fill((170, 250, 232), (block.x, block.y, block.width, 3))
            screen.fill((170, 250, 232), (block.x, block.y, 3, block.height))
        for sx, sy in mine:
            if len(aliens) < total / 2:  # explosive rounds glow orange
                pixel_shot(int(sx), int(sy), (255, 140, 40), 14)
            else:
                pixel_beam([(sx, sy), (sx, sy + 16)], (255, 200, 60), 10)
        for blast in blasts[:]:
            draw_blast(*blast)
            blast[2] += 1
            if blast[2] > 20:
                blasts.remove(blast)
        if 0 < len(aliens) < total / 2:
            message_line("Blast shots!", HEIGHT // 2 + 110)
        for sx, sy in theirs:
            draw_orb(sx, sy, 6, (255, 80, 80))
        if safe % 10 < 5 or t < 90:
            draw_ship(int(x), HEIGHT - 40)
        draw_status(hearts, False)
        message_line(f"Aliens: {len(aliens)}", 45)
        if t < 90:
            message_line("CRYSTAL SWARM", HEIGHT // 2)
            message_line(move_hint(), HEIGHT // 2 + 40)
        pygame.display.flip()
        clock.tick(60)


STATUS_RECT = pygame.Rect(WIDTH - 196, 8, 190, 28)  # the top right corner
status_seen = -1000  # when the box was last on screen, so clicks only count while it is


def toggle_status():
    settings["status_open"] = not settings.get("status_open", True)
    save_settings()


def draw_status(hearts=None, on_foot=False):
    """A drop-down box on the right: health, lives and artifacts. I, L3 or a click opens and shuts it."""
    global status_seen
    status_seen = pygame.time.get_ticks()
    STATUS_RECT.y = 62 if warp["mode"] == "bonus" else 8  # the Warp out button has the corner in there
    opened = settings.get("status_open", True)
    icon = ("pad:L3" if pad_type() != "Xbox" else "pad:LS") if pad_in_use() else "key:" + key_name("I")
    glass_button(STATUS_RECT, "Status", MINT, size=22, icon=icon)
    x, y = STATUS_RECT.right - 18, STATUS_RECT.centery
    tip = -5 if opened else 5  # the arrow points up when the box is open
    plain["polygon"](screen, (255, 255, 255), [(x - 6, y - tip), (x + 6, y - tip), (x, y + tip)])
    if not opened:
        return
    rows = 2 + (hearts is not None) + 0
    box = pygame.Rect(STATUS_RECT.x, STATUS_RECT.bottom + 3, STATUS_RECT.width, rows * 27 + 8)
    back = pygame.Surface(box.size, pygame.SRCALPHA)
    plain["rect"](back, (20, 10, 44, 240), back.get_rect(), border_radius=10)
    plain["rect"](back, (185, 170, 235), back.get_rect(), 2, border_radius=10)
    screen.blit(back, box)
    left, y = box.x + 6, box.y + 4

    def line(words, color, at=36):
        label = small_font.render(words, True, color)
        screen.blit(label, label.get_rect(midleft=(left + at, y + 14)))

    model = life_icon(on_foot, 1)
    if hearts is not None:  # ship or explorer health
        step = min(model.get_width() + 2, 24)
        line("HP", (255, 255, 255), 4)
        for i in range(max(0, hearts)):
            screen.blit(model, model.get_rect(midleft=(left + 36 + i * step, y + 14)))
        y += 27
    screen.blit(model, model.get_rect(center=(left + 18, y + 14)))
    line(f"x {extra['lives']} extra", (255, 170, 190))
    y += 27
    draw_artifact(left + 18, y + 14, 10)
    held, uses = extra["artifacts"], extra["artifacts"] // ARTIFACTS_NEEDED
    line(f"{held} ({uses} ready)" if uses else f"{held}/{ARTIFACTS_NEEDED} artifacts", (150, 255, 235))
    y += 27


# ---- Comet Wasps: they swoop in, line up, then dive at you ----


def draw_wasp(x, y, row, t):
    color = [(255, 170, 60), (255, 90, 120), (150, 220, 90)][row]
    flap = (t // 6) % 2
    wings = cached(("wings", flap), lambda: pixel_sprite(WINGS[flap], {"l": (240, 250, 255), "v": (140, 200, 255)}))
    put(wings, x, y - 8)
    put(cached(("wasp", row), lambda: pixel_sprite(WASP, tones(color, a=(220, 210, 240)))), x, y)


def run_divers(level):
    """Returns lives won, -1 if you lose, or None if closed."""
    wasps = [{"home": pygame.math.Vector2(125 + col * 50, 110 + row * 48), "row": row,
              "mode": "enter", "clock": -(row * 8 + col) * 5, "side": -40 if col < 4 else WIDTH + 40,
              "pos": pygame.math.Vector2(-60, -60)} for row in range(3) for col in range(8)]
    x, hearts, safe, reload = WIDTH / 2, 3, 90, 0
    mine, theirs = [], []  # shots: [position, velocity]
    for t in range(10**9):
        play_music("survival")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
        keys = steer(pygame.key.get_pressed(), x)
        x = max(30, min(WIDTH - 30, x + (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * 6))
        ship_at = pygame.math.Vector2(x, HEIGHT - 45)
        reload, safe = max(0, reload - 1), max(0, safe - 1)
        if keys[pygame.K_SPACE] and reload == 0:
            mine.append([pygame.math.Vector2(x, HEIGHT - 80), pygame.math.Vector2(0, -11)])
            reload = 14
            sfx("gun")

        sway = pygame.math.Vector2(math.sin(t / 50) * 35, 0)
        for wasp in wasps:
            wasp["clock"] += 1
            if wasp["mode"] == "enter" and wasp["clock"] > 0:  # loop in from the side
                k = min(1, wasp["clock"] / 100)
                start = pygame.math.Vector2(wasp["side"], 480)
                bend = pygame.math.Vector2(WIDTH - wasp["side"], 80)
                wasp["pos"] = start.lerp(bend, k).lerp(bend.lerp(wasp["home"] + sway, k), k)
                if k == 1:
                    wasp["mode"] = "wait"
            elif wasp["mode"] == "wait":
                wasp["pos"] = wasp["home"] + sway
            elif wasp["mode"] == "dive":
                wasp["pos"] += (math.sin(wasp["clock"] / 18) * 3 + wasp["drift"], 3.5 + min(level, 20) * 0.08)
                if wasp["clock"] == 30:
                    theirs.append([pygame.math.Vector2(wasp["pos"]), (ship_at - wasp["pos"]).normalize() * 4.5])
                if wasp["pos"].y > HEIGHT + 30:  # come round again from the top
                    wasp["mode"], wasp["pos"] = "return", pygame.math.Vector2(wasp["home"].x, -30)
            elif wasp["mode"] == "return":
                wasp["pos"].move_towards_ip(wasp["home"] + sway, 5)
                if wasp["pos"].distance_to(wasp["home"] + sway) < 3:
                    wasp["mode"] = "wait"
        waiting = [w for w in wasps if w["mode"] == "wait"]
        if waiting and t % max(30, 80 - level * 3) == 0:
            wasp = random.choice(waiting)
            wasp["mode"], wasp["clock"] = "dive", 0
            wasp["drift"] = max(-2, min(2, (x - wasp["pos"].x) / 130))

        for shot in mine + theirs:
            shot[0] += shot[1]
        mine = [b for b in mine if b[0].y > 0]
        theirs = [b for b in theirs if 0 < b[0].y < HEIGHT]
        for shot in mine[:]:
            hit = next((w for w in wasps if w["pos"].distance_to(shot[0]) < 21), None)
            if hit:
                wasps.remove(hit)
                mine.remove(shot)
                sfx("boom")
        if safe == 0:
            crash = next((w for w in wasps if w["pos"].distance_to(ship_at) < 30), None)
            stung = next((b for b in theirs if b[0].distance_to(ship_at) < 22), None)
            if crash or stung:
                if crash:
                    wasps.remove(crash)
                if stung:
                    theirs.remove(stung)
                hearts, safe = hearts - 1, 75
                got_hit()
        if not wasps:
            sfx("power")
            return 1
        if hearts <= 0:  # three hits: the run is over
            return -1 if explode(int(x), HEIGHT - 45) else None

        space_backdrop((14, 6, 22))
        for star in stars:
            star[1] = (star[1] + star[2] * 1.2) % HEIGHT
            draw_star(star[0], star[1], star[2])
        for wasp in wasps:
            draw_wasp(int(wasp["pos"].x), int(wasp["pos"].y), wasp["row"], t)
        for pos, _ in mine:
            pixel_beam([pos, pos + (0, 16)], (255, 200, 60), 10)
        for pos, _ in theirs:
            draw_orb(pos.x, pos.y, 6, (255, 80, 80))
        if safe % 10 < 5:
            draw_ship(int(x), HEIGHT - 45)
        draw_status(hearts, False)
        message_line(f"Wasps: {len(wasps)}", 45)
        if t < 150:
            message_line("COMET WASPS", HEIGHT // 2)
            message_line(move_hint(), HEIGHT // 2 + 40)
        pygame.display.flip()
        clock.tick(60)


# ---- Dark holes, void rifts and the infected boss ----
def pixel_blit(x, y, reach, paint):
    """Paint on a small canvas, give it the sprites' dark outline, then blow it up into square pixels.
    reach is how far the picture goes from (x, y). paint gets the canvas and its middle."""
    half = int(reach) // PIXEL + 4
    art = pygame.Surface((half * 2, half * 2), pygame.SRCALPHA)
    paint(art, half)
    ink = pygame.mask.from_surface(art).to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
    edged = pygame.Surface(art.get_size(), pygame.SRCALPHA)
    for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        edged.blit(ink, step)
    edged.blit(art, (0, 0))
    big = pygame.transform.scale(edged, (half * 2 * PIXEL, half * 2 * PIXEL))
    screen.blit(big, big.get_rect(center=(int(x), int(y))))


def draw_dark_hole(x, y, size, t):
    """A black pit inside bands of purple, with arms of light winding in."""
    def paint(art, c):
        r = size / PIXEL
        for ring, color in enumerate(((52, 14, 84), (80, 24, 124), (116, 40, 170), (168, 84, 222))):
            wobble = 1 + 0.04 * math.sin(t / 6 + ring)
            plain["circle"](art, color, (c, c), max(2, round(r * (1.05 - ring * 0.13) * wobble)))
        dot = max(1, round(r / 22))
        for arm in range(5):  # spiral arms, built from square pixels
            for i in range(22):
                k = i / 22
                angle = arm * math.tau / 5 + k * 3.4 - t / 14
                reach = r * (1.04 - k * 0.5)
                color = (236, 200, 255) if i % 3 == 0 else (190, 120, 245)
                art.fill(color, (round(c + math.cos(angle) * reach), round(c + math.sin(angle) * reach), dot, dot))
        plain["circle"](art, (255, 214, 255), (c, c), max(2, round(r * 0.57)))  # the rim
        plain["circle"](art, (6, 0, 12), (c, c), max(1, round(r * 0.52)))
        for i in range(14):  # motes being dragged in
            k = (t / 60 + i / 14) % 1
            angle = i * 2.4 + k * 5
            reach = r * (1.25 - k * 0.8)
            wide = max(1, round(r / 16))
            art.fill((170, 255, 90), (round(c + math.cos(angle) * reach), round(c + math.sin(angle) * reach), wide, wide))

    pixel_blit(x, y, size * 1.35, paint)


def infected_art(level):
    """This level's boss, turned green and covered in growths."""
    host = make_boss(level + 1000)
    art = pygame.transform.grayscale(host["art"])
    art.fill((140, 255, 90), special_flags=pygame.BLEND_RGB_MULT)
    solid = pygame.mask.from_surface(art)
    rng = random.Random(level)
    wide, tall = art.get_size()
    for _ in range(16):
        x, y = rng.randrange(2, wide - 2), rng.randrange(2, tall - 2)
        if solid.get_at((x, y)):
            x, y = x // PIXEL * PIXEL, y // PIXEL * PIXEL
            art.fill(INK, (x - 3, y - 3, 12, 12))
            art.fill(rng.choice([(190, 70, 220), (230, 255, 90), (120, 30, 150)]), (x, y, 6, 6))
    return art, "Infected " + host["name"]


def run_infection(level):
    """Fight the infected boss in the void. Returns lives won, or None if the window is closed."""
    art, name = infected_art(level)
    full = health = 30 + min(level, 40)
    x, hearts, safe, reload, hurt = WIDTH / 2, 3, 90, 0, 0
    mine, spores, pods = [], [], []  # shots and spores: [position, velocity]; pods chase you
    for t in range(10**9):
        play_music("boss")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
        keys = steer(pygame.key.get_pressed(), x)
        x = max(30, min(WIDTH - 30, x + (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * 6))
        ship_at = pygame.math.Vector2(x, HEIGHT - 45)
        reload, safe, hurt = max(0, reload - 1), max(0, safe - 1), max(0, hurt - 1)
        if keys[pygame.K_SPACE] and reload == 0:
            mine.append([pygame.math.Vector2(x, HEIGHT - 80), pygame.math.Vector2(0, -11)])
            reload = 10
            sfx("gun")

        boss_at = pygame.math.Vector2(WIDTH / 2 + math.sin(t / 70) * 190, min(230, -80 + t * 3) + math.sin(t / 25) * 18)
        angry = health < full / 2
        if t > 100 and t % (55 if angry else 80) == 0:  # a fan of spores
            for lean in (-40, -20, 0, 20, 40) if angry else (-25, 0, 25):
                aim = (ship_at - boss_at).normalize().rotate(lean)
                spores.append([boss_at + (0, 50), aim * 3.6])
        if t > 100 and t % 210 == 0 and len(pods) < 3:
            pods.append([boss_at + (0, 40), pygame.math.Vector2(0, 2)])
        for pod in pods:  # pods drift after you
            pod[1] += (ship_at - pod[0]).normalize() * 0.08
            pod[1].scale_to_length(min(2.6, pod[1].length()))
        for thing in mine + spores + pods:
            thing[0] += thing[1]
        mine = [b for b in mine if b[0].y > 0]
        spores = [b for b in spores if -20 < b[0].x < WIDTH + 20 and b[0].y < HEIGHT]

        body = art.get_rect(center=boss_at).inflate(-24, -24)
        for shot in mine[:]:
            pod = next((p for p in pods if p[0].distance_to(shot[0]) < 22), None)
            if pod:
                pods.remove(pod)
                mine.remove(shot)
                sfx("boom")
            elif body.collidepoint(shot[0]):
                mine.remove(shot)
                health, hurt = health - 1, 4
        if safe == 0:
            hit = next((b for b in spores if b[0].distance_to(ship_at) < 22), None)
            bump = next((p for p in pods if p[0].distance_to(ship_at) < 30), None)
            if hit or bump:
                if hit:
                    spores.remove(hit)
                if bump:
                    pods.remove(bump)
                hearts, safe = hearts - 1, 75
                got_hit()
        if health <= 0:
            if not explode(int(boss_at.x), int(boss_at.y)):
                return None
            sfx("power")
            return 1
        if hearts <= 0:  # three hits in the void ends the whole run
            return -1 if explode(int(x), HEIGHT - 45) else None

        screen.fill((10, 2, 18))
        draw_void_rift(WIDTH // 2, 230, 330, t)
        for star in stars:
            star[1] = (star[1] + star[2] * 1.5) % HEIGHT
            draw_star(star[0], star[1], star[2], (170, 240, 140))
        picture = art
        if hurt:
            picture = art.copy()
            picture.fill((120, 120, 120), special_flags=pygame.BLEND_RGB_ADD)
        screen.blit(picture, picture.get_rect(center=boss_at))
        for pos, _ in pods:
            draw_orb(pos.x, pos.y, 15, (130, 50, 170), "rock")
            draw_orb(pos.x, pos.y, 7 + int(2 * math.sin(t / 5)), (170, 255, 90))
        for pos, _ in spores:
            draw_orb(pos.x, pos.y, 8, (150, 225, 60))
        for pos, _ in mine:
            pixel_beam([pos, pos + (0, 16)], (255, 200, 60), 10)
        if safe % 10 < 5:
            draw_ship(int(x), HEIGHT - 45)
        draw_status(hearts, False)
        pygame.draw.rect(screen, (60, 20, 70), (40, 122, 340, 12))
        pygame.draw.rect(screen, (170, 255, 90), (40, 122, max(0, 340 * health / full), 12))
        message_line(name, 100)
        if t < 150:
            message_line("INSIDE THE VOID", HEIGHT // 2)
            message_line(move_hint(), HEIGHT // 2 + 40)
        pygame.display.flip()
        clock.tick(60)


VOID_BATTLES = ["Crystal Swarm", "Comet Wasps", "Survival", "Infected battle"]
last_void = None


# ---- Portal cut scenes ----
def loose_ship(x, y, size, turn):
    """Your ship, shrunk and spun as something drags it about."""
    sprite = ship_sprite(COLORS[ship["color"]][1])
    art = pygame.transform.rotate(pygame.transform.scale(sprite, (max(1, int(sprite.get_width() * size)),
                                                                  max(1, int(sprite.get_height() * size)))), turn)
    screen.blit(art, art.get_rect(center=(int(x), int(y))))


def draw_rift_maw(x, y, scale, gape, tick):
    """The thing that lives in the void, built from the same square, shaded, outlined pixels as the sprites.
    A horned, many-eyed mouth with feelers. gape is 0 shut to 1 wide."""
    art = pygame.Surface((WIDTH // PIXEL, HEIGHT // PIXEL), pygame.SRCALPHA)
    drop = 120 * gape  # how far the lower jaw hangs

    def at(px, py):
        return (round((x + px * scale) / PIXEL), round((y + py * scale) / PIXEL))

    def part(color, points):
        plain["polygon"](art, color, [at(*q) for q in points])
        plain["polygon"](art, INK, [at(*q) for q in points], 1)

    def patch(color, points):  # light and shade, with no line round it
        plain["polygon"](art, color, [at(*q) for q in points])

    skin, jaw, horn, tooth = (104, 54, 166), (82, 40, 138), (196, 172, 232), (240, 255, 248)
    for side in (-1, 1):  # feelers, thick at the root, with a glowing bead on the end
        for k in range(3):
            path = [(side * (80 + i * 17), -40 + k * 55 + math.sin(tick / 6 + i * 0.7 + k * 2) * i * 4)
                    for i in range(8)]
            for color, grow, lift in ((INK, 2, 0), (jaw, 0, 0), (shade_of(jaw, 1.45), -3, 4)):
                for i in range(7):
                    thick = max(1, round((26 - i * 3) * scale / PIXEL) + grow)
                    pygame.draw.line(art, color, at(path[i][0], path[i][1] - lift),
                                     at(path[i + 1][0], path[i + 1][1] - lift), thick)
            tip = at(*path[-1])
            plain["rect"](art, INK, (tip[0] - 3, tip[1] - 3, 6, 6))
            plain["rect"](art, (130, 255, 225), (tip[0] - 2, tip[1] - 2, 4, 4))
    for side in (-1, 1):  # horns, lit on one face, with rings
        part(horn, [(side * 45, -105), (side * 140, -195), (side * 102, -68)])
        patch(shade_of(horn, 0.68), [(side * 72, -92), (side * 137, -191), (side * 102, -70)])
        for k in (0.3, 0.55):
            pygame.draw.line(art, INK, at(side * (45 + 95 * k), -105 - 90 * k), at(side * (102 + 38 * k), -68 - 127 * k))
    head = [(-118, -10), (-104, -86), (-48, -128), (48, -128), (104, -86), (118, -10)]
    part(skin, head)
    patch(shade_of(skin, 1.35), [(-108, -30), (-97, -83), (-46, -122), (30, -122), (-20, -108), (-78, -76)])
    patch(shade_of(skin, 0.7), [(104, -82), (114, -14), (72, -14), (90, -44)])
    dice = random.Random(5)
    for _ in range(46):  # scales, fixed to the head so they ride along with it
        px, py = dice.randint(-90, 88), dice.randint(-112, -30)
        spot = at(px, py)
        art.fill(shade_of(skin, dice.choice((0.72, 0.82, 1.25))), (spot[0], spot[1], 2, 1))
    part((14, 4, 26), [(-114, -12), (114, -12), (92, 32 + drop), (-92, 32 + drop)])  # inside the mouth
    if gape > 0.3:
        for reach, color in ((40, (24, 92, 92)), (28, (44, 158, 140)), (15, (130, 255, 225))):
            r = reach * gape
            patch(color, [(-r, 14 + drop * 0.45), (-r * 0.6, 14 + drop * 0.45 - r * 0.8),
                          (r * 0.6, 14 + drop * 0.45 - r * 0.8), (r, 14 + drop * 0.45),
                          (r * 0.6, 14 + drop * 0.45 + r * 0.8), (-r * 0.6, 14 + drop * 0.45 + r * 0.8)])
    part(jaw, [(-108, 16 + drop), (108, 16 + drop), (76, 70 + drop), (0, 98 + drop), (-76, 70 + drop)])
    patch(shade_of(jaw, 0.68), [(100, 24 + drop), (74, 68 + drop), (0, 94 + drop), (-74, 68 + drop), (0, 76 + drop)])
    patch(shade_of(jaw, 1.35), [(-102, 20 + drop), (102, 20 + drop), (98, 30 + drop), (-98, 30 + drop)])
    for i in range(8):  # teeth, upper then lower, each with a shaded side
        left = -108 + i * 27
        long = 30 + 14 * (i % 2)
        part(tooth, [(left, -14), (left + 26, -14), (left + 13, long)])
        patch(shade_of(tooth, 0.72), [(left + 16, -10), (left + 22, -10), (left + 14, long - 8)])
        high = -18 + 10 * (i % 2)
        part(tooth, [(left + 4, 24 + drop), (left + 28, 24 + drop), (left + 16, high + drop)])
        patch(shade_of(tooth, 0.72), [(left + 19, 20 + drop), (left + 24, 20 + drop), (left + 17, high + 8 + drop)])
    for px, py, wide in ((-55, -60, 20), (55, -60, 20), (0, -94, 15), (-88, -34, 10), (88, -34, 10)):
        eye = at(px, py)
        r = max(2, round(wide * scale / PIXEL))
        art.fill(INK, (eye[0] - r - 1, eye[1] - r, 2 * r + 3, 2 * r + 1))  # square socket
        art.fill(INK, (eye[0] - r, eye[1] - r - 1, 2 * r + 1, 2 * r + 3))
        art.fill((170, 255, 90), (eye[0] - r, eye[1] - r, 2 * r + 1, 2 * r + 1))
        art.fill((96, 178, 50), (eye[0] - r, eye[1] + r // 2, 2 * r + 1, r - r // 2 + 1))
        art.fill(INK, (eye[0] - r // 3, eye[1] - r // 2, 2 * (r // 3) + 1, r + 2))  # slit pupil
        art.fill((255, 255, 255), (eye[0] - r + 1, eye[1] - r + 1, max(1, r // 2), max(1, r // 2)))
    ink = pygame.mask.from_surface(art).to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
    edged = pygame.Surface(art.get_size(), pygame.SRCALPHA)
    for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # the dark line every sprite has round it
        edged.blit(ink, step)
    edged.blit(art, (0, 0))
    screen.blit(pygame.transform.scale(edged, (art.get_width() * PIXEL, art.get_height() * PIXEL)), (0, 0))


def portal_scene(dark):
    """Fly into a dark hole (dark=True) or a void rift. Returns False if the window is closed."""
    mid = pygame.math.Vector2(WIDTH / 2, 290)
    rng = random.Random(7 if dark else 11)
    stars = [(pygame.math.Vector2(rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT)), rng.choice((2, 2, 4)))
             for _ in range(110)]
    cracks = []  # jagged lines that spread from where the void will open
    for i in range(11):
        point, line = pygame.math.Vector2(mid), [pygame.math.Vector2(mid)]
        for _ in range(7):
            point = point + pygame.math.Vector2(rng.uniform(30, 70), 0).rotate(i * 360 / 11 + rng.uniform(-35, 35))
            line.append(point)
        cracks.append(line)
    sfx("missile")
    for t in range(240):  # 4 seconds
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                return True
        pull = min(1, t / 190)
        shake = pygame.math.Vector2(random.randint(-4, 4), random.randint(-4, 4)) * (pull if t < 190 else 0)
        centre = mid + shake
        screen.fill((14, 4, 24) if dark else (4, 16, 24))
        if dark:
            size = 30 + 190 * pull ** 2
            for star, wide in stars:  # starlight bends round and falls in
                away = star - mid
                spin = away.rotate(pull * pull * 26000 / (away.length() + 90))
                spot = centre + spin * (1 - 0.75 * pull * pull)
                plain["rect"](screen, (210, 180, 255), (spot.x, spot.y, wide, wide))
            draw_dark_hole(centre.x, centre.y, size, t)
            # the ship circles closer and closer, getting smaller as it falls
            fall = min(1, max(0, (t - 30) / 150))
            orbit = pygame.math.Vector2(0, 260 * (1 - fall) ** 1.4).rotate(fall * fall * 900)
            if fall < 1:
                loose_ship(centre.x + orbit.x, centre.y + orbit.y, 1.3 * (1 - 0.9 * fall), -fall * fall * 1400)
        else:
            for star, wide in stars:
                plain["rect"](screen, (150, 230, 225), (star.x + shake.x, star.y + shake.y, wide, wide))
            spread = min(1, t / 80) * 7  # the cracks creep outward

            def split():
                for line in cracks:
                    for n in range(int(spread) + 1):
                        if n >= len(line) - 1:
                            break
                        end = line[n].lerp(line[n + 1], min(1, spread - n))
                        pygame.draw.line(screen, INK, line[n] + shake, end + shake, 16)
                        pygame.draw.line(screen, (60, 190, 170), line[n] + shake, end + shake, 10)
                        pygame.draw.line(screen, (220, 255, 245), line[n] + shake, end + shake, 4)

            pixelated(split)
            # space rips open and the Rift Maw climbs out to feed
            shut = min(1, max(0, (t - 182) / 8))
            size = 300 * min(1, max(0, (t - 50) / 50)) ** 0.6 * (1 - shut)
            if size > 0:
                draw_void_rift(centre.x, centre.y, size, t)
            out = min(1, max(0, (t - 75) / 50))
            lunge = min(1, max(0, (t - 138) / 32)) ** 2
            bite = min(1, max(0, (t - 170) / 9))
            gape = out * (1 - bite)
            start = pygame.math.Vector2(WIDTH / 2, HEIGHT - 100)
            head = centre + (0, 190 * lunge - 140 * min(1, max(0, (t - 180) / 12)))
            flee = pygame.math.Vector2(math.sin(t * 0.7) * 26 * out * (1 - lunge), 0)
            spot = start.lerp((mid.x, 525), lunge) + flee + shake
            ship_args = (spot.x, spot.y, 1.3 - 0.4 * lunge, math.sin(t / 3) * 25 * out)
            inside = lunge > 0.55  # once it is in the jaws, draw it over the dark of the mouth
            if not inside:
                loose_ship(*ship_args)
            if out > 0 and t < 192:
                draw_rift_maw(head.x, head.y, (0.25 + 0.75 * out) * (1 + 0.3 * lunge), gape, t)
            if inside and bite < 0.6:
                loose_ship(*ship_args)
        name = "THE DARK HOLE" if dark else "THE VOID"
        message_line(("Gravity has you..." if dark else "Space is splitting...") if t < 130 else
                     ("Falling in!" if dark else "The Rift Maw!" if t < 170 else "Swallowed!") if t < 192 else name, 60)
        button_prompt("ENTER", "to skip", (WIDTH // 2, HEIGHT - 24), (200, 200, 230), ToonFont(None, 24))
        if t >= 182:  # swallowed: flash, then fade to black with the name
            veil = pygame.Surface((WIDTH, HEIGHT))
            veil.fill((200, 160, 255) if dark else (210, 255, 245))
            if t < 192:
                veil.set_alpha((t - 182) * 25)
                screen.blit(veil, (0, 0))
            else:
                screen.fill((0, 0, 0))
                message_line(name, HEIGHT // 2)
                veil.set_alpha(max(0, 225 - (t - 192) * 12))
                screen.blit(veil, (0, 0))
        if t == 182:
            sfx("boom")
        pygame.display.flip()
        clock.tick(60)
    return True


def run_dark_hole(level):
    """A harder planet round. Returns lives won, -1 if you die, or None if closed."""
    if not portal_scene(True):
        return None
    style = random.choice(["top", "side"])
    prize = run_surface((level - 1) * POINTS_PER_LEVEL, style)
    if prize == 1:  # the bonus for winning
        extra["credits"] += 25
        extra["artifacts"] += 1
        for ability in ABILITIES:
            cooldown[ability] = 0
    return prize


def draw_void_rift(x, y, size, tick):
    """A jagged tear in space, edged in cold green light."""
    def paint(art, c):
        r = size / PIXEL

        def star(reach_of, layer):
            points = []
            for i in range(16):
                angle = i * math.tau / 16
                reach = reach_of * (1 if i % 2 == 0 else 0.55) * (1 + 0.08 * math.sin(tick / 5 + i * 2.3))
                points.append((round(c + math.cos(angle) * reach * 0.62), round(c + math.sin(angle) * reach)))
            return points

        for layer, color in enumerate(((20, 90, 90), (40, 170, 150), (130, 255, 225), (230, 255, 248), (8, 4, 20))):
            plain["polygon"](art, color, star(r * (1 - layer * (0.15 if layer < 4 else 0.13)), layer))
        dice = random.Random(3)
        wide = max(1, round(r / 30))
        for i in range(14):  # specks of light deep inside, sinking away
            k = (tick / 70 + i / 14) % 1
            angle = dice.uniform(0, math.tau) + k
            reach = r * 0.3 * (1 - k)
            art.fill((90, 220, 200), (round(c + math.cos(angle) * reach * 0.62), round(c + math.sin(angle) * reach), wide, wide))
        for i in range(6):  # square sparks circling the tear
            angle = tick / 14 + i * math.tau / 6
            big = max(2, round(r / 15))
            art.fill((200, 255, 240), (round(c + math.cos(angle) * r * 0.75), round(c + math.sin(angle) * r * 0.95), big, big))

    pixel_blit(x, y, size * 1.15, paint)


def new_rift():
    return {"spot": None, "wait": random.randint(800, 1300)}


INFECTED_ODDS = 0.176  # the others are 1: this makes it turn up 70% less often than an equal share


def pick_void_battle(last):
    """The computer's choice. Never the same battle twice in a row."""
    choices = [battle for battle in VOID_BATTLES if battle != last]
    return random.choices(choices, [INFECTED_ODDS if b == "Infected battle" else 1 for b in choices])[0]


def run_void(level):
    """A bonus battle picked by the computer. Returns lives won, -1 if you lose, or None if closed."""
    global last_void
    pick = pick_void_battle(last_void)
    last_void = pick
    start = VOID_BATTLES.index(pick)
    if not portal_scene(False):
        return None
    fingers.clear()
    for t in range(150):  # the names flash by, slower and slower, then stop on the pick
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
        turns = len(VOID_BATTLES) * 4  # whole laps, so it lands back on the pick
        step = int(turns * (1 - (1 - min(1, t / 100)) ** 2))
        screen.fill((10, 2, 18))
        draw_void_rift(WIDTH // 2, HEIGHT // 2, 320, t)
        message_line("BONUS BATTLE", 90)
        message_line("The void is choosing...", 140)
        corner = ToonFont(None, 30).render("Take 3 hits and your run is over!", True, (255, 130, 150))
        screen.blit(corner, corner.get_rect(center=(WIDTH // 2, 540)))
        for row, battle in enumerate(VOID_BATTLES):
            lit = row == (start + step) % len(VOID_BATTLES)
            glass_button((130, 215 + row * 74, WIDTH - 260, 58), battle, (170, 255, 90) if lit else PLUM, lit=lit, size=34)
        if t % 8 == 0 and t < 100:
            sfx("gun")
        pygame.display.flip()
        clock.tick(60)
    if pick == "Crystal Swarm":
        prize = run_fleet(level)
    elif pick == "Comet Wasps":
        prize = run_divers(level)
    elif pick == "Survival":
        prize = run_survival(GALAXIES[sector_number((level - 1) * POINTS_PER_LEVEL) % len(GALAXIES)], level)
    else:
        prize = run_infection(level)
    if prize == 1:  # the bonus for winning
        extra["credits"] += 25
        for ability in ABILITIES:
            cooldown[ability] = 0
    return prize


# ---- Hyperspace jump ----
def hyperspace(title):
    """Warp into a special mode. Returns False if the window is closed."""
    mid = pygame.math.Vector2(WIDTH / 2, HEIGHT / 2 - 40)
    # each star is [direction, distance from the middle, color]
    streaks = [[pygame.math.Vector2(1, 0).rotate(random.uniform(0, 360)), random.uniform(20, 480),
                random.choice([(255, 255, 255), (150, 200, 255), (190, 150, 255)])] for _ in range(220)]
    sfx("missile")
    for t in range(210):  # 3.5 seconds: charge up, jump, arrive
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
        power = min(1, max(0, (t - 40) / 60)) * min(1, (210 - t) / 40)  # speed of the stars
        screen.fill((3, 3, 14))
        for i in range(6, 0, -1):  # glow at the end of the tunnel
            plain["circle"](screen, (10 + int(power * (30 - i * 4)), 10, 30 + int(power * (90 - i * 10))),
                               mid, i * 22 * power + 1)
        for star in streaks:
            star[1] += 0.3 + star[1] * 0.09 * power
            if star[1] > 520:
                star[1] = random.uniform(10, 80)
            tail = max(0, star[1] - 2 - star[1] * 0.55 * power)  # stars stretch into lines
            pygame.draw.line(screen, star[2], mid + star[0] * tail, mid + star[0] * star[1], 1 + int(star[1] / 180))
        shake = random.randint(-3, 3) if power > 0.8 else 0
        draw_ship(WIDTH // 2 + shake, HEIGHT - 150 + shake)
        message_line("Charging hyperdrive..." if t < 60 else "HYPERSPACE!" if t < 160 else title, 80)
        if 40 <= t < 55 or t >= 195:  # white flash when you jump and when you arrive
            flash = pygame.Surface((WIDTH, HEIGHT))
            flash.fill((255, 255, 255))
            flash.set_alpha(255 - (t - 40) * 17 if t < 55 else (t - 195) * 17)
            screen.blit(flash, (0, 0))
        pygame.display.flip()
        clock.tick(60)
    sfx("boom")
    return True


def run_surface(score, dark=None):
    """The adventure on foot. dark is None, "top" or "side" for the dark hole's harder rounds.
    Returns lives won, or None if the window is closed."""
    planet, color, _ = PLANETS[(score // POINTS_PER_LEVEL) % len(PLANETS)]  # the one in the sky
    if dark:
        planet, color = "Dark " + planet, (130, 70, 180)
    ground = tuple(c // 2 for c in color)
    if not landing_cutscene(planet, ground):
        return None
    x, y, facing = WIDTH // 2, 600, (0, -1)
    _, hearts, speed, fire_gap, _ = PILOTS[ship["pilot"]]
    hearts += 1 if 13 in extra["skills"] else 0
    hearts += 1 if 40 in extra["skills"] else 0
    speed += 1 if 14 in extra["skills"] else 0
    fire_gap -= 5 if 15 in extra["skills"] else 0
    hearts += 1 if 67 in extra["skills"] else 0
    speed += 1 if 68 in extra["skills"] else 0
    fire_gap = max(3, fire_gap - (2 if 69 in extra["skills"] else 0))
    if dark:
        hearts = 3
    if dark == "side" or (not dark and (score // POINTS_PER_LEVEL) % len(PLANETS) % 2 == 1):  # Venus, Mars...
        global side_scrolling
        side_scrolling = True
        fingers.clear()
        try:
            return run_caverns(planet, color, hearts, speed, fire_gap, bool(dark))
        finally:
            side_scrolling = False
            fingers.clear()
    safe, prize, opened_chest = 60, 0, False
    weapon, bullets = Firearm("hand"), []
    rocks = [pygame.Rect(random.choice([60, 180, 360, 480]), row, 60, 45) for row in (180, 300, 430)]
    crawlers = [[random.randint(60, 540), random.randint(90, 380)] for _ in range(11 if dark else 5)]
    chest = pygame.Rect(WIDTH // 2 - 25, 60, 50, 36)
    parked = pygame.Rect(WIDTH // 2 - 35, 625, 70, 60)
    left_ship = False
    powers = new_powers(hearts)

    def spot(c):
        return (c[0], c[1])

    while True:
        play_music("surface")
        pulled = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                hearts = use_power(powers, event.key, hearts, (x, y), crawlers, spot)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                pulled = True
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                weapon.reload()

        keys = steer(pygame.key.get_pressed(), x, y)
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

        safe = max(0, safe - 1)
        aim = math.atan2(facing[1], facing[0])
        if mouse_mode and (pulled or keys[pygame.K_SPACE]):
            across, down = cursor[0] - x, cursor[1] - y
            aim = math.atan2(down, across)
            facing = (1 if across > 0 else -1, 0) if abs(across) > abs(down) else (0, 1 if down > 0 else -1)
        bullets += weapon.step(pulled, keys[pygame.K_SPACE], x + facing[0] * 24, y + facing[1] * 24,
                               aim, fire_gap / 14)
        fly(bullets, weapon.booms)
        for hit in shot_down(bullets, weapon.booms, crawlers, lambda c: (c[0], c[1]), 20):
            crawlers.remove(hit)
            sfx("boom")
        for shot in bullets[:]:
            if not (0 < shot["x"] < WIDTH and 0 < shot["y"] < HEIGHT) or any(
                    r.collidepoint(shot["x"], shot["y"]) for r in rocks):
                bullets.remove(shot)
                if shot["blast"]:
                    explode_round(shot, weapon.booms)
        for c in crawlers[:]:
            dist = math.hypot(x - c[0], y - c[1]) or 1
            if powers["freeze"]:
                continue
            c[0] += (x - c[0]) / dist * (1.4 if dark else 0.8)
            c[1] += (y - c[1]) / dist * (1.4 if dark else 0.8)
            if dist < 26 and safe == 0:
                hearts, safe = hearts - 1, 75
                sfx("hurt")
        hearts, safe = tick_powers(powers, hearts, safe, (x, y), crawlers, spot)
        if not crawlers and not opened_chest and chest.inflate(40, 40).collidepoint(x, y):
            opened_chest, prize = True, 2 if 18 in extra["skills"] else 1
            sfx("power")
            if dark:
                return 1  # round won

        if not parked.collidepoint(x, y):
            left_ship = True
        if hearts <= 0 and dark:  # dying in a dark hole ends the whole run
            return -1 if explode(int(x), int(y)) else None
        if hearts <= 0 and extra["lives"]:  # spend an extra life and carry on
            extra["lives"] -= 1
            hearts, safe = powers["max"], 150
            sfx("power")
        at_ship = left_ship and parked.collidepoint(x, y)
        if hearts <= 0 or (at_ship and opened_chest):  # no takeoff until the chest is open
            return prize

        screen.blit(surface_ground(ground), (0, 0))
        for rock in rocks:
            art = boulder((128, 118, 140))
            screen.blit(art, art.get_rect(center=rock.center))
        draw_chest(chest, opened_chest)
        draw_ship(WIDTH // 2, 655)
        for cx, cy in crawlers:
            draw_bug(cx, cy)
        for shot in bullets:
            pixel_shot(shot["x"], shot["y"], (90, 225, 255), 7)
        draw_booms(weapon.booms)
        for hx, hy, left in impacts:
            draw_impact(hx, hy, left)
        if weapon.flash == 4:
            muzzle(ship["hand"], x + facing[0] * 34, y + 4 + facing[1] * 34, facing[0], facing[1])
        for shot in bullets:
            if shot["blast"]:
                smoke_trail(shot["x"], shot["y"])
        draw_effects()
        kick[0] = 0  # the view stays steady on foot
        message_line(weapon.status(), HEIGHT - 26)
        if safe % 10 < 5:  # blink after being hurt
            if facing[1] < 0:  # aiming away from you: the gun goes behind the body
                pixel_gun(x, y + 4, facing, ship["hand"], weapon.flash)
            draw_explorer(x, y, facing)
            if facing[1] >= 0:
                pixel_gun(x, y + 4, facing, ship["hand"], weapon.flash)
        draw_status(hearts, True)
        draw_powers(powers, x, y)
        goal = "Artifact found! Walk to your ship" if opened_chest else (
            f"Crawlers left: {len(crawlers)}" if crawlers else "Open the chest!")
        if at_ship and not opened_chest:
            message_line("Ship locked: open the chest first!", HEIGHT // 2)
        corner_line(planet, 10)
        corner_line(goal, 40)
        pygame.display.flip()
        clock.tick(60)


# ---- Starbreaker: three artifacts turn your ship into a giant robot ----
ARTIFACTS_NEEDED = 3
STARBREAKER_BUTTON = pygame.Rect(WIDTH - 210, 425, 200, 46)
starbreaker_requested = False  # set by G, R3 or the on-screen button


def draw_artifact(x, y, size):
    """A glowing relic shard."""
    plain["circle"](screen, (60, 40, 110), (x, y), int(size * 1.25))
    pygame.draw.polygon(screen, (110, 240, 220), [(x, y - size), (x + size * 0.6, y - size * 0.1),
                                                  (x, y + size), (x - size * 0.6, y - size * 0.1)])
    pygame.draw.polygon(screen, (220, 255, 250), [(x, y - size * 0.6), (x + size * 0.22, y - size * 0.1),
                                                  (x, y + size * 0.35), (x - size * 0.22, y - size * 0.1)])


def draw_starbreaker(x, y, k, t):
    """The whole robot: the close-up's own armour, shrunk, with fists and legs added."""
    global screen
    real, tall = screen, pygame.Surface((600, 1080), pygame.SRCALPHA)
    screen = tall
    try:
        draw_starbreaker_legs()
        draw_starbreaker_portrait(t)
        draw_starbreaker_fists()
    finally:
        screen = real
    small = pygame.transform.scale(tall, (217, 390))  # about 10% under the first size
    screen.blit(small, small.get_rect(midtop=(x, y - 188)))  # the core sits where the beam starts


def draw_starbreaker_legs():
    paint = COLORS[ship["color"]][1]
    dark, mid_dark, edge = (74, 56, 118), (100, 80, 152), (46, 34, 80)
    pygame.draw.polygon(screen, dark, [(214, 660), (386, 660), (410, 750), (190, 750)])  # hips
    for side in (-1, 1):
        def at(x, y):
            return (300 + side * x, y)
        for i in range(4):  # the same stacked joints as the arms
            out = 40 + i * 14
            pygame.draw.polygon(screen, mid_dark if i % 2 else dark, [at(out, 735 + i * 70), at(out + 82, 735 + i * 70),
                                                                      at(out + 90, 798 + i * 70), at(out + 8, 798 + i * 70)])
        pygame.draw.polygon(screen, paint, [at(84, 1008), at(182, 1008), at(232, 1072), at(70, 1072)])  # boots
        plain["polygon"](screen, shade_of(paint, 1.3), [at(90, 1012), at(178, 1012), at(188, 1028), at(88, 1028)])
        pygame.draw.polygon(screen, edge, [at(116, 862), at(160, 862), at(172, 888), at(138, 908), at(108, 888)])  # knees
        plain["circle"](screen, (255, 210, 90), at(139, 882), 11)


def draw_starbreaker_fists():
    paint = COLORS[ship["color"]][1]
    for side in (-1, 1):
        def at(x, y):
            return (300 + side * x, y)
        pygame.draw.polygon(screen, paint, [at(146, 700), at(234, 708), at(250, 760), at(218, 800), at(160, 792), at(138, 746)])
        plain["polygon"](screen, shade_of(paint, 1.3), [at(152, 706), at(228, 712), at(232, 732), at(150, 726)])
        plain["polygon"](screen, shade_of(paint, 0.65), [at(160, 778), at(228, 780), at(216, 796), at(164, 790)])


def draw_starbreaker_portrait(t):
    """A close-up of Starbreaker: armour plates, one gold eye and the teal core."""
    paint = COLORS[ship["color"]][1]
    lit, shade = shade_of(paint, 1.3), shade_of(paint, 0.65)
    dark, mid_dark, edge = (74, 56, 118), (100, 80, 152), (46, 34, 80)
    teal, glow = (60, 190, 180), (160, 255, 240)
    for side in (-1, 1):  # huge hexagon shoulders
        def at(x, y):
            return (300 + side * x, y)
        pygame.draw.polygon(screen, paint, [at(118, 400), at(208, 338), at(300, 372), at(300, 500), at(214, 560), at(126, 500)])
        plain["polygon"](screen, lit, [at(130, 402), at(208, 350), at(290, 380), at(208, 408)])
        plain["polygon"](screen, shade, [at(134, 494), at(214, 544), at(292, 492), at(214, 500)])
        pygame.draw.polygon(screen, edge, [at(180, 430), at(214, 410), at(250, 430), at(250, 468), at(214, 490), at(180, 468)])
        plain["circle"](screen, (255, 210, 90), at(215, 450), 18)
        plain["circle"](screen, (255, 250, 210), at(209, 444), 6)
        for i in range(3):  # arm joints
            pygame.draw.polygon(screen, mid_dark if i % 2 else dark, [at(150, 540 + i * 56), at(232, 552 + i * 56),
                                                                      at(226, 596 + i * 56), at(148, 588 + i * 56)])
    pygame.draw.polygon(screen, dark, [(262, 320), (338, 320), (352, 400), (248, 400)])  # neck
    for y in (340, 362, 384):
        pygame.draw.line(screen, edge, (258, y), (342, y), 8)
    pygame.draw.polygon(screen, paint, [(150, 390), (450, 390), (418, 560), (356, 620), (244, 620), (182, 560)])  # chest
    plain["polygon"](screen, lit, [(160, 396), (440, 396), (412, 424), (188, 424)])
    plain["polygon"](screen, shade, [(190, 558), (246, 612), (354, 612), (410, 558), (350, 584), (250, 584)])
    pygame.draw.polygon(screen, dark, [(214, 640), (386, 640), (372, 700), (228, 700)])  # waist
    for y in (652, 674):
        pygame.draw.line(screen, mid_dark, (232, y), (368, y), 10)
    pulse = 46 + 5 * math.sin(t / 6)
    pygame.draw.polygon(screen, edge, [(300, 420), (376, 470), (376, 530), (300, 580), (224, 530), (224, 470)])
    plain["circle"](screen, teal, (300, 500), int(pulse + 12))
    plain["circle"](screen, glow, (300, 500), int(pulse - 8))
    plain["circle"](screen, (255, 255, 255), (284, 484), 14)
    # a tall round dome of a head, with one eye behind a dark visor
    pygame.draw.circle(screen, dark, (300, 232), 104)
    plain["circle"](screen, mid_dark, (286, 214), 80)
    pygame.draw.polygon(screen, edge, [(204, 222), (396, 222), (380, 286), (220, 286)])
    plain["circle"](screen, (255, 190, 60), (300, 254), 27)
    plain["circle"](screen, (255, 240, 150), (300, 254), 17)
    plain["circle"](screen, (255, 255, 255), (291, 246), 7)
    for y in (302, 318):
        pygame.draw.line(screen, edge, (262, y), (338, y), 8)
    for side in (-1, 1):
        pygame.draw.circle(screen, paint, (300 + side * 108, 252), 24)
        plain["circle"](screen, shade, (300 + side * 108, 252), 10)
    pygame.draw.circle(screen, glow, (300, 92), 26, 10)  # floating halo ring
    pygame.draw.line(screen, mid_dark, (300, 118), (300, 130), 10)


def draw_starbreaker_closeup(t):
    """The close-up at 95% size, still standing on the bottom of the screen."""
    global screen
    real, layer = screen, pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    screen = layer
    try:
        draw_starbreaker_portrait(t)
    finally:
        screen = real
    small = pygame.transform.scale(layer, (WIDTH * 95 // 100, HEIGHT * 95 // 100))
    screen.blit(small, small.get_rect(midbottom=(WIDTH // 2, HEIGHT)))


def run_starbreaker(level):
    """The cut scene that wipes out the whole level. Returns False if the window is closed."""
    foes = [[random.randint(50, WIDTH - 50), random.randint(70, 250), random.randint(230, 300), random.randint(0, 2)]
            for _ in range(min(36, 12 + level))]  # x, y, when it blows up, look
    mid = WIDTH // 2
    for t in range(400):
        play_music("boss")
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
        screen.fill((12, 8, 34))
        for i in range(90):
            draw_star((i * 137) % WIDTH, (i * 89 + t * (2 + i % 3)) % HEIGHT, 1 + (i % 9 == 0))
        for fx, fy, boom_at, look in foes:
            if t < boom_at:
                draw_wasp(int(fx + math.sin(t / 20 + fy) * 8), fy, look, t)
            elif t < boom_at + 22:
                age = t - boom_at
                pixel_burst(fx, fy, 10 + age * 2, (255, 120, 50))
                if age == 0:
                    sfx("boom")
        if t < 80:  # the three pieces circle your ship and close in
            draw_ship(mid, 470)
            for i in range(3):
                angle = t / 12 + i * math.tau / 3
                reach = 120 * (1 - t / 80)
                draw_artifact(int(mid + math.cos(angle) * reach), int(470 + math.sin(angle) * reach), 18)
        elif t < 100:
            plain["circle"](screen, (170, 255, 240), (mid, 470), (t - 80) * 14)
        else:
            k = min(1, (t - 100) / 70)
            if t < 200:  # the close-up
                pixelated(lambda: draw_starbreaker_closeup(t))
            else:
                pixelated(lambda: draw_starbreaker(mid, 470, k, t))
            if t == 100:
                sfx("power")
            if 200 <= t < 310:  # nova beam from the core
                for width, color in ((130, (70, 90, 200)), (80, (110, 240, 220)), (34, (255, 255, 255))):
                    sweep = math.sin((t - 200) / 110 * math.tau) * 250
                    pygame.draw.line(screen, color, (mid, 462), (mid + sweep, 40), int(width + math.sin(t) * 6))
                pixelated(lambda: draw_starbreaker(mid, 470, k, t))
                if t == 200:
                    sfx("missile")
        if t < 100:
            message_line("The three artifacts awaken!", 60)
        elif t < 200:
            message_line("STARBREAKER!", 40)
        elif t >= 320:
            message_line(f"Level {level} cleared!", HEIGHT // 3)
        pygame.display.flip()
        clock.tick(60)
    fingers.clear()
    return True


def gun_positions():
    """Where your lasers fire from: you, plus your mirror-image clone."""
    return [player_x, WIDTH - player_x] if active["N Clone"] else [player_x]


def draw_ladder(ladder, my_place, score, button=""):
    """The top ten. After a game over this run is highlighted; with a score of None you are just looking."""
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((14, 6, 30, 225))
    screen.blit(shade, (0, 0))

    def write(text, use, color, **where):
        label = use.render(text, True, color)
        screen.blit(label, label.get_rect(**where))

    small = ToonFont(None, 26)
    if not button:
        register((0, 0, WIDTH, HEIGHT), pygame.K_r)
    if score is None:
        write("High scores", title_font, PINK, center=(WIDTH // 2, 65))
    else:
        creator_line(14)
        write("Game over!", title_font, PINK, center=(WIDTH // 2, 55))
        write(f"Your score: {score}    Level: {level_of(score)}", font, (255, 255, 255), center=(WIDTH // 2, 92))
    write("Top scores", font, MINT, center=(WIDTH // 2, 135))
    for row in range(10):
        y = 175 + row * 36
        mine = row == my_place
        glass_button((40, y - 16, WIDTH - 80, 33), "", SUN if mine else PLUM, lit=mine)
        color = SUN if mine else (255, 255, 255)
        write(f"{row + 1}", small, color, midright=(84, y))
        if row < len(ladder):
            entry = ladder[row]
            write(f"{entry['score']}", small, color, midright=(208, y))
            write(f"Lvl {entry['level']}", small, color, midleft=(228, y))
            write(str(entry.get("name") or settings["player_name"])[:12], small, color, midright=(WIDTH - 60, y))
        else:
            write("-", small, (140, 130, 170), midright=(208, y))
    if button:
        glass_button((165, 560, 270, 52), button, MINT, icon=button_icon("ENTER"), lit=True)
        return
    glass_button((90, 560, 200, 52), "restart", MINT, icon=button_icon("R"), lit=True)
    glass_button((310, 560, 200, 52), "hangar", PINK, icon=button_icon("H"), lit=True)


BOSS_FIRST = ["Grim", "Iron", "Solar", "Void", "Frost", "Ember", "Toxic", "Storm", "Lunar", "Crimson",
              "Shadow", "Quartz", "Rust", "Nova", "Hollow", "Thunder", "Amber", "Cobalt", "Dread", "Prism"]
BOSS_LAST = ["Ravager", "Mantis", "Titan", "Hydra", "Warden", "Maw", "Stinger", "Colossus", "Reaper", "Kraken",
             "Sentinel", "Devourer", "Crusher", "Phantom", "Behemoth", "Drake", "Widow", "Goliath", "Oracle"]
BOSS_MOVES = ["weave", "zigzag", "swoop", "hunt", "blink"]


def smooth_grid(grid):
    """Double a letter grid, turning square steps into slopes."""
    wide, tall = len(grid[0]), len(grid)

    def at(x, y):
        return grid[y][x] if 0 <= x < wide and 0 <= y < tall else "."

    out = []
    for y in range(tall):
        top, low = "", ""
        for x in range(wide):
            here, up, down, left, right = at(x, y), at(x, y - 1), at(x, y + 1), at(x - 1, y), at(x + 1, y)
            top += (left if left == up and left != down and up != right else here)
            top += (right if up == right and up != left and right != down else here)
            low += (left if down == left and down != right and left != up else here)
            low += (right if right == down and right != up and down != left else here)
        out += [top, low]
    return out


def make_boss(level):
    """The level number decides the boss's shape, color, name and movement."""
    rng = random.Random(level * 7919)
    color = pygame.Color(0)
    color.hsva = ((level * 67) % 360, 65, 95, 100)
    dark = pygame.Color(0)
    dark.hsva = ((level * 67) % 360, 75, 55, 100)
    half = []
    for y in range(11):  # build the left half, then mirror it
        reach = rng.randint(3, 8) if 2 <= y <= 8 else rng.randint(1, 8)
        row = ["."] * (8 - reach) + ["a" if rng.random() < 0.7 else "b" for _ in range(reach)]
        if rng.random() < 0.3:
            row[rng.randrange(8)] = "b"  # a spike or a notch
        half.append(row)
    for y in (4, 5):  # eyes
        half[y][4:8] = ["b", "w", "w" if y == 4 else "k", "a"]
    half[8][6:8] = ["k", "k"]  # mouth
    grid = ["".join(row + row[::-1]) for row in half]
    grid = smooth_grid(smooth_grid(grid))  # four times as fine, with the stair steps rounded off

    def shaded(x, y):
        letter = grid[y][x]
        if letter not in "ab":
            return letter

        def open_at(dx, dy):
            return not (0 <= x + dx < len(grid[0]) and 0 <= y + dy < len(grid)) or grid[y + dy][x + dx] == "."

        if open_at(0, -1) or open_at(-1, 0) or open_at(0, -2):  # lit from the top left
            return "l" if letter == "a" else "a"
        if open_at(0, 1) or open_at(1, 0) or open_at(0, 3):
            return "b" if letter == "a" else "d"
        if letter == "a" and y % 9 == 0 and y > 22:  # plating lines
            return "b"
        return letter

    art = pixel_sprite(["".join(shaded(x, y) for x in range(len(grid[0]))) for y in range(len(grid))],
                       {"a": color, "b": dark, "w": (255, 255, 255), "k": (25, 12, 40),
                        "l": shade_of(color, 1.55), "d": shade_of(dark, 0.6)})
    health = BOSS_HEALTH + min(level, 45)
    return {"x": WIDTH / 2, "y": -60.0, "side": 1.0, "health": health, "max": health, "t": 0,
            "art": art, "color": color, "move": BOSS_MOVES[(level - 1) % len(BOSS_MOVES)],
            "name": f"{rng.choice(BOSS_FIRST)} {rng.choice(BOSS_LAST)}"}


def move_boss(boss, player_x, slow):
    """Each boss creeps down the screen in its own way."""
    boss["t"] += 1
    t, move = boss["t"], boss["move"]
    boss["y"] += (1.5 if boss["y"] < 130 else BOSS_SPEED) * slow
    if move == "weave":
        boss["x"] += boss["side"] * slow
    elif move == "zigzag":
        boss["x"] += boss["side"] * 2.2 * slow
        if t % 70 == 0:
            boss["side"] *= -1
    elif move == "swoop":
        boss["x"] += boss["side"] * 1.3 * slow
        if boss["y"] > 110:
            boss["y"] += math.sin(t / 28) * 1.4 * slow
    elif move == "hunt":
        boss["x"] += max(-1.1, min(1.1, player_x - boss["x"])) * slow
    elif move == "blink" and t % 150 == 0:
        boss["x"] = random.randint(100, WIDTH - 100)
    if not 80 <= boss["x"] <= WIDTH - 80:
        boss["x"] = max(80, min(WIDTH - 80, boss["x"]))
        boss["side"] *= -1


STORE_X, STORE_Y = WIDTH // 2, 440  # where the trade ship waits inside the wormhole
STORE = [("Extra life", 30), ("Skill point", 40), ("Recharge abilities", 10), ("Rapid laser 20s", 15),
         ("Bigger ammo mags", 35), ("Faster reload", 30)]
STORE_LEVELS = {4: "mags", 5: "reload"}  # upgrades for the ship's guns that can be bought this many times:
STORE_MAX = 3
def draw_trader(t):
    """A travelling shop: a glass dome for the shopkeeper, a striped awning, goods and two thrusters."""
    bob = math.sin(t / 20) * 4

    def paint(art, c):
        def part(color, points):
            points = [(c + x, c + y) for x, y in points]
            plain["polygon"](art, color, points)
            plain["polygon"](art, INK, points, 1)

        hull = (116, 92, 176)
        for side in (-1, 1):  # thrusters and their flames
            flame = 3 + (t // 4 + side) % 3
            art.fill((255, 130, 60), (c + side * 17 - 2, c + 16, 5, flame + 2))
            art.fill((255, 230, 120), (c + side * 17 - 1, c + 16, 3, flame))
            slab(art, (150, 156, 190), c + side * 17 - 4, c + 10, 9, 7)
        part(shade_of(hull, 0.8), [(-26, 0), (-33, 7), (-33, 12), (-24, 10)])  # side fins
        part(shade_of(hull, 0.8), [(25, 0), (32, 7), (32, 12), (23, 10)])
        part(hull, [(-27, -2), (27, -2), (23, 10), (14, 14), (-14, 14), (-23, 10)])
        art.fill(shade_of(hull, 1.35), (c - 25, c - 1, 51, 2))
        art.fill(shade_of(hull, 0.68), (c - 18, c + 10, 37, 2))
        part((110, 225, 255), [(-12, -12), (-9, -20), (-3, -24), (3, -24), (9, -20), (12, -12)])  # dome
        art.fill((215, 250, 255), (c - 7, c - 20, 3, 5))
        slab(art, (90, 200, 130), c - 4, c - 19, 9, 8)  # the shopkeeper
        for x in (-2, 2):
            art.fill((255, 255, 255), (c + x - 1, c - 17, 2, 2))
            art.fill(INK, (c + x, c - 16, 1, 1))
        art.fill(INK, (c - 1, c - 13, 3, 1))
        for i in range(8):  # striped awning with a scalloped edge
            color = (255, 90, 160) if i % 2 == 0 else (250, 248, 255)
            x = c - 24 + i * 6
            art.fill(color, (x, c - 12, 6, 7))
            art.fill(color, (x + 1, c - 5, 4, 2))
            art.fill(shade_of(color, 0.75), (x + 5, c - 12, 1, 7))
        art.fill(INK, (c - 24, c - 13, 48, 1))
        art.fill((38, 24, 66), (c - 22, c - 2, 45, 7))  # the counter
        for i, color in enumerate(((255, 214, 80), (120, 230, 150), (110, 200, 255), (255, 120, 110))):
            slab(art, color, c - 19 + i * 11, c - 1, 6, 6)
            art.fill((255, 255, 255), (c - 18 + i * 11, c, 2, 1))
        slab(art, (186, 150, 100), c - 25, c + 4, 51, 4)
        for i in range(7):  # running lights
            lit = (t // 12 + i) % 3 == 0
            art.fill((255, 240, 150) if lit else (130, 104, 60), (c - 18 + i * 6, c + 11, 2, 2))

    pixel_blit(STORE_X, STORE_Y + bob, 105, paint)
    label = ToonFont(None, 26).render("Trade ship", True, (255, 220, 80))
    screen.blit(label, label.get_rect(center=(STORE_X, STORE_Y - 88 + bob)))


def buy_item(number):
    """Spend credits on one thing from the trade ship. Returns what to tell you."""
    name, price = STORE[number][0], store_price(number)
    upgrade = STORE_LEVELS.get(number)
    if upgrade and extra[upgrade] >= STORE_MAX:
        return f"{name} is fully upgraded"
    if extra["credits"] < price:
        return "Not enough credits"
    extra["credits"] -= price
    if number == 0:
        extra["lives"] += 1
    elif number == 1:
        extra["points"] += 1
    elif number == 2:
        for ability in ABILITIES:
            cooldown[ability] = 0
    elif number == 3:
        warp["rapid"] = 1200
    else:
        extra[upgrade] += 1
        arsenal.fit()  # hands you the new magazine, full
    sfx("power")
    return f"Bought: {name}"


def run_store():
    """The shop screen. Everything waits while you browse. Returns False if the window is closed."""
    behind = screen.copy()
    fingers.clear()
    choice, note = 0, ""
    while True:
        for event in menu_events(len(STORE)):
            if event.type == pygame.QUIT:
                return False
            if event.type == MENU_MOVE:
                choice = (choice + event.step) % len(STORE)
                continue
            if event.type != pygame.KEYDOWN:
                continue
            if event.key in (pygame.K_UP, pygame.K_DOWN):
                choice = (choice + (1 if event.key == pygame.K_DOWN else -1)) % len(STORE)
            elif event.key in (MENU_PICK, pygame.K_RETURN):
                note = buy_item(choice)
            elif pygame.K_1 <= event.key < pygame.K_1 + len(STORE):
                choice = event.key - pygame.K_1
                note = buy_item(choice)
            elif event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
                screen.blit(behind, (0, 0))
                fingers.clear()
                return True
        screen.blit(behind, (0, 0))
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((14, 6, 30, 230))
        screen.blit(shade, (0, 0))

        def write(text, use, color, y):
            label = use.render(text, True, color)
            screen.blit(label, label.get_rect(center=(WIDTH // 2, y)))

        write("Trade ship", title_font, MINT, 90)
        write(f"Credits: {extra['credits']}", font, SUN, 145)
        for row, (name, price) in enumerate(STORE):
            icon = (button_icon("ENTER") if row == choice else "") if pad_in_use() else f"key:{row + 1}"
            register((70, 178 + row * 58, WIDTH - 140, 50), pygame.K_1 + row)
            level = STORE_LEVELS.get(row)
            price = store_price(row)
            tag = price if not level else "MAX" if extra[level] >= STORE_MAX else f"{price}  ({extra[level]}/{STORE_MAX})"
            glass_button((70, 178 + row * 58, WIDTH - 140, 50), f"{name}  -  {tag}",
                         (AQUA, MINT, PINK, SUN, PLUM, AQUA)[row], icon=icon, lit=row == choice, size=30)
        write(note, font, (255, 255, 255), 545)
        write("You get 1 credit for every point", ToonFont(None, 26), (200, 190, 240), 590)
        draw_words(f"[[{'pad:' + button_label('B') if pad_in_use() else 'key:Esc'}]] leave the shop",
                   (WIDTH // 2, 625), use=ToonFont(None, 26))
        pygame.display.flip()
        clock.tick(30)


def new_hole():
    return {"spot": None, "wait": random.randint(450, 800)}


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
artifact_note = 0
hole, infecting = new_hole(), False
rift, voiding = new_rift(), False
# ---- Title screen ----
# our own slanted lettering: each letter is a shape on a grid 6 squares tall, plus an optional hole
RING = [(1.3, 1.3), (2.7, 1.3), (2.7, 4.7), (1.3, 4.7)]
ROUND = [(0.7, 0), (4, 0), (4, 5.3), (3.3, 6), (0, 6), (0, 0.7)]
LETTERS = {
    "E": ([(0, 0), (4.3, -0.3), (4, 1.3), (1.3, 1.3), (1.3, 2.35), (3.5, 2.35), (3.3, 3.65), (1.3, 3.65),
           (1.3, 4.7), (4, 4.7), (3.8, 6), (0, 6.4)], []),
    "T": ([(0, 0), (4.4, -0.4), (4, 1.3), (2.65, 1.3), (2.65, 6.3), (1.35, 6), (1.35, 1.3), (0, 1.3)], []),
    "H": ([(0, 0), (1.3, 0), (1.3, 2.35), (2.7, 2.35), (2.7, 0), (4, -0.3), (4, 6), (2.7, 6.3),
           (2.7, 3.65), (1.3, 3.65), (1.3, 6), (0, 6)], []),
    "M": ([(0, 0), (1.2, 0), (2, 2), (2.8, 0), (4, -0.3), (4, 6), (2.8, 6.3), (2.8, 2.7), (2, 4.4),
           (1.2, 2.7), (1.2, 6), (0, 6)], []),
    "V": ([(0, 0), (1.3, 0), (2.1, 3.9), (2.9, 0), (4.3, -0.4), (2.7, 6), (1.3, 6)], []),
    "O": (ROUND, RING),
    "I": ([(0, 0), (1.5, -0.3), (1.5, 6), (0, 6.4)], []),
    "D": ([(0, 0), (3, 0), (4, 1), (4, 5), (3, 6), (0, 6)], RING),
    "S": ([(0.7, 0), (4.3, -0.3), (4, 1.3), (1.3, 1.3), (1.3, 2.35), (4, 2.35), (4, 5.3), (3.3, 6),
           (-0.3, 6.3), (0, 4.7), (2.7, 4.7), (2.7, 3.65), (0, 3.65), (0, 0.7)], []),
    "Q": (ROUND, RING),
    "U": ([(0, 0), (1.3, 0), (1.3, 4.7), (2.7, 4.7), (2.7, 0), (4, 0), (4, 5.3), (3.3, 6), (0.7, 6), (0, 5.3)], []),
    "A": ([(0.7, 0), (3.3, 0), (4, 0.7), (4, 6), (2.7, 6), (2.7, 4.2), (1.3, 4.2), (1.3, 6), (0, 6.4), (0, 0.7)],
          [(1.3, 1.3), (2.7, 1.3), (2.7, 2.9), (1.3, 2.9)]),
    "R": ([(0, 0), (3.3, 0), (4, 0.7), (4, 3), (3.2, 3.7), (4.4, 6.3), (2.9, 6), (1.9, 3.9), (1.3, 3.9),
           (1.3, 6), (0, 6.4)], [(1.3, 1.3), (2.7, 1.3), (2.7, 2.6), (1.3, 2.6)]),
    "N": ([(0, -0.3), (1.4, 0), (2.7, 3), (2.7, 0), (4, 0), (4, 6.3), (2.7, 6), (1.3, 3), (1.3, 6), (0, 6)], []),
}


def make_word(word, size):
    """Draw a word with a green face, a pink shaded side and a black outline."""
    wide = {letter: 1.5 if letter == "I" else 4 for letter in word}
    total = sum(wide.values()) + 0.45 * (len(word) - 1) + 3
    face = pygame.Surface((int(total * size) + 30, int(8 * size) + 30), pygame.SRCALPHA)
    x = 0.3
    for letter in word:
        shape, hole = LETTERS[letter]

        def place(points):  # lean the letter to the right
            return [(15 + (x + px + (6 - py) * 0.28) * size, 15 + (py + 0.6) * size) for px, py in points]

        pygame.draw.polygon(face, (255, 255, 255), place(shape))
        if hole:
            pygame.draw.polygon(face, (0, 0, 0, 0), place(hole))
        if letter == "Q":
            pygame.draw.polygon(face, (255, 255, 255), place([(2.1, 3.8), (3.4, 3.8), (5, 6.9), (3.5, 6.3)]))
        x += wide[letter] + 0.45
    mask = pygame.mask.from_surface(face)
    colors = pygame.Surface(face.get_size(), pygame.SRCALPHA)
    top, middle, bottom = (210, 255, 150), (70, 235, 60), (15, 150, 55)
    for y in range(face.get_height()):  # shading from light to deep purple
        k = min(1, max(0, (y - 15) / (7 * size)))
        a, b, f = (top, middle, k * 2) if k < 0.5 else (middle, bottom, k * 2 - 1)
        pygame.draw.line(colors, [int(a[i] + (b[i] - a[i]) * f) for i in range(3)], (0, y), (face.get_width(), y))
    art = pygame.Surface((face.get_width() + 20, face.get_height() + 20), pygame.SRCALPHA)
    side = max(5, size // 2)
    black = mask.to_surface(setcolor=(0, 0, 0, 255), unsetcolor=(0, 0, 0, 0))
    for step in (side, side // 2, 0):  # black outline around the face and its side
        for dx, dy in pygame.math.Vector2(1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, -.7), (.7, -.7), (-.7, .7):
            art.blit(black, (dx * 5 - step // 2 + 10, dy * 5 + step + 2))
    shadow = mask.to_surface(setcolor=(235, 40, 150, 255), unsetcolor=(0, 0, 0, 0))
    for step in range(side, 0, -1):
        art.blit(shadow, (10 - step // 2, step + 2))
    art.blit(mask.to_surface(setsurface=colors, unsetcolor=(0, 0, 0, 0)), (10, 2))
    for part in mask.connected_components():
        edge = part.outline()
        pygame.draw.lines(art, (0, 0, 0), True, [(px + 10, py + 2) for px, py in edge], 2) if len(edge) > 2 else None
    return art


class LazyFrames:
    """The title footage, unpacked only as each picture is shown, to start fast and save memory."""
    def __init__(self, path):
        self.pack = zipfile.ZipFile(path)
        self.names = sorted(self.pack.namelist())
        self.ready = {}

    def __len__(self):
        return len(self.names)

    def __getitem__(self, number):
        name = self.names[number]
        if name not in self.ready:
            if len(self.ready) > 8:
                del self.ready[next(iter(self.ready))]
            picture = pygame.image.load(io.BytesIO(self.pack.read(name)), name).convert()
            self.ready[name] = pygame.transform.scale(picture, (WIDTH, HEIGHT))
        return self.ready[name]


def load_preview():
    """Gameplay pictures from intro_video.dat, or an empty list if the file is not there."""
    try:
        if ON_PHONE:
            return LazyFrames(os.path.join(GAME_FOLDER, "intro_video.dat"))
        with zipfile.ZipFile(os.path.join(GAME_FOLDER, "intro_video.dat")) as pack:
            return [pygame.transform.scale(
                pygame.image.load(io.BytesIO(pack.read(name)), name).convert(), (WIDTH, HEIGHT))
                for name in sorted(pack.namelist())]
    except (OSError, zipfile.BadZipFile, pygame.error):
        return []


def device_prompt(blink):
    """The bottom of the title screen, matched to whatever you are playing with."""
    device = pad_type() if pad_in_use() else "Touch" if touch_mode() else "PC"
    accent = {"PlayStation": (90, 150, 255), "Xbox": (90, 220, 90), "Generic": (255, 210, 80),
              "Touch": (255, 120, 200), "PC": (200, 200, 230)}[device]
    panel = pygame.Rect(60, HEIGHT - 160, WIDTH - 120, 140)
    small = ToonFont(None, 26)

    def write(text, font, color, **where):
        label = font.render(text, True, color)
        screen.blit(label, label.get_rect(**where))

    name = {"PlayStation": "PlayStation controller", "Xbox": "Xbox controller", "Generic": "Controller",
            "Touch": "Touchscreen", "PC": "PC keyboard"}[device]
    write(name, small, accent, center=(WIDTH // 2, panel.y + 18))
    if device == "PC":
        words, icon = "to start", "key:Enter"
    elif device == "Touch":
        words, icon = "to start", "key:OK"
    else:
        words, icon = "to start", button_icon("ENTER", True)
    glass_button((150, panel.y + 34, WIDTH - 300, 60), words, accent, icon=icon, lit=blink, size=36)
    if device == "PC":
        help_text = "[[key:W]][[key:A]][[key:S]][[key:D]] move    [[key:Space]] fire    [[key:Esc]] settings"
    elif device == "Touch":
        help_text = "[[key:Arrows]] move    [[key:FIRE]] shoot    [[key:SET]] settings"
    else:
        help_text = f"Stick: move    [[pad:{button_label('A')}]] fire    [[pad:{button_label('Start')}]] settings"
    draw_words(help_text, (WIDTH // 2, panel.y + 114), (220, 220, 240), small)


def big_sprite(art):
    """Give a small drawing the sprites' dark outline, then blow it up into square pixels."""
    ink = pygame.mask.from_surface(art).to_surface(setcolor=INK, unsetcolor=(0, 0, 0, 0))
    rim = pygame.mask.from_surface(art).to_surface(setcolor=(176, 138, 220), unsetcolor=(0, 0, 0, 0))
    edged = pygame.Surface((art.get_width() + 4, art.get_height() + 4), pygame.SRCALPHA)
    for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2), (1, 1), (-1, -1), (1, -1), (-1, 1)):
        edged.blit(rim, (2 + dx, 2 + dy))  # a pale edge, so the black shows against the night
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        edged.blit(ink, (2 + dx, 2 + dy))
    edged.blit(art, (2, 2))
    return pygame.transform.scale(edged, (edged.get_width() * 4.6, edged.get_height() * 4.6))


def sleeping_dragon(breath):
    """Our pink, black and green dragon, curled up with its chin on its paws. breath is 0 or 1."""
    art = pygame.Surface((64, 34), pygame.SRCALPHA)
    pink, black, green, deep = (240, 70, 165), (40, 30, 50), (80, 225, 100), (38, 140, 70)
    oval, poly, line = plain["ellipse"], plain["polygon"], pygame.draw.line
    for points, color, thick in (([(44, 27), (55, 29), (61, 25)], black, 5), ([(55, 29), (61, 25), (60, 20)], black, 3)):
        pygame.draw.lines(art, color, False, points, thick)  # the tail curls round
    poly(art, pink, [(59, 21), (63, 17), (63, 23)])
    oval(art, black, (18, 13 - breath, 34, 20 + breath))  # body
    for x, y in ((24, 15), (30, 13), (36, 13), (42, 15)):
        poly(art, green, [(x, y - breath), (x + 3, y - 5 - breath), (x + 6, y - breath)])
    poly(art, deep, [(28, 20 - breath), (46, 7 - breath), (54, 22), (48, 19), (43, 24), (38, 20), (33, 25)])
    poly(art, green, [(30, 19 - breath), (45, 9 - breath), (43, 19), (38, 17), (34, 21)])
    line(art, pink, (28, 20 - breath), (46, 7 - breath), 2)  # folded wing
    for x in range(26, 46, 4):
        art.fill(pink, (x, 28, 3, 2))  # belly plates
    face = (84, 58, 108)  # a shade lighter than the body, so the head reads on its own
    for x in (14, 20):
        poly(art, INK, [(x - 1, 21), (x + 10, 8), (x + 7, 23)])
        poly(art, pink, [(x, 20), (x + 8, 11), (x + 5, 22)])  # horns
    for box in ((5, 17, 20, 16), (0, 23, 15, 10)):  # skull and snout, ringed in ink
        oval(art, INK, (box[0] - 1, box[1] - 1, box[2] + 2, box[3] + 2))
    oval(art, face, (5, 17, 20, 16))
    oval(art, face, (0, 23, 15, 10))
    poly(art, green, [(8, 19), (11, 14), (14, 18)])
    poly(art, green, [(19, 22), (26, 21), (21, 25)])  # ear frill
    line(art, green, (9, 22), (15, 23), 2)  # brow
    line(art, INK, (9, 25), (11, 26), 1)  # shut eye
    line(art, INK, (11, 26), (14, 25), 1)
    art.fill(INK, (2, 26, 2, 2))  # nostril
    line(art, pink, (1, 30), (12, 30), 1)  # mouth
    art.fill((245, 245, 235), (4, 31, 1, 2))  # one little fang
    oval(art, green, (14, 28, 10, 6))  # paw
    art.fill(deep, (17, 32, 1, 2))
    art.fill(deep, (20, 32, 1, 2))
    return big_sprite(art)


def sleeping_monk(breath):
    """A monk in black robes with a big round afro, dozing where he sits."""
    art = pygame.Surface((28, 34), pygame.SRCALPHA)
    robe, fold, light = (34, 28, 46), (16, 12, 24), (82, 70, 108)
    skin, shade, shine = (146, 92, 62), (106, 64, 44), (174, 116, 80)
    hair, curl = (40, 26, 24), (84, 58, 48)
    oval, poly, line = plain["ellipse"], plain["polygon"], pygame.draw.line
    oval(art, robe, (2, 24, 25, 9))  # crossed legs
    poly(art, robe, [(8, 17 - breath), (20, 17 - breath), (24, 28), (4, 28)])
    line(art, light, (8, 19), (6, 27), 1)
    line(art, fold, (14, 18), (12, 27), 2)
    line(art, light, (15, 17 - breath), (20, 26), 1)
    oval(art, skin, (11, 25, 7, 4))  # folded hands
    line(art, shade, (14, 25), (14, 28), 1)
    oval(art, hair, (3, breath, 21, 17))  # the afro, behind the face
    for x, y in ((3, 5), (4, 2), (8, 0), (13, 0), (18, 1), (21, 4), (22, 9), (4, 11), (20, 12)):
        oval(art, hair, (x - 1, y + breath, 5, 5))  # a bumpy edge
    for x, y in ((7, 3), (11, 2), (16, 3), (20, 6), (5, 7), (13, 4), (9, 5), (18, 8), (6, 11)):
        art.fill(curl, (x, y + breath, 1, 1))
    oval(art, skin, (8, 7 + breath, 11, 12))  # bowed face
    art.fill(shine, (10, 9 + breath, 3, 1))
    line(art, fold, (10, 12 + breath), (12, 12 + breath), 1)  # shut eyes
    line(art, fold, (15, 12 + breath), (17, 12 + breath), 1)
    art.fill(shade, (13, 14 + breath, 2, 1))
    line(art, shade, (12, 16 + breath), (15, 16 + breath), 1)
    for x in (7, 19):
        art.fill(shade, (x, 12 + breath, 1, 3))  # ears
    return big_sprite(art)


def shadow_form(image, foot, floor, age, fade):
    """Rise out of the letters as a wavering shadow with smoke, then turn solid. age counts frames."""
    rise = min(1.0, age / 50)
    solid = max(0.0, min(1.0, (age - 55) / 45))  # colour comes through once it has risen
    box = image.get_rect(midbottom=(foot, floor + int(34 * (1 - rise) ** 2)))
    smoke = 1 - solid * 0.8
    dice = random.Random(foot)
    for _ in range(34):  # square wisps of smoke curling upward
        start, speed, reach = dice.random(), dice.uniform(0.008, 0.016), dice.uniform(-0.55, 0.55)
        k = (start + age * speed) % 1
        size = 4 * max(1, round((1 - k) * 4))
        puff = pygame.Surface((size, size), pygame.SRCALPHA)
        puff.fill((*dice.choice(((20, 6, 34), (62, 28, 96), (110, 70, 160))), int(210 * (1 - k) * rise * smoke * fade)))
        screen.blit(puff, (foot + reach * box.width + math.sin(age / 9 + start * 9) * 10, floor - 8 - k * box.height))
    shade = pygame.mask.from_surface(image).to_surface(setcolor=(24, 8, 40, 255), unsetcolor=(0, 0, 0, 0))
    edge = pygame.mask.from_surface(image).to_surface(setcolor=(122, 74, 180, 255), unsetcolor=(0, 0, 0, 0))
    wave = 14 * (1 - solid)
    for part, shift, light in ((edge, -5, 170), (edge, 5, 170), (shade, 0, 235)):
        part.set_alpha(int(light * rise * (1 - solid) * fade))
        for y in range(0, box.height, 5):  # thin slices that sway, like something not quite there
            screen.blit(part, (box.x + shift + math.sin(age / 6 + y / 17) * wave, box.y + y), (0, y, box.width, 5))
    image.set_alpha(int(255 * solid * fade))
    screen.blit(image, box)


def splash():
    """The maker's card. The void monster speaks DETH MEDIA, then two sleepers turn up on top of it.
    Any key or click skips it."""
    words = (make_word("DETH", 22), make_word("MEDIA", 18))
    homes = ((WIDTH // 2, 290), (WIDTH // 2, 440))
    roof = homes[0][1] - words[0].get_height() // 2 + words[0].get_bounding_rect().top + 14
    stars = [[random.randrange(WIDTH), random.randrange(HEIGHT), random.randint(1, 3)] for _ in range(70)]
    spoken, arrive = 70, 172  # the sleepers turn up half a second after the words are out (at 142)
    sfx("missile")
    began = pygame.time.get_ticks()
    t = -1
    while t < 419:  # seven seconds; on a phone half that, however slowly it draws
        t = min(419, (pygame.time.get_ticks() - began) * 120 // 1000) if ON_PHONE else t + 1
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if t > 20 and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return True
        screen.fill((12, 4, 28))
        for star in stars:
            star[1] = (star[1] + star[2]) % HEIGHT
            pygame.draw.circle(screen, (150, 120, 220), star[:2], star[2])
        opening = max(0.0, min(1.0, t / 24, (200 - t) / 30))  # the void tears open, and shuts behind the monster
        out_of_it = max(0.0, min(1.0, (t - 18) / 36)) - max(0.0, min(1.0, (t - 140) / 34))
        if opening:
            draw_void_rift(WIDTH // 2, 515, 30 + 200 * opening, t)
        if out_of_it > 0:
            gape = max(0.0, min(1.0, (t - 46) / 18, (156 - t) / 20))
            size = out_of_it * out_of_it * (3 - 2 * out_of_it)
            draw_rift_maw(WIDTH // 2, 515 + 25 * size, 0.08 + 0.92 * size, gape, t)
        pixelize(screen)
        own_pixels.append(1)  # the words and sleepers go on afterwards
        fade = max(0.0, min(1.0, (420 - t) / 36))
        for i, (word, home) in enumerate(zip(words, homes)):
            out = max(0.0, min(1.0, (t - spoken - i * 22) / 50))
            if not out:
                continue
            ease = 1 - (1 - out) ** 3
            size = (max(1, int(word.get_width() * (0.08 + 0.92 * ease))),
                    max(1, int(word.get_height() * (0.08 + 0.92 * ease))))
            image = pygame.transform.smoothscale(word, size)
            image.set_alpha(int(255 * fade))
            where = (WIDTH // 2, 570 + (home[1] - 570) * ease - math.sin(out * math.pi) * 40)
            screen.blit(image, image.get_rect(center=where))
        if t >= arrive:
            breath = (t // 45) % 2
            light = int(255 * max(0.0, min(fade, (t - arrive - 80) / 20)))  # the Z's wait until they are solid
            for image, foot in ((sleeping_dragon(breath), 222), (sleeping_monk(breath), 434)):
                shadow_form(image, foot, roof + 14, t - arrive, fade)
            for foot, lift in ((96, 108), (446, 138)):
                for k in range(3):
                    age = ((t - arrive) + k * 30) % 90
                    z = pygame.Surface((22, 22), pygame.SRCALPHA)
                    side = 8 + age // 12
                    for color, shift in ((INK, 2), ((150, 255, 170), 0)):
                        pygame.draw.lines(z, color, False, [(2 + shift, 2 + shift), (side + shift, 2 + shift),
                                          (2 + shift, side + shift), (side + shift, side + shift)], 3)
                    z.set_alpha(int(light * (1 - age / 90)))
                    screen.blit(z, (foot + age // 3, roof - lift - age // 2))
        pygame.display.flip()
        clock.tick(60)
    return True


def show_title():
    global on_title
    on_title = True
    combo_held.clear()
    keep_going = title_screen()
    on_title = False
    return keep_going


def title_screen():
    """Play the preview behind the title until you press start. Returns False to quit."""
    screen.fill((12, 4, 28))
    message_line("Loading...", HEIGHT // 2)
    pygame.display.flip()
    frames = load_preview()
    name, second = make_word("VOID", 22), make_word("SQUADRON", 13)
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for y in range(HEIGHT):  # only a light tint behind the title and prompt, so the footage stays vivid
        dim = 70 - y // 5 if y < 340 else y - 560
        pygame.draw.line(shade, (20, 0, 45, max(0, min(90, dim))), (0, y), (WIDTH, y))
    stars = [[random.randrange(WIDTH), random.randrange(HEIGHT), random.randint(1, 4)] for _ in range(90)]
    t = 0
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                sfx("missile")
                title_wall.clear()
                return True
        play_music("calm")
        if frames:  # about 15 pictures a second, with a soft blend between scenes of 60
            number, inside = (t // 4) % len(frames), (t // 4) % 60
            screen.blit(frames[number], (0, 0))
            title_wall[:] = [] if ON_PHONE else [frames[(number + ahead) % len(frames)] for ahead in (120, 240)]
            if inside < 8 and t // 4 >= 60:
                old = frames[number - inside - 1]
                old.set_alpha(255 - inside * 32)
                screen.blit(old, (0, 0))
                old.set_alpha(None)
        else:
            screen.fill((12, 4, 28))
            for star in stars:
                star[1] = (star[1] + star[2]) % HEIGHT
                pygame.draw.circle(screen, (190, 160, 255), star[:2], star[2] // 2 + 1)
        screen.blit(shade, (0, 0))
        device_prompt(t % 60 < 42)
        register((0, 0, WIDTH, HEIGHT), pygame.K_RETURN)
        pixelize(screen)
        own_pixels.append(1)  # the title goes on afterwards, so it keeps its own smooth look
        bob = math.sin(t / 35) * 4
        screen.blit(name, name.get_rect(midtop=(WIDTH // 2, 18 + bob)))
        screen.blit(second, second.get_rect(midtop=(WIDTH // 2, 172 + bob)))
        t += 1
        pygame.display.flip()
        clock.tick(60)


in_hangar = True
arsenal, slugs, trigger_pressed = Firearm(), [], False  # your gun and its bullets in flight
make_audio()
apply_audio()
last_score = 0
beam_target = None
blown_up = False
ladder, my_place = None, None
slow = 1  # enemy speed multiplier, lowered by the Slow ability
current_sector = 0
running = splash() and show_title()

# 2. The game loop: input, update, draw
while running:
    try:
        # --- Input ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if in_hangar:
                if event.type == pygame.KEYDOWN:
                    for key, part, options in ((pygame.K_1, "hull", HULLS),
                                               (pygame.K_2, "color", COLORS),
                                               (pygame.K_3, "engine", ENGINES),
                                               (pygame.K_4, "pilot", PILOTS),
                                               (pygame.K_6, "gun", GUNS),
                                               (pygame.K_7, "mod", GUN_MODS),
                                               (pygame.K_8, "beam", BEAM_COLORS),
                                               (pygame.K_9, "hand", GUNS)):
                        if event.key == key:
                            ship[part] = (ship[part] + 1) % len(options)
                    if event.key == pygame.K_RETURN:
                        in_hangar = False
                    saved = load_save() if event.key == pygame.K_5 else None
                    if saved:  # pick the run up at its last boss battle
                        player_x, shots, blobs, score, game_over = reset()
                        score = last_score = saved["score"]
                        next_boss, boss, missiles, velocity = saved["next_boss"], None, [], 0.0
                        extra = dict(new_extra(), **saved["extra"])
                        extra["skills"] = set(extra["skills"])
                        ship.update(saved["ship"])
                        warp = new_warp()
                        hole, infecting = new_hole(), False
                        rift, voiding = new_rift(), False
                        beacon, beacon_wait, landing = None, 1500, False
                        shown_level, banner_time = level_of(score), 0
                        current_sector = sector_number(score)
                        for name in ABILITIES:
                            active[name] = cooldown[name] = 0
                        in_hangar = False
                continue  # ignore game controls while in the hangar
            if event.type == pygame.KEYDOWN and event.key == pygame.K_t and not game_over and not warp["mode"]:
                extra["open"] = not extra["open"]
                continue
            if extra["open"]:
                if event.type == pygame.KEYDOWN and pygame.K_1 <= event.key <= pygame.K_9:
                    buy(event.key - pygame.K_0 + extra["page"] * 9, score)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                    extra["page"] = (extra["page"] + 1) % TREE_PAGES
                    tree_cursor = min(tree_cursor, tree_columns() * 3 - 1)
                continue  # the battle is paused
            if event.type == pygame.KEYDOWN and event.key == pygame.K_h and game_over:
                in_hangar = True
                player_x, shots, blobs, score, game_over = reset()
                velocity = 0.0
                shown_level, banner_time = 1, 0
                boss, missiles, next_boss = None, [], BOSS_EVERY
                warp = new_warp()
                hole, infecting = new_hole(), False
                rift, voiding = new_rift(), False
                extra = new_extra()
                beacon, beacon_wait, landing = None, 1500, False
                for name in ABILITIES:
                    active[name] = cooldown[name] = 0
            if warp["mode"] in ("enter", "leave"):
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    warp["timer"] = 180  # skip the cut scene
                continue
            if (event.type == pygame.KEYDOWN and warp["mode"] == "bonus" and event.key == pygame.K_UP
                    and abs(player_x - STORE_X) < 70):
                if not run_store():
                    running = False
                velocity = 0.0
                continue
            if warp["mode"] == "bonus" and not game_over and (
                    (event.type == pygame.KEYDOWN and event.key in (pygame.K_e, pygame.K_g))
                    or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                        and WARP_OUT_BUTTON.collidepoint(to_game(*event.pos)))):
                warp.update(mode="leave", timer=0)
                shots = []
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
            if (event.type == pygame.KEYDOWN and event.key == pygame.K_UP and not game_over
                    and not warp["mode"] and rift["spot"] and abs(player_x - rift["spot"][0]) < 60):
                voiding = True
            if (event.type == pygame.KEYDOWN and event.key == pygame.K_UP and not game_over
                    and not warp["mode"] and hole["spot"] and abs(player_x - hole["spot"][0]) < 60):
                infecting = True
            if not game_over and not warp["mode"] and (
                    (event.type == pygame.KEYDOWN and event.key == pygame.K_k)
                    or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                        and SHOW_BUTTONS and SAVE_BUTTON.collidepoint(to_game(*event.pos)))):
                sleep_requested = True
            if extra["artifacts"] >= ARTIFACTS_NEEDED and not game_over and not warp["mode"] and (
                    (event.type == pygame.KEYDOWN and event.key == pygame.K_g)
                    or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                        and STARBREAKER_BUTTON.collidepoint(to_game(*event.pos)))):
                starbreaker_requested = True
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and not game_over and ship["gun"]:
                    trigger_pressed = True
                if event.key == pygame.K_r and not game_over and ship["gun"]:
                    arsenal.reload()
                if event.key == pygame.K_SPACE and not game_over and not ship["gun"]:
                    wait = 9 if warp["rapid"] else BEAM_GAP - (6 if 1 in extra["skills"] else 0)
                    wait = int(wait * GUN_MODS[ship["mod"]][4])
                    if not shots or shots[0][1] <= BEAM_TIME - wait:
                        # each beam is [lean, time left]
                        leans = [-0.25, 0, 0.25] if active["Z Triple"] else [0]
                        # aim assist: bend the beam onto the closest enemy that is almost in line
                        nose = HEIGHT - 70
                        near = [e for e in ([boss] if boss else blobs)
                                if 0 < e["y"] < nose - 30 and abs(e["x"] - player_x) < AIM_ASSIST]
                        beam_target = None
                        pointed = under_cursor(player_x, [boss] if boss else blobs) if mouse_mode else None
                        if pointed:
                            near = [pointed]
                        if near:
                            e = max(near, key=lambda e: e["y"])
                            beam_target = (e["x"], e["y"])
                            aim = (e["x"] - player_x) / (nose - e["y"])
                            leans = [lean + aim for lean in leans]
                        shots = [[lean, BEAM_TIME] for lean in leans]
                        sfx("laser")
                if event.type == pygame.KEYDOWN and not game_over:
                    for name, ability in ABILITIES.items():
                        if event.key == ability["key"] and cooldown[name] == 0:
                            active[name] = int(ability["lasts"] * (1.5 if 5 in extra["skills"] else 1))
                            cooldown[name] = int(ability["recharge"] * (0.75 if 4 in extra["skills"] else 1))
                            if name == "C Shield" and 33 in extra["skills"]:
                                active[name] = int(active[name] * 1.5)
                            if name == "B Missile" and 37 in extra["skills"]:
                                cooldown[name] = int(cooldown[name] * 0.75)
                            if name == "V Light" and 38 in extra["skills"]:
                                active[name] = int(active[name] * 1.5)
                            if CHARGE_SKILLS.get(name) in extra["skills"]:
                                cooldown[name] = int(cooldown[name] * 0.75)
                            if name in LASTING_SKILLS and LASTING_SKILLS[name][0] in extra["skills"]:
                                active[name] = int(active[name] * LASTING_SKILLS[name][1])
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
                    hole, infecting = new_hole(), False
                    rift, voiding = new_rift(), False
                    extra = new_extra()
                    beacon, beacon_wait, landing = None, 1500, False
                    for name in ABILITIES:
                        active[name] = cooldown[name] = 0

        # --- your gun: pull the trigger, move the bullets ---
        if in_hangar:
            slugs.clear()
            arsenal.refill()
        elif game_over or warp["mode"] not in (None, "bonus"):
            slugs.clear()
        elif ship["gun"] and not extra["open"]:
            aim_up = -math.pi / 2
            pointed = under_cursor(player_x, [boss] if boss else blobs) if mouse_mode and not warp["mode"] else None
            if pointed:
                aim_up = math.atan2(pointed["y"] - (HEIGHT - 70), pointed["x"] - player_x)
            fired = arsenal.step(trigger_pressed, pygame.key.get_pressed()[pygame.K_SPACE], player_x, HEIGHT - 70,
                                 aim_up, (0.5 if warp["rapid"] else 1) * (0.75 if 1 in extra["skills"] else 1))
            if fired and active["Z Triple"]:  # two extra shots, angled out
                fired += [bullet(player_x, HEIGHT - 70, aim_up + lean, GUNS[ship["gun"]]["speed"], GUNS[ship["gun"]])
                          for lean in (-0.25, 0.25)]
            if active["N Clone"]:
                fired += [dict(b, x=WIDTH - b["x"], vx=-b["vx"], hit=[]) for b in fired]
            slugs += fired
            fly(slugs, arsenal.booms)
        trigger_pressed = False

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
                            boss["health"] -= (4 if 16 in extra["skills"] else 2) + (55 in extra["skills"])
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
                move_boss(boss, player_x, slow * (0.75 if 31 in extra["skills"] else 1)
                          * (0.5 if 48 in extra["skills"] and active["X Slow"] else 1))
                harder = (1.2 if 60 in extra["skills"] else 1) * (1.25 if 45 in extra["skills"] and active["Z Triple"] else 1)
                up = HEIGHT - 70 - boss["y"]
                for lean, time_left in shots:
                    if time_left == BEAM_TIME - 1 and min(abs(boss["x"] - gx - lean * up) for gx in gun_positions()) < 65:
                        boss["health"] -= (2 if 2 in extra["skills"] else 1) * (1.5 if 30 in extra["skills"] else 1) * harder
                wide = 75 if 3 in extra["skills"] else 62
                boss["health"] -= (2 if 2 in extra["skills"] else 1) * (1.5 if 30 in extra["skills"] else 1) * harder * shot_boss(
                    slugs, arsenal.booms, lambda b: near_path(b, boss["x"], boss["y"], wide + b["blast"] // 4))
                if active["V Light"] and abs(boss["x"] - player_x) < (140 if 39 in extra["skills"] else 110):
                    boss["health"] -= (0.24 if 17 in extra["skills"] else 0.12) * (1.5 if 53 in extra["skills"] else 1)
                if boss["y"] > HEIGHT - 110:
                    if active["C Shield"]:
                        boss["y"] = 130  # the shield shoves it back
                        active["C Shield"] = 0
                    else:
                        game_over = True
                if boss["health"] <= 0:
                    boss = None
                    extra["credits"] += (30 if 36 in extra["skills"] else 0) + (30 if 61 in extra["skills"] else 0)
                    for number, name in ((51, "C Shield"), (54, "V Light"), (56, "B Missile")):
                        if number in extra["skills"]:  # ready again after a boss
                            cooldown[name] = 0
                    score = max(score + POINTS_PER_LEVEL - BOSS_AT, next_boss * POINTS_PER_LEVEL)  # on to the next level
                    next_boss = min(MAX_LEVEL, -(-level_of(score) // BOSS_EVERY) * BOSS_EVERY)  # the next 3rd level

        while score >= extra["next_life"]:
            extra["lives"] += 1
            extra["next_life"] += (40 if 9 in extra["skills"] else LIFE_EVERY) - (5 if 66 in extra["skills"] else 0)

        if not game_over:
            blown_up = False
        elif not blown_up:  # explode once, whether or not a spare life saves you
            blown_up = True
            if not explode(WIDTH // 2, 430):
                break

        if game_over and (warp["spare"] or extra["lives"]):  # use up a life
            if warp["spare"]:
                warp["spare"] = 0
            else:
                extra["lives"] -= 1
            game_over = False
            if 32 in extra["skills"]:  # safe return: you come back with your shield up
                active["C Shield"] = ABILITIES["C Shield"]["lasts"]
            sfx("hurt")
            blobs = [new_blob() for _ in range(5)]
            if boss:
                boss["y"] = 130

        play_music("calm" if in_hangar or warp["mode"] or extra["open"] else "boss" if boss else "battle")
        if score > last_score:
            extra["credits"] += score - last_score
            if 35 in extra["skills"]:  # half as much again
                extra["credits"] += score // 2 - last_score // 2
            if 62 in extra["skills"]:
                extra["credits"] += score // 4 - last_score // 4
            add_score(score, PILOTS[ship["pilot"]][0], extra["run"])  # auto-save the top scores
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
                    warp.update(mode="bonus", timer=0, message="",
                                items=[{"kind": k, "x": 120 + i * 180 + random.randint(-40, 40),
                                        "y": random.randint(120, 350), "found": False}
                                       for i, k in enumerate(kinds)])
            elif warp["mode"] == "leave":
                draw_cutscene(warp["timer"], "Returning to battle...")
                if warp["timer"] >= 180:
                    warp.update(mode=None, wait=1800)
            else:
                keys = steer(pygame.key.get_pressed(), player_x)
                velocity += (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * ENGINES[ship["engine"]][1]
                velocity *= ENGINES[ship["engine"]][2]
                player_x = max(25, min(WIDTH - 25, player_x + velocity))
                space_backdrop((30, 5, 50))
                draw_portal(WIDTH // 2, 250, 260, warp["timer"])
                draw_trader(warp["timer"])
                if abs(player_x - STORE_X) < 70:
                    button_prompt("UP", "to shop", (STORE_X, STORE_Y + 62), (255, 255, 255))
                for item in warp["items"][:]:
                    if not item["found"]:
                        if any(t > 0 and abs(item["x"] - player_x - lean * (HEIGHT - 70 - item["y"])) < 30
                               for lean, t in shots) or any(near_path(b, item["x"], item["y"], 30) for b in slugs):
                            item["found"] = True
                        elif warp["timer"] % 90 < 10:  # a faint glint gives a clue
                            draw_star(item["x"], item["y"], 2, (255, 255, 255))
                        continue
                    item["y"] += 2.5
                    draw_orb(item["x"], item["y"], 18, (255, 200, 60))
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
                        pixel_beam([(player_x, HEIGHT - 70), (player_x + shot[0] * (HEIGHT - 70), 0)], BEAM_COLORS[ship["beam"]][1])
                    shot[1] -= 1
                shots = [b for b in shots if b[1] > BEAM_TIME - 45]
                for b in slugs:
                    pixel_shot(b["x"], b["y"], BEAM_COLORS[ship["beam"]][1], 6 if GUNS[ship["gun"]]["pellets"] > 1 else 9)
                draw_booms(arsenal.booms)
                for x, y, left in impacts:
                    draw_impact(x, y, left)
                if arsenal.flash == 4:
                    muzzle(ship["gun"], player_x, HEIGHT - 75, 0, -1)
                draw_effects()
                shake_screen()
                if ship["gun"]:
                    message_line(arsenal.status(), HEIGHT - 110)
                draw_ship(int(player_x), HEIGHT - 35)
                icon = ("pad:" + ("R3" if pad_type() != "Xbox" else "RS")) if pad_in_use() else "key:" + key_name("E")
                glass_button(WARP_OUT_BUTTON, "Warp out", MINT, size=28, lit=True, icon=icon)
                for row, text in enumerate((warp["message"], f"Credits: {extra['credits']}")):
                    screen.blit(font.render(text, True, (255, 255, 255)), (10, 10 + row * 28))
            pygame.display.flip()
            clock.tick(60)
            continue

        if sector_number(score) != current_sector:  # a new section of space
            arriving = sector_number(score) > current_sector  # not after a restart
            current_sector = sector_number(score)
            if arriving:
                play_music("calm")
                shots, missiles, velocity = [], [], 0.0

        if sleep_requested:  # save, then off to bed
            sleep_requested = False
            if not game_over and not warp["mode"]:
                if not run_sleep(save_run(score, next_boss)):
                    break
                saved_note = 0
                if sleep_to_settings and not settings_menu():
                    break
            sleep_to_settings = False

        if infecting:  # pulled into a dark hole
            prize = run_dark_hole(level_of(score))
            if prize is None:
                break
            if prize < 0:  # died in the dark hole: start over
                lost_for_good("the dark hole")
            else:
                extra["lives"] += prize
            infecting, hole = False, new_hole()
            shots, velocity = [], 0.0

        if voiding:  # through the rift
            prize = run_void(level_of(score))
            if prize is None:
                break
            if prize < 0:  # died in the void: start over
                lost_for_good("the void")
            else:
                extra["lives"] += prize
            voiding, rift = False, new_rift()
            shots, velocity = [], 0.0

        if landing:  # the space battle waits while you explore
            prize = run_surface(score)
            if prize is None:
                break
            extra["lives"] += prize
            if prize > 0 and 42 in extra["skills"]:  # loot finder
                extra["credits"] += 30
            landing, beacon, beacon_wait = False, None, 2400
            shots, velocity = [], 0.0
            if prize > 0:  # the chest also held an artifact piece
                extra["artifacts"] += 1  # they stack up until you use them
                artifact_note = 180

        if starbreaker_requested:  # you chose to transform and clear the level
            starbreaker_requested = False
            if extra["artifacts"] >= ARTIFACTS_NEEDED and not game_over and not warp["mode"]:
                cleared = level_of(score)
                if not run_starbreaker(cleared):
                    break
                extra["artifacts"], artifact_note = extra["artifacts"] - ARTIFACTS_NEEDED, 0
                score = max(score, min(MAX_LEVEL - 1, cleared) * POINTS_PER_LEVEL)
                next_boss = min(MAX_LEVEL, -(-level_of(score) // BOSS_EVERY) * BOSS_EVERY)
                boss, missiles, shots = None, [], []
                blobs = [new_blob() for _ in range(5)]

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

        # --- A dark hole turns up at random ---
        if not game_over:
            if hole["spot"]:
                hole["spot"][1] += 0.6
                if hole["spot"][1] > HEIGHT:
                    hole = new_hole()
            elif boss is None:
                hole["wait"] = max(0, hole["wait"] - 1)  # counts down even while something else is in view
                if not hole["wait"] and not warp["portal"] and not beacon and not rift["spot"]:
                    hole["spot"] = [random.randint(90, WIDTH - 90), -50]

        # --- So does a rift into the void ---
        if not game_over:
            if rift["spot"]:
                rift["spot"][1] += 0.6
                if rift["spot"][1] > HEIGHT:
                    rift = new_rift()
            elif boss is None:
                rift["wait"] = max(0, rift["wait"] - 1)  # counts down even while something else is in view
                if not rift["wait"] and not warp["portal"] and not beacon and not hole["spot"]:
                    rift["spot"] = [random.randint(90, WIDTH - 90), -50]

        # --- A wormhole opens now and then ---
        if not game_over:
            warp["rapid"] = max(0, warp["rapid"] - 1)
            if warp["portal"]:
                warp["portal"][1] += 0.6
                if warp["portal"][1] > HEIGHT:
                    warp.update(portal=None, wait=1800)
            elif boss is None and not hole["spot"] and not rift["spot"]:
                warp["wait"] -= 1
                if warp["wait"] <= 0:
                    warp["portal"] = [random.randint(80, WIDTH - 80), -50]

        # --- Update ---
        if not game_over:
            keys = steer(pygame.key.get_pressed(), player_x)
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
            shots = [s for s in shots if s[1] > BEAM_TIME - 45]

            level = level_of(score)
            speed = min(TOP_SPEED, START_SPEED + (level - 1) * SPEED_PER_LEVEL) * (0.85 if 8 in extra["skills"] else 1)

            for name in ABILITIES:
                active[name] = max(0, active[name] - 1)
                cooldown[name] = max(0, cooldown[name] - 1)
            slow = 0.35 if active["X Slow"] else 1

            # --- Boss arrives ---
            if boss is None and score >= (next_boss - 1) * POINTS_PER_LEVEL + BOSS_AT:
                boss = make_boss(level)
                hole["spot"] = rift["spot"] = None  # the boss scares dark holes and voids away until it is gone
                infecting = voiding = False
                save_run(score, next_boss)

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

                if active["V Light"] and blob["y"] > 0 and abs(blob["x"] - player_x) < (90 if 39 in extra["skills"] else 60):
                    blob.update(new_blob())
                    score += 1

                if blob["y"] > 0 and slugs and shot_down(slugs, arsenal.booms, [blob], lambda b: (b["x"], b["y"]),
                                                       36 if 3 in extra["skills"] else 24):
                    blob.update(new_blob())
                    score += 1
                for boom in arsenal.booms:  # anything inside a fresh blast goes too
                    if boom[2] == 14 - 1 and blob["y"] > 0 and math.hypot(blob["x"] - boom[0], blob["y"] - boom[1]) < 85:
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

        for row, name in enumerate(ABILITIES if SHOW_BUTTONS else []):
            if active[name]:
                status, color = "ON", (255, 230, 80)
            elif cooldown[name]:
                status, color = f"{cooldown[name] // 60 + 1}s", (150, 150, 160)
            else:
                status, color = "ready", (170, 240, 120)
            glass_button((WIDTH - 182, 6 + row * 31, 176, 30), f"{name[2:]}: {status}",
                         SUN if active[name] else (110, 100, 140) if cooldown[name] else MINT,
                         lit=bool(active[name]), size=23, icon=button_icon(name[0]))

        level = level_of(score)
        screen.blit(font.render(f"Score: {score}", True, (255, 255, 255)), (10, 10))
        screen.blit(font.render(f"Level: {level}", True, (255, 255, 255)), (10, 38))
        if points_left(score) > 0:
            draw_words(f"{tok('T')} skill tree ({points_left(score)})", color=(255, 230, 80), left=(10, 80))
        place = ToonFont(None, 24).render(GALAXIES[sector_number(score) % len(GALAXIES)] + " Galaxy", True, (200, 200, 255))
        screen.blit(place, place.get_rect(center=(WIDTH // 2, 20)))
        if level > shown_level:  # just levelled up: show a banner for 2 seconds
            shown_level, banner_time = level, 120
        if banner_time and not game_over:
            banner_time -= 1
            banner = font.render(f"Level {level}!", True, (255, 230, 80))
            screen.blit(banner, banner.get_rect(center=(WIDTH // 2, HEIGHT // 3)))
            if str(now_playing).startswith("level ") and settings["music"] and not custom_on:
                song = ToonFont(None, 26).render(f"Song: {LEVEL_SONGS[int(now_playing[6:])]}", True, (190, 230, 255))
                screen.blit(song, song.get_rect(center=(WIDTH // 2, HEIGHT // 3 + 34)))
        if SHOW_BUTTONS and not game_over:
            glass_button(SAVE_BUTTON, "Save", MINT, size=24,
                         icon=button_icon("ESC") if pad_in_use() else "key:" + key_name("K"))

        if not game_over:
            draw_status()
        if artifact_note:
            artifact_note -= 1
            message_line("Starbreaker ready!" if extra["artifacts"] >= ARTIFACTS_NEEDED else "Artifact piece found!",
                         HEIGHT // 2)
        if extra["artifacts"] >= ARTIFACTS_NEEDED and not game_over and not warp["mode"]:
            icon = ("pad:" + ("R3" if pad_type() != "Xbox" else "RS")) if pad_in_use() else "key:" + key_name("G")
            uses = extra["artifacts"] // ARTIFACTS_NEEDED
            glass_button(STARBREAKER_BUTTON, f"Starbreaker x{uses}" if uses > 1 else "Starbreaker", MINT, size=26, lit=True, icon=icon)

        if saved_note:
            saved_note -= 1
            draw_proton(WIDTH - 55, 500, SAVE_SHOWS - saved_note)
            label = ToonFont(None, 26).render("Saving...", True, (170, 255, 255))
            screen.blit(label, label.get_rect(midright=(WIDTH - 98, 500)))

        if game_over and blown_up and not (warp["spare"] or extra["lives"]):  # truly over
            if ladder is None:  # write the run down once
                ladder, my_place = claim_score(score)
            draw_ladder(ladder, my_place, score)
        elif not game_over:
            ladder, my_place = None, None

        pygame.display.flip()
        clock.tick(60)  # 60 frames per second
    except BackToTitle:  # leave the run and start afresh
        in_hangar, side_scrolling = True, False
        player_x, shots, blobs, score, game_over = reset()
        velocity = 0.0
        shown_level, banner_time = 1, 0
        boss, missiles, next_boss = None, [], BOSS_EVERY
        warp = new_warp()
        hole, infecting = new_hole(), False
        rift, voiding = new_rift(), False
        extra = new_extra()
        beacon, beacon_wait, landing = None, 1500, False
        ladder, my_place, blown_up = None, None, False
        last_score, current_sector = 0, 0
        for name in ABILITIES:
            active[name] = cooldown[name] = 0
        fingers.clear()
        running = show_title()

pygame.quit()
