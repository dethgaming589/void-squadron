[app]
title = Void Squadron
package.name = voidsquadron
# Change this to a name of your own before publishing. It can never change afterwards.
package.domain = org.example
source.dir = .
source.include_exts = py,png,dat
version = 1.2
# the pygame packaged for Android does not compile with newer Python versions
requirements = python3==3.10.14,hostpython3==3.10.14,pygame
orientation = portrait, landscape, portrait-reverse, landscape-reverse
# draw right up to the edges, around a notch or camera hole
android.display_cutout = shortEdges
fullscreen = 1
icon.filename = %(source.dir)s/icon.png
android.api = 36
android.archs = arm64-v8a, armeabi-v7a
p4a.bootstrap = sdl2
android.accept_sdk_license = True

[buildozer]
# the build container runs as root; do not stop to ask about it
warn_on_root = 0
log_level = 2
