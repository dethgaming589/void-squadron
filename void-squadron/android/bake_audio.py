"""Makes the game's music and sounds ahead of time, so the phone does not have to.
Run:  python bake_audio.py <game file> <output audio.dat>"""
import io
import os
import sys
import wave
import zipfile

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"
game, output = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
code, marker, _ = open(game).read().partition("\nrunning = splash() and show_title()")
assert marker, "could not find where the game starts"
g = {"__file__": game, "__name__": "bake"}
exec(compile(code, game, "exec"), g)
for number in range(len(g["LEVEL_SONGS"])):
    g["TRACKS"][f"level {number}"] = [g["make_level_song"](number)]
rate, _, channels = g["pygame"].mixer.get_init()
assert g["SOUNDS"], "no sounds were made"


def as_wav(sound):
    data = io.BytesIO()
    with wave.open(data, "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(sound.get_raw())
    return data.getvalue()


with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as pack:
    for name, versions in g["TRACKS"].items():
        for i, sound in enumerate(versions):
            pack.writestr(f"music/{name}/{i:02}.wav", as_wav(sound))
    for name, sound in g["SOUNDS"].items():
        pack.writestr(f"sfx/{name}/0.wav", as_wav(sound))
print(f"{len(g['TRACKS'])} tracks, {len(g['SOUNDS'])} sounds -> {output}")
