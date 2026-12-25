[app]
title = Void Squadron
package.name = voidsquadron
# Change this to a name of your own before publishing. It can never change afterwards.
package.domain = org.example
source.dir = .
source.include_exts = py,png,dat
version = 1.0
requirements = python3,pygame
orientation = portrait
fullscreen = 1
icon.filename = %(source.dir)s/icon.png
android.api = 36
android.archs = arm64-v8a, armeabi-v7a
p4a.bootstrap = sdl2
android.accept_sdk_license = True

[buildozer]
log_level = 2
