#!/usr/bin/env python3
"""
Desktop Pet - a little animal that roams around your desktop (Linux + Windows).

  * It walks around, sits, sleeps, and its eyes follow your mouse.
  * Left-click it        -> it does a trick (jump, spin, dance, hearts...)
  * Drag it              -> pick it up and move it somewhere else (shake it = dizzy!)
  * Rub the mouse on it  -> pet it, it gets happy
  * Right-click it       -> menu: feed, play, come here, sleep, change animal,
                            add a friend, start at login, quit ...

Linux (Ubuntu): python3, python3-gi, python3-cairo, python3-gi-cairo (apt).
Windows:        Python 3 from python.org + `pip install pycairo`
                (install_windows.bat does it all).
"""
import os
import sys
import math
import random
import time
import argparse
import struct
import subprocess
from types import SimpleNamespace

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"

if IS_WIN:
    import ctypes
    from ctypes import wintypes
    import tkinter as tk
elif IS_MAC:
    import signal
    import plistlib
    import objc  # noqa: F401  (PyObjC: pip install pyobjc-framework-Cocoa pyobjc-framework-Quartz)
    import Quartz
    from AppKit import (NSApplication, NSWindow, NSView, NSColor, NSScreen, NSEvent, NSMenu,
                        NSMenuItem, NSGraphicsContext)
    from Foundation import NSObject, NSTimer, NSRunLoop, NSRunLoopCommonModes, NSData, \
        NSMakeRect, NSMakePoint
else:
    import signal
    # Free window positioning only works on X11, so on Wayland run through XWayland.
    os.environ.setdefault("GDK_BACKEND", "x11")
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gtk, Gdk, GLib  # noqa: E402

import cairo  # noqa: E402

W, H = 240, 200          # pet window size
GROUND = H - 14          # y of the pet's feet inside its window
APP_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.abspath(__file__)
FONT = "Arial" if IS_WIN else "Helvetica" if IS_MAC else "Sans"
if IS_WIN:
    AUTOSTART = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows",
                             "Start Menu", "Programs", "Startup", "Desktop Pet.lnk")
elif IS_MAC:
    AUTOSTART = os.path.expanduser("~/Library/LaunchAgents/com.desktop-pet.plist")
else:
    AUTOSTART = os.path.expanduser("~/.config/autostart/desktop-pet.desktop")

DIZZY_AT = 2200       # pixels of shaking (within a couple of seconds) that make it dizzy
DIZZY_DECAY = 900     # how fast the shake meter calms down (pixels per second)

OUTLINE = (0.22, 0.14, 0.10)
PINK = (1.0, 0.55, 0.62)

ANIMALS = {
    "crab": dict(name="Pixel Crab", body=(0.85, 0.47, 0.34), belly=(0.85, 0.47, 0.34),
                 dark=(0.12, 0.08, 0.07), ear_in=PINK, ears="none", tail="none",
                 whiskers=False, stripes=False,
                 sounds=["*clack clack*", "Ship it!", "Hello, world!", "Compiling...",
                         "*happy pinch*", "No bugs here!"],
                 pet_msg="*happy clacking*"),
    "koi": dict(name="Pixel Koi", body=(0.98, 0.96, 0.92), belly=(0.86, 0.83, 0.80),
                dark=(0.14, 0.12, 0.13), ear_in=PINK, ears="none", tail="none",
                whiskers=False, stripes=False,
                sounds=["*blub blub*", "Glub?", "*bubbles*", "Splish!", "Good luck to you!",
                        "Just keep swimming"],
                pet_msg="*happy splash*"),
    "orca": dict(name="Pixel Orca", body=(0.13, 0.14, 0.20), belly=(0.97, 0.97, 0.98),
                 dark=(0.13, 0.14, 0.20), ear_in=PINK, ears="none", tail="none",
                 whiskers=False, stripes=False,
                 sounds=["*eeek eek!*", "*click click*", "Splash time!", "*happy squeak*",
                         "Fin-tastic!", "Orca-nized and ready!"],
                 pet_msg="*happy whistle*"),
    "bluewhale": dict(name="Pixel Blue Whale", body=(0.36, 0.55, 0.80),
                      belly=(0.80, 0.88, 0.96), dark=(0.25, 0.40, 0.62), ear_in=PINK,
                      ears="none", tail="none", whiskers=False, stripes=False,
                      sounds=["*wooooOOOOmm*", "*pffshhh*", "Big hugs!", "I'm a gentle giant",
                              "Krill, anyone?", "*whale song*"],
                      pet_msg="*rumbly happy song*"),
    "goldfish": dict(name="Pixel Goldfish", body=(1.0, 0.55, 0.12), belly=(1.0, 0.78, 0.35),
                     dark=(0.85, 0.35, 0.1), ear_in=PINK, ears="none", tail="none",
                     whiskers=False, stripes=False,
                     sounds=["*blub*", "Ooh, a castle!", "Hi! I'm new here! ...oh wait",
                             "What was I saying?", "*blub blub*", "Shiny!"],
                     pet_msg="*happy wiggle*"),
    "parrot": dict(name="Pixel Parrot", body=(0.88, 0.18, 0.18), belly=(1.0, 0.78, 0.35),
                   dark=(0.2, 0.42, 0.85), ear_in=PINK, ears="none", tail="none",
                   whiskers=False, stripes=False,
                   sounds=["*SQUAWK!*", "Hello! Hello!", "Pretty bird!", "Want a cracker!",
                           "Who's a good bird?", "*whistles*"],
                   pet_msg="*happy head bob*"),
    "dragon": dict(name="Pixel Dragon", body=(0.36, 0.25, 0.55), belly=(1.0, 0.86, 0.55),
                   dark=(0.27, 0.18, 0.42), ear_in=PINK, ears="none", tail="none",
                   whiskers=False, stripes=False,
                   sounds=["Rawr!", "*tiny roar*", "I'm very fierce!", "*puff puff*",
                           "Where's my treasure?", "*flap flap*"],
                   pet_msg="*happy rumble*"),
    "snail": dict(name="Pixel Snail", body=(0.72, 0.82, 0.58), belly=(0.72, 0.82, 0.58),
                  dark=(0.55, 0.32, 0.18), ear_in=PINK, ears="none", tail="none",
                  whiskers=False, stripes=False, speed=0.3,
                  sounds=["...", "I'm in no hurry", "Zoom zoom! (slowly)", "*munch munch*",
                          "Almost there...", "Slow and steady!"],
                  pet_msg="*happy shell wiggle*"),
    "turtle": dict(name="Pixel Turtle", body=(0.40, 0.70, 0.38), belly=(0.95, 0.86, 0.55),
                   dark=(0.26, 0.50, 0.28), ear_in=PINK, ears="none", tail="none",
                   whiskers=False, stripes=False, speed=0.5,
                   sounds=["*slow blink*", "Shell yeah!", "Turtley awesome!", "*munch*",
                           "Take it easy~", "I've got a home everywhere"],
                   pet_msg="*happy shell wiggle*"),
    "shrimp": dict(name="Pixel Shrimp", body=(1.0, 0.55, 0.50), belly=(1.0, 0.72, 0.66),
                   dark=(0.95, 0.42, 0.38), ear_in=PINK, ears="none", tail="none",
                   whiskers=False, stripes=False,
                   sounds=["*click*", "I'm small but mighty!", "Shrimply the best!",
                           "*wiggles antennae*", "No, YOU'RE shrimp!", "*swish*"],
                   pet_msg="*happy antenna twirl*"),
    "octopus": dict(name="Pixel Octopus", body=(0.98, 0.52, 0.62), belly=(1.0, 0.75, 0.80),
                    dark=(0.80, 0.34, 0.45), ear_in=PINK, ears="none", tail="none",
                    whiskers=False, stripes=False,
                    sounds=["*blub*", "Eight hugs for you!", "I have 3 hearts <3",
                            "*wiggly wiggle*", "Ink-credible!", "Hug me! x8"],
                    pet_msg="*happy tentacle hug*"),
    "elephant": dict(name="Pixel Elephant", body=(0.66, 0.68, 0.74), belly=(0.58, 0.60, 0.67), dark=(0.5, 0.52, 0.58),
                ear_in=PINK, ears="none", tail="none", whiskers=False, stripes=False, speed=0.6,
                sounds=['*PRRRAWOOO!*', 'I never forget a friend!', '*trunk wave*', 'Peanuts, please?', 'Big hugs incoming!', '*stomp stomp*'],
                pet_msg="*happy trunk curl*"),
    "ferret": dict(name="Pixel Ferret", body=(0.74, 0.54, 0.34), belly=(0.98, 0.92, 0.80), dark=(0.42, 0.28, 0.18),
                ear_in=PINK, ears="none", tail="none", whiskers=False, stripes=False, speed=1.3,
                sounds=['Dook dook!', '*sneaky stash*', 'Wanna play?!', '*bounce bounce*', 'I stole your sock', 'Zoomies!'],
                pet_msg="*happy dooking*"),
    "seal": dict(name="Pixel Baby Seal", body=(0.98, 0.98, 0.98), belly=(0.88, 0.90, 0.94), dark=(0.62, 0.66, 0.76),
                ear_in=PINK, ears="none", tail="none", whiskers=False, stripes=False, speed=0.55,
                sounds=['*arf arf!*', '*clap clap*', 'Fish? For me?', "I'm a lil' snowball", '*flop*', 'Hug pls'],
                pet_msg="*happy wiggle*"),
    "rabbit": dict(name="Pixel Rabbit", body=(0.78, 0.60, 0.42), belly=(0.98, 0.92, 0.80), dark=(0.62, 0.45, 0.30),
                ear_in=PINK, ears="none", tail="none", whiskers=False, stripes=False,
                sounds=['*thump thump*', 'Carrot?', 'Hop hop!', '*nose wiggle*', 'Bunny business!', '*binky*'],
                pet_msg="*happy tooth purr*"),
    "penguin": dict(name="Pixel Penguin", body=(0.16, 0.17, 0.22), belly=(0.98, 0.98, 0.98), dark=(0.16, 0.17, 0.22),
                ear_in=PINK, ears="none", tail="none", whiskers=False, stripes=False, speed=0.55,
                sounds=['*honk!*', 'Brrr... nice!', 'Waddle waddle', 'Fancy suit, huh?', 'Fish, please!', 'Ice to meet you!'],
                pet_msg="*happy flipper flap*"),
    "armadillo": dict(name="Pixel Armadillo", body=(0.80, 0.66, 0.58), belly=(0.92, 0.78, 0.72),
                      dark=(0.66, 0.52, 0.46), ear_in=PINK, ears="none", tail="none",
                      whiskers=False, stripes=False, speed=0.8,
                      sounds=["*sniff sniff*", "I'm a little tank!", "Ready to roll!",
                              "*snuffle*", "Bugs? Yum!", "Armor on!"],
                      pet_msg="*happy snuffle*"),
    "pufferfish": dict(name="Pixel Pufferfish", body=(0.98, 0.82, 0.35),
                       belly=(0.98, 0.96, 0.88), dark=(0.62, 0.46, 0.22), ear_in=PINK,
                       ears="none", tail="none", whiskers=False, stripes=False,
                       sounds=["*blub*", "I'm not round, I'm fluffy!", "*puff puff*",
                               "Don't poke me!", "Spiky but sweet", "*tiny fin flutter*"],
                       pet_msg="*happy little puff*"),
    "porcupine": dict(name="Pixel Porcupine", body=(0.55, 0.40, 0.30), belly=(0.82, 0.66, 0.52),
                      dark=(0.40, 0.30, 0.24), ear_in=PINK, ears="none", tail="none",
                      whiskers=False, stripes=False, speed=0.7,
                      sounds=["*sniff sniff*", "Free hugs! (carefully)", "*quill rustle*",
                              "Apple, please?", "I'm a pointy potato", "Don't worry, I'm soft inside"],
                      pet_msg="*happy squeak*"),
    "ghost": dict(name="Pixel Ghost", body=(0.97, 0.96, 1.0), belly=(0.84, 0.82, 0.97),
                  dark=(0.42, 0.36, 0.66), ear_in=PINK, ears="none", tail="none",
                  whiskers=False, stripes=False,
                  sounds=["Boo!", "*wooOOoo*", "I'm not scary, promise!", "Boo-hoo... jk!",
                          "*floats spookily*", "Hehe, peekaboo!"],
                  pet_msg="*happy haunting*"),
    "cat": dict(name="Cat", body=(0.97, 0.63, 0.27), belly=(1.0, 0.89, 0.72),
                dark=(0.82, 0.46, 0.16), ear_in=(1.0, 0.72, 0.74), ears="pointy",
                tail="long", whiskers=True, stripes=True,
                sounds=["Meow!", "Mrrp?", "Nya~", "Mew mew!"], pet_msg="Purrrrr~"),
    "dog": dict(name="Dog", body=(0.78, 0.56, 0.34), belly=(0.98, 0.91, 0.78),
                dark=(0.47, 0.30, 0.17), ear_in=(0.47, 0.30, 0.17), ears="floppy",
                tail="short", whiskers=False, stripes=False,
                sounds=["Woof!", "Arf arf!", "Bork!", "*wag wag*"], pet_msg="*happy wag*"),
    "bunny": dict(name="Bunny", body=(0.94, 0.94, 0.96), belly=(1.0, 1.0, 1.0),
                  dark=(0.74, 0.74, 0.80), ear_in=(1.0, 0.74, 0.80), ears="long",
                  tail="pom", whiskers=True, stripes=False,
                  sounds=["*thump*", "Squeak!", "Hop hop!", "*nose wiggle*"],
                  pet_msg="*happy binky*"),
    "fox": dict(name="Fox", body=(0.95, 0.49, 0.17), belly=(1.0, 0.97, 0.92),
                dark=(0.28, 0.17, 0.12), ear_in=(0.28, 0.17, 0.12), ears="big",
                tail="bushy", whiskers=True, stripes=False,
                sounds=["Yip!", "Ack-ack!", "*sniff sniff*", "Hehe~"],
                pet_msg="*tail swish*"),
}
PIXEL_PETS = ("crab", "koi", "goldfish", "orca", "bluewhale", "ghost", "parrot", "dragon",
              "snail", "turtle", "shrimp", "octopus", "pufferfish", "porcupine")
GROUND_SPRITES = ("snail", "turtle", "octopus")   # custom pixel pets with their own draw_*   # drawn as chunky pixel art instead of smooth shapes

# Pixel Koi sprite, facing right. w=white  u=white underside  o=red  k=black  f=fin  m=mouth
KOI_SPRITE = [
    "...............ff.........",
    "fff...........ffff........",
    "ffff.......wwooooow.......",
    ".fff.....wwoooooooowww....",
    "..fff..wwwkoooowwwwooooo..",
    "...ffwwwwwwkkwwwwwwooowwow",
    "...ffwwwwwoooowwwwwwwwwwwm",
    "..fffuwwwoooooowwwwwwwwwu.",
    ".ffff..uuwwwwwwwwwwwwwuu..",
    "fff......uuuuuuuuuuuu.....",
    "...........fff....ff......",
]
KOI_COLORS = {"w": (0.98, 0.96, 0.92), "u": (0.86, 0.83, 0.80), "o": (0.93, 0.33, 0.14),
              "k": (0.14, 0.12, 0.13), "f": (1.0, 0.62, 0.45), "m": (0.93, 0.33, 0.14)}

# Pixel Orca, facing right. k=black  w=white  g=grey saddle  m=mouth
ORCA_SPRITE = [
    "..........kk..........",
    ".........kkk..........",
    "........kkkk..........",
    "kk.....kkkkkkkkk......",
    "kkk..kkkkkkkkkkkkkk...",
    ".kkkkkkkggkkkkkkkkkk..",
    "..kkkkkkkkkkkkwwwwkkk.",
    "..kkkkkkkkkkkkwwwwkkkk",
    ".kkkkwwkkkkkkkkkkkkkkk",
    "kkk...wwwwkkkwwwwwwwwm",
    "kk.....kkwwwwwwwwwwww.",
    "..............kkk.....",
]
ORCA_COLORS = {"k": (0.13, 0.14, 0.20), "w": (0.97, 0.97, 0.98), "g": (0.70, 0.72, 0.78),
               "m": (0.97, 0.97, 0.98)}

# Pixel Blue Whale, facing right. b=blue  L=light mottling  g/u=throat grooves  m=mouth
BLUEWHALE_SPRITE = [
    "........bb..................",
    "bb.....bbbbbbbbbbbbbb.......",
    "bbb..bbbbbbbbbbbbbbbbbbbb...",
    ".bbbbbbbLbbbbbbbLbbbbbbbbbb.",
    "..bbbbbbbbbbbbLbbbbbbbbLbbbb",
    "..bbbbbbbbbbbbbbbbbbbbbbbbbb",
    ".bbbbbbbbbbbbbbbbbbbbbbbbbbm",
    "bbb..bbbbbbbbbbbbgugugugugu.",
    "bb.....bbbbbbbbbbbugugugug..",
    ".....................bbb....",
]
BLUEWHALE_COLORS = {"b": (0.36, 0.55, 0.80), "L": (0.55, 0.72, 0.92),
                    "g": (0.70, 0.72, 0.78), "u": (0.80, 0.88, 0.96), "m": (0.25, 0.40, 0.62)}

# Pixel Goldfish, facing right. o=orange  y=gold gill  f=fin  m=mouth
GOLDFISH_SPRITE = [
    "ff.........ooo........",
    "fff.......ooooo.......",
    "ffff....ooooooooo.....",
    ".fffff.oooooooooooo...",
    "..fffffoooooooyyoooo..",
    "...ffffoooooooyyyoooom",
    "..fffffooooooooyooooo.",
    ".fffff.oooooooooooo...",
    "ffff.....ooooooooo....",
    "fff........ff.ff......",
]
GOLDFISH_COLORS = {"o": (1.0, 0.55, 0.12), "y": (1.0, 0.78, 0.35), "f": (1.0, 0.72, 0.45),
                   "m": (0.85, 0.35, 0.1)}

# Pixel Shrimp, facing right. p=body  P=shell stripes  f=tail fan  a=antennae  l=legs
SHRIMP_SPRITE = [
    "....................aaa",
    "..................aa...",
    ".........pppppp.aa.....",
    "......pppPppPpppa......",
    "....ppPppPppPppppp.....",
    "..ffpppppppppppppppp...",
    ".ffffpppppppppppppppa..",
    "fff..pp.....ppppppp.aaa",
    "ff..........l.l.l.l....",
]
SHRIMP_COLORS = {"p": (1.0, 0.55, 0.50), "P": (1.0, 0.72, 0.66), "f": (1.0, 0.68, 0.60),
                 "a": (0.95, 0.42, 0.38), "l": (0.95, 0.42, 0.38)}

# Pixel Pufferfish, facing right. y=body  k=spots  w=belly  t=tail  f=fins  m=mouth.
# Click it (or pick it up) and it puffs into a spiky ball: see draw_puffball().
PUFFER_SPRITE = [
    ".........ff........",
    ".....yyyyyyyy......",
    "...yyyykyyyykyy....",
    "ttyyyyyyyyyyyyyyy..",
    "tttyykyyyyyykyyyyy.",
    "tttyyyyyyyyyyyyyyym",
    "ttwwwwwwwwwwwwwwww.",
    "...wwwwwwwwwwwww...",
    ".....wwwwwwww......",
    ".........ff........",
]
PUFFER_COLORS = {"y": (0.98, 0.82, 0.35), "k": (0.62, 0.46, 0.22), "w": (0.98, 0.96, 0.88),
                 "t": (0.95, 0.70, 0.30), "f": (0.95, 0.70, 0.30), "m": (0.92, 0.50, 0.42)}

# Everything that swims: sprite, colours, eye (col,row), blowhole (col,row) or None for
# bubbles instead of a water spout, and the eye colour.
SWIMMERS = {
    "koi": dict(sprite=KOI_SPRITE, colors=KOI_COLORS, eye=(21, 5), blow=None,
                eye_color=KOI_COLORS["k"]),
    "goldfish": dict(sprite=GOLDFISH_SPRITE, colors=GOLDFISH_COLORS, eye=(17, 4), blow=None,
                     eye_color=(0.12, 0.08, 0.1)),
    "shrimp": dict(sprite=SHRIMP_SPRITE, colors=SHRIMP_COLORS, eye=(16, 4), blow=None,
                   eye_color=(0.1, 0.06, 0.08)),
    "pufferfish": dict(sprite=PUFFER_SPRITE, colors=PUFFER_COLORS, eye=(13, 3), blow=None,
                       eye_color=(0.1, 0.07, 0.08), big_eye=True),
    "orca": dict(sprite=ORCA_SPRITE, colors=ORCA_COLORS, eye=(16, 7), blow=(16, 4),
                 eye_color=(0.08, 0.08, 0.12)),
    "bluewhale": dict(sprite=BLUEWHALE_SPRITE, colors=BLUEWHALE_COLORS, eye=(23, 5),
                      blow=(21, 2), eye_color=(0.08, 0.10, 0.16)),
}
SWIM_P = 5     # screen pixels per sprite pixel


def swimmer_point(animal, col, row, hover=14):
    """Where sprite cell (col,row) lands in the window when facing right (dir = 1)."""
    spr = SWIMMERS[animal]["sprite"]
    x = (col - len(spr[0]) / 2) * SWIM_P
    y = -hover - (len(spr) - row) * SWIM_P
    return x, y


# Flyers perch on the ground and take off, flapping, when they move.
# Wings are (col, row, grid) overlays drawn behind the body.
PARROT_SPRITE = [   # r=red  w=white face  B=beak  k=lower beak  y/g/b=wing  o=feet
    ".....rrrr.....",
    "....rrrrrr....",
    "...rrrrwwwr...",
    "...rrrrwwwwBB.",
    "...rrrrrwwwBBB",
    "...rrrrrrrkBBB",
    "...rrrrrrrkkB.",
    "..rrryyyyrrr..",
    "..rryyyyyyrr..",
    "..rrggggyyrr..",
    "..rrbbbbbbrr..",
    "..rrbbbbbbr...",
    "...rbbbbbrr...",
    "..bbbbbrr.....",
    ".bbbr.o..o....",
    "bbr..oo.oo....",
    "br............",
]
PARROT_COLORS = {"r": (0.88, 0.18, 0.18), "w": (0.98, 0.96, 0.94), "B": (0.95, 0.92, 0.85),
                 "k": (0.2, 0.18, 0.2), "y": (1.0, 0.78, 0.35), "g": (0.3, 0.7, 0.35),
                 "b": (0.2, 0.42, 0.85), "o": (0.55, 0.55, 0.58)}
DRAGON_SPRITE = [   # d=scales  B=belly  H=horns  S=spikes  n=snout  m=mouth  D=feet
    "...............H....H.",
    "...............HH..HH.",
    "..............dddddddd",
    ".............ddddddddd",
    ".............ddddddddd",
    "......S.S....ddddddddn",
    ".....ddddddd.dddddddnn",
    "....dddddddddddddBBmm.",
    "...ddddddddddddBBBB...",
    "..dddddddddddddBBBB...",
    ".dd..dddddddddBBBB....",
    "dS...dddddddddBBB.....",
    "SS....DD...DD.........",
]
DRAGON_COLORS = {"d": (0.36, 0.25, 0.55), "B": (1.0, 0.86, 0.55), "H": (1.0, 0.82, 0.3),
                 "S": (1.0, 0.82, 0.3), "n": (0.5, 0.38, 0.7), "m": (0.27, 0.18, 0.42),
                 "D": (0.27, 0.18, 0.42), "w": (0.45, 0.80, 0.74)}
FLYERS = {
    "parrot": dict(sprite=PARROT_SPRITE, colors=PARROT_COLORS, P=5, eye=(8, 3), mouth=(10, 6),
                   mouth_open="k", feet="o", height=30, fold=None,
                   up=(-5, 0, ["bb.........",
                               ".bbg.......",
                               "..bbgyy....",
                               "...bbgyyy..",
                               "....bbgyyyr",
                               ".....bgyyrr",
                               "......ryrr."]),
                   down=(-4, 8, ["......ryyrr",
                                 "....bbgyyyr",
                                 "..bbbgyyy..",
                                 ".bbbgg.....",
                                 "bbb........"])),
    "dragon": dict(sprite=DRAGON_SPRITE, colors=DRAGON_COLORS, P=5, eye=(18, 3), mouth=(19, 7),
                   mouth_open="D", feet="D", height=34, snout=(21, 6),
                   fold=(7, 4, ["..dd..",
                                ".dwwd.",
                                "dwwwd.",
                                "dddd.."]),
                   up=(3, -1, ["dd..........",
                               "dwdd........",
                               "dwwwdd......",
                               ".dwwwwdd....",
                               ".dwwwwwwd...",
                               "..dwwwwwwd..",
                               "...ddddddd.."]),
                   down=(4, 9, ["..dddddddd..",
                                "..dwwwwwwd..",
                                "...dwwwwd...",
                                "....dwwwd...",
                                ".....dwd....",
                                "......d....."])),
}

# Pixel Snail. h/H=shell spiral  s=body. The eye stalks are drawn in code so they can move.
SNAIL_SPRITE = [
    "................",
    "................",
    "....hhhh........",
    "..hhHHHHhh......",
    ".hHHhhhhHHh.sss.",
    ".hHhHHHHhHhsssss",
    "hHhHhhhHhHhsssss",
    "hHhHhHHhHHhsssss",
    "hHhHHhhHHhhssss.",
    ".hHHHHHHHhssss..",
    "sshhhhhhhsssss..",
    ".sssssssssssss..",
]
SNAIL_COLORS = {"h": (0.55, 0.32, 0.18), "H": (0.88, 0.62, 0.36), "s": (0.72, 0.82, 0.58)}

# Pixel Turtle, facing right. G/g=shell  y=shell rim  h=head  L=legs  t=tail
TURTLE_SPRITE = [
    "......GGGGGG.........",
    "....GGgGGGGgGG.......",
    "...GgGGGgGGGGgG..hhh.",
    "..GGGgggGGggGGGGhhhhh",
    "..GgGGGGgGGGGgGGhhhhh",
    ".tGGGGGGGGGGGGGGhhhh.",
    "tt.yyyyyyyyyyyyyhh...",
    "...LL.LL...LL.LL.....",
    "...LL.LL...LL.LL.....",
]
TURTLE_COLORS = {"G": (0.40, 0.70, 0.38), "g": (0.26, 0.50, 0.28), "y": (0.95, 0.86, 0.55),
                 "h": (0.62, 0.84, 0.55), "L": (0.62, 0.84, 0.55), "t": (0.62, 0.84, 0.55)}

# Pixel Octopus head (front view). The tentacles are drawn in code so they can wiggle.
OCTOPUS_HEAD = [
    "....pppppppp....",
    "..pppppppppppp..",
    ".pppPPppppppppp.",
    ".ppPPpppppppppp.",
    "pppppppppppppppp",
    "pppppppppppppppp",
    "pppppppppppppppp",
    "pppppppppppppppp",
    ".pppppppppppppp.",
    "..pppppppppppp..",
]
OCTOPUS_TENTACLES = (1, 5, 9, 13)   # left column of each 2-wide tentacle
OCTOPUS_LEN = 5

# Walkers: land animals with their own way of moving ("walk", "hop", "waddle", "scoot").
# L and l are the two leg groups that take turns stepping. "alt" swaps a body part for
# an overlay while the pet is in one of the given states (trunk up, flipper clap...).
WALKERS = {
    "elephant": dict(
        sprite=["......ggggggg..........",
                "....ggggggggggg.ggg....",
                "...gggggggggggggggggg..",
                "..ggggggggggggEEEggggg.",
                "..gggggggggggEeeEgggggg",
                ".gggggggggggEeeeEggggTT",
                "tgggggggggggEeeEgggggT.",
                "t.gggggggggggEEgggg.wT.",
                "..ggggggggggggggggg..T.",
                "..LLL.lll....LLL.lll.TT",
                "..LLL.lll....LLL.lll..."],
        colors={"g": (0.66, 0.68, 0.74), "E": (0.58, 0.60, 0.67), "e": (1.0, 0.72, 0.76),
                "T": (0.66, 0.68, 0.74), "t": (0.5, 0.52, 0.58), "w": (0.98, 0.98, 0.96),
                "L": (0.58, 0.60, 0.67), "l": (0.58, 0.60, 0.67)},
        eye=(19, 4), blush=(18, 6), gait="walk", trick="spray",
        alt=dict(hide="T", states=("spray", "happy", "dance"), grid=(20, 0, ["..TT",
                                                                         "...T",
                                                                         "..TT",
                                                                         ".TT.",
                                                                         "TT.."])),
        spout=(22, 0)),
    "ferret": dict(
        sprite=["...............b.b....",
                "..............bbbbb...",
                "...bbbbbbbbbbbbcmccb..",
                ".bbbbbbbbbbbbbbmmmccc.",
                "bb.bbbbbbbbbbbbbcccccn",
                "d..bbbbbbbbbbbbbcccc..",
                "...LL.ll....LL.ll.....",
                "...LL.ll....LL.ll....."],
        colors={"b": (0.74, 0.54, 0.34), "c": (0.98, 0.92, 0.80), "m": (0.42, 0.28, 0.18),
                "n": (0.3, 0.2, 0.18), "d": (0.42, 0.28, 0.18), "L": (0.42, 0.28, 0.18),
                "l": (0.42, 0.28, 0.18)},
        eye=(16, 3), eye_color=(0.05, 0.03, 0.05), blush=(18, 4), gait="walk", trick="dook"),
    "seal": dict(
        sprite=["......wwwwwww......",
                "....wwwwwwwwwwww...",
                "...wwwwwwwwwwwwwww.",
                "..wwwwwwwwwwwwwwwww",
                ".wwwwwwwwwwwwwwwwwn",
                "fwwwwwwwwwwwwwwwwww",
                "ffwwwwwwwwwwwwwwww.",
                "f.wwwwwwwwwFwwwww..",
                "...uuuuuuuuFFuuu..."],
        colors={"w": (0.98, 0.98, 0.98), "f": (0.84, 0.86, 0.90), "F": (0.86, 0.88, 0.92),
                "u": (0.88, 0.90, 0.94), "n": (0.15, 0.12, 0.14)},
        eye=(14, 3), big_eye=True, blush=(13, 5), gait="scoot", trick="clap",
        outline=(0.66, 0.70, 0.80),
        alt=dict(hide="F", states=("clap",), blink=True, grid=(11, 4, ["..F",
                                                                     ".FF",
                                                                     "FF."]))),
    "rabbit": dict(
        sprite=["...........rr.rr.",
                "...........rr.rr.",
                "...........rI.rI.",
                "...........rrrr..",
                "..........rrrrrr.",
                "..........rrrrrrr",
                ".........rrrrrrrn",
                "...rrrrrrrrrrrr..",
                "..rrrrrrrrrrrrr..",
                "wwrrrrrrrrrrrr...",
                "wwrrrrrrrcccrr...",
                "..rrrrrrrcccr....",
                "..LLLLL..ll......"],
        colors={"r": (0.78, 0.60, 0.42), "I": (1.0, 0.72, 0.76), "n": (1.0, 0.55, 0.62),
                "w": (0.98, 0.98, 0.98), "c": (0.98, 0.92, 0.80), "L": (0.72, 0.54, 0.37),
                "l": (0.72, 0.54, 0.37)},
        eye=(13, 5), blush=(14, 7), gait="hop", trick="binky"),
    "penguin": dict(
        sprite=["...kkkk....",
                "..kkkkkk...",
                ".kkkkkwwk..",
                ".kkkkwwwkyy",
                ".kkkkwwwky.",
                "kkkkwwwwk..",
                "kkkwwwwwwk.",
                "kkkwwwwwwk.",
                "kkkwwwwwwk.",
                ".kkwwwwwk..",
                "..kkwwwkk..",
                "...LL.ll..."],
        colors={"k": (0.16, 0.17, 0.22), "w": (0.98, 0.98, 0.98), "y": (1.0, 0.65, 0.15),
                "L": (1.0, 0.65, 0.15), "l": (1.0, 0.65, 0.15)},
        eye=(7, 3), blush=(6, 5), gait="waddle", trick="slide",
        slide=dict(sprite=[".......kkkkkk....",
                           "....kkkkkkkkkkk..",
                           "..kkkkkkkkkkwwkyy",
                           "LLkwwwwwwwwwwwk..",
                           "...wwwwwwwwwww..."],
                   eye=(13, 2), blush=(12, 3))),
    "armadillo": dict(
        sprite=["......SSSSSSSS........",
                "....SSsSsSsSsSSS......",
                "...SSSsSsSsSsSSSS.....",
                "..SSSSsSsSsSsSSSSS.ee.",
                ".tSSSSsSsSsSsSSSSShhh.",
                "tt.yyyyyyyyyyyyyyhhhhn",
                "....LL.ll....LL.ll....",
                "....LL.ll....LL.ll...."],
        colors={"S": (0.80, 0.66, 0.58), "s": (0.64, 0.50, 0.44), "y": (0.94, 0.80, 0.74),
                "h": (0.88, 0.74, 0.68), "e": (0.82, 0.60, 0.60), "L": (0.74, 0.60, 0.54),
                "l": (0.74, 0.60, 0.54), "t": (0.74, 0.60, 0.54), "n": (0.45, 0.32, 0.30)},
        eye=(19, 4), blush=(18, 5), gait="walk", trick="roll",
        ball=dict(radius=6, states=("sleep", "held"))),   # also curls up for "roll"
    "porcupine": dict(
        sprite=["......qQqQqQq.........",
                "....qQqQqQqQqQq.......",
                "..qQqQqQqQqQqQqQbb....",
                ".qQqQqQqQqQqQqQbbbbb..",
                "qQqQqQqQqQqQqQbbbFFF..",
                ".bbbbbbbbbbbbbbbFFFFFn",
                "..bbbbbbbbbbbbbbbFFF..",
                "...LL.ll......LL.ll..."],
        colors={"q": (0.93, 0.87, 0.76), "Q": (0.42, 0.32, 0.25), "b": (0.55, 0.40, 0.30),
                "F": (0.82, 0.66, 0.52), "n": (0.25, 0.17, 0.14), "w": (1.0, 1.0, 1.0),
                "L": (0.42, 0.30, 0.22), "l": (0.42, 0.30, 0.22)},
        eye=(17, 4), blush=(18, 6), gait="walk", trick="quills",
        # quills up! (when clicked, or when you pick it up)
        alt=dict(hide="-", states=("quills", "held"), grid=(0, -3, [
            "....w...w...w...w.....",
            "..w.Q.w.Q.w.Q.w.Q.....",
            "..Q.q.Q.q.Q.q.Q.q.w...",
            "w.q.Q.q.Q.q.Q.q.Q.Q...",
            "Q.Q...........Q.......",
            "q.....................",
        ]))),
}
GROUND_SPRITES += tuple(WALKERS)

# Pixel Ghost sprite, facing right (its tail curls away behind it). w=body  s=shadow side
GHOST_SPRITE = [
    "....wwwwww....",
    "..wwwwwwwwww..",
    ".wwwwwwwwwwww.",
    ".wwwwwwwwwwww.",
    "wwwwwwwwwwwwww",
    "wwwwwwwwwwwwww",
    "wwwwwwwwwwwwww",
    "wwwwwwwwwwwwww",
    "swwwwwwwwwwwww",
    "swwwwwwwwwwwww",
    ".swwwwwwwwwww.",
    ".sswwwwwwwwww.",
    "..sswwwwwwww..",
    "...sswwwwww...",
    "..ssswwww.....",
    ".ssssww.......",
    ".sss..........",
    "..s...........",
]
GHOST_COLORS = {"w": (0.97, 0.96, 1.0), "s": (0.84, 0.82, 0.97)}
GHOST_LINE = (0.42, 0.36, 0.66)

CHATTER = ["Hi there!", "Whatcha doing?", "*yawn*", "Nice desktop!", "Pet me!",
           "Hello human", "Working hard?", "Take a break!", "I like it here",
           "Drink some water!", "You're doing great"]


# --------------------------------------------------------------------------- helpers
def ellipse(ctx, x, y, rx, ry, angle=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(angle)
    ctx.scale(rx, ry)
    ctx.new_sub_path()
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def fill_stroke(ctx, color, lw=2.2):
    ctx.set_source_rgb(*color)
    ctx.fill_preserve()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(lw)
    ctx.stroke()


def fill(ctx, color, alpha=1.0):
    ctx.set_source_rgba(*color, alpha)
    ctx.fill()


def stroke_path(ctx, path_fn, color, w):
    """Draw a thick outlined 'tube' (legs, tails) along a path."""
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    path_fn()
    ctx.set_source_rgb(*OUTLINE)
    ctx.set_line_width(w + 4.4)
    ctx.stroke()
    path_fn()
    ctx.set_source_rgb(*color)
    ctx.set_line_width(w)
    ctx.stroke()


def limb(ctx, x1, y1, x2, y2, color, w=9):
    def p():
        ctx.move_to(x1, y1)
        ctx.line_to(x2, y2)
    stroke_path(ctx, p, color, w)


def shade(c, f):
    return tuple(max(0.0, min(1.0, v * f)) for v in c)


def heart_path(ctx, x, y, s):
    ctx.move_to(x, y + s)
    ctx.curve_to(x - s * 1.3, y + s * 0.1, x - s * 0.9, y - s * 1.0, x, y - s * 0.35)
    ctx.curve_to(x + s * 0.9, y - s * 1.0, x + s * 1.3, y + s * 0.1, x, y + s)
    ctx.close_path()


def screen_bounds():
    areas = monitor_areas()
    return (min(a.x for a in areas), min(a.y for a in areas),
            max(a.x + a.width for a in areas), max(a.y + a.height for a in areas))


# pointer_pos(), monitor_areas() and set_autostart() are defined per platform at the
# bottom of this file, together with the window code.


# --------------------------------------------------------------------------- the pet
class Pet:
    TRICKS = ("jump", "spin", "happy", "dance")

    def __init__(self, app, animal="cat", headless=False):
        self.app = app
        self.animal = animal
        self.dir = random.choice((-1, 1))
        self.state, self.state_t, self.state_dur = "idle", 0.0, 2.0
        self.t = 0.0
        self.walk_phase = 0.0
        self.moving = False
        self.look = (0.0, 0.0)
        self.blink, self.next_blink = 0.0, random.uniform(2, 5)
        self.target = None
        self.jump_y = 0.0
        self.rot = 0.0
        self.particles = []
        self.bubble = None               # [text, seconds_left]
        self.hunger = random.uniform(10, 35)
        self.energy = random.uniform(65, 100)
        self.happy = 70.0
        self.food = 0.0
        self.play_until = 0.0
        self.press = None
        self.dragging = False
        self.pet_accum = 0.0
        self.last_mouse = None
        self.last_greet = -100.0
        self.shake = 0.0          # how hard it's being shaken while held
        self.drag_vx = 0.0        # horizontal drag speed (for swinging)
        self.last_drag = None     # (x, y, time) of the previous drag event
        self.spawn_t = 0.0
        self.fly = 0.0            # flyers: 0 = perched, 1 = flying
        self.roll = 0.0           # armadillo: how far the ball has rolled (for its stripes)
        self.hover = 0            # how high the sprite floats this frame (pixel pets)
        self.sprite_top = None    # window y of the top of the sprite (for the speech bubble)
        self.x = self.y = 0.0
        self.win = None
        if headless:
            return

        self.x, self.y = self.random_target()
        self.win = PetWindow(self)          # platform-specific window (see bottom of file)
        self.set_state("happy", 1.8)
        self.say("Hello!")

    # ------------------------------------------------------------ positions
    def random_target(self):
        a = random.choice(monitor_areas())
        cx = random.uniform(a.x + 60, a.x + a.width - 60)
        feet = random.uniform(a.y + 140, a.y + a.height - 6)
        return cx - W / 2, feet - GROUND

    def clamp(self, x, y):
        x0, y0, x1, y1 = screen_bounds()
        x = min(max(x, x0 + 40 - W / 2), x1 - 40 - W / 2)
        y = min(max(y, y0 + 110 - GROUND), y1 - 4 - GROUND)
        return x, y

    def sprite_geom(self):
        """(rows, cols, P, eye) for flyers and the GROUND_SPRITES pets."""
        if self.animal in FLYERS:
            f = FLYERS[self.animal]
            return len(f["sprite"]), len(f["sprite"][0]), f["P"], f["eye"]
        if self.animal in WALKERS:
            w = WALKERS[self.animal]
            return len(w["sprite"]), len(w["sprite"][0]), 5, w["eye"]
        return {"snail": (12, 16, 5, (13, 0)),
                "turtle": (len(TURTLE_SPRITE), len(TURTLE_SPRITE[0]), 5, (19, 3)),
                "octopus": (len(OCTOPUS_HEAD) + OCTOPUS_LEN, 16, 5, (7, 5))}[self.animal]

    def cell_point(self, col, row):
        """Window position of sprite cell (col,row) for flyers and GROUND_SPRITES."""
        rows, cols, P, _ = self.sprite_geom()
        x = (col + 0.5 - cols / 2) * P * self.dir
        y = -self.hover - (rows - row - 0.5) * P
        return W / 2 + x, GROUND + y - self.jump_y

    def head_screen(self):
        if self.animal in FLYERS or self.animal in GROUND_SPRITES:
            hx, hy = self.cell_point(*self.sprite_geom()[3])
            return self.x + hx, self.y + hy
        if self.animal == "crab":
            return self.x + W / 2, self.y + GROUND - 33 - self.jump_y
        if self.animal in SWIMMERS:
            ex, ey = swimmer_point(self.animal, *SWIMMERS[self.animal]["eye"])
            return self.x + W / 2 + ex * self.dir, self.y + GROUND + ey - self.jump_y
        if self.animal == "ghost":
            return self.x + W / 2 + 4 * self.dir, self.y + GROUND - 78 - self.jump_y
        return self.x + W / 2 + 30 * self.dir, self.y + GROUND - 55 - self.jump_y

    # ------------------------------------------------------------ behaviour
    def set_state(self, name, dur=None):
        self.state, self.state_t = name, 0.0
        self.state_dur = dur if dur is not None else 3.0
        self.jump_y, self.rot = 0.0, 0.0
        self.moving = False

    def say(self, text, secs=2.6):
        self.bubble = [text, secs]
        if self.app and self.animal != "parrot" and not text.startswith("*"):
            self.app.heard = text            # the parrot listens...

    def sound(self):
        return random.choice(ANIMALS[self.animal]["sounds"])

    def choose_next(self):
        if self.energy < 18:
            self.say("*yawn* sleepy...")
            return self.set_state("sleep", random.uniform(18, 30))
        if self.hunger > 80 and random.random() < 0.5:
            self.say(random.choice(["I'm hungry...", "Food please?", "Tummy rumbling"]))
            return self.set_state("sit", 5)
        options = [("walk", 40), ("idle", 18), ("sit", 14), ("come", 7), ("dance", 3),
                   ("chatter", 8), ("sleep", 3 + (30 if self.energy < 40 else 0))]
        pick = random.choices([o[0] for o in options], [o[1] for o in options])[0]
        if pick == "walk":
            self.set_state("walk", 999)
            self.target = self.random_target()
        elif pick == "idle":
            self.set_state("idle", random.uniform(2, 5))
        elif pick == "sit":
            self.set_state("sit", random.uniform(4, 10))
        elif pick == "sleep":
            self.say("*yawn*")
            self.set_state("sleep", random.uniform(12, 25))
        elif pick == "dance":
            self.do_trick("dance")
        elif pick == "come":
            self.come(quiet=True)
        else:
            heard = getattr(self.app, "heard", None)
            if self.animal == "parrot" and heard and random.random() < 0.5:
                self.say(f"{heard.rstrip('!.?~')}! *squawk*")       # ...and repeats it
            else:
                self.say(random.choice(CHATTER + [self.sound()]))
            self.set_state("idle", 3)

    def after_trick(self):
        if self.t < self.play_until:
            self.set_state("chase", 999)
        else:
            self.set_state("idle", random.uniform(1.5, 3))

    # ------------------------------------------------------------ actions (menu / clicks)
    def do_trick(self, name):
        durs = {"jump": 0.75, "spin": 0.9, "happy": 2.0, "dance": 3.6, "boo": 1.8,
                "fire": 1.4, "peek": 2.0, "flip": 0.7, "ink": 1.2, "colors": 2.6,
                "spray": 1.6, "dook": 2.2, "clap": 1.8, "binky": 0.9, "slide": 1.6,
                "roll": 2.6, "puff": 2.6, "quills": 1.8}
        self.set_state(name, durs[name])
        if name == "dance":
            self.say("♪ La la la ♪")

    def random_trick(self):
        tricks = self.TRICKS + {"ghost": ("boo", "boo"),
                                "dragon": ("fire", "fire"),
                                "turtle": ("peek", "peek"),
                                "shrimp": ("flip", "flip"),
                                "octopus": ("ink", "colors", "colors"),
                                "pufferfish": ("puff", "puff")}.get(self.animal, ())
        if self.animal in WALKERS:
            tricks += (WALKERS[self.animal]["trick"],) * 2
        self.do_trick(random.choice(tricks))
        if self.state == "fire":
            self.say(random.choice(["RAWR!", "Fire!!", "*fwoosh*"]), 1.4)
        elif self.state == "peek":
            self.say("*hides*", 1.2)
        elif self.state == "flip":
            self.say(random.choice(["*zoom!*", "Wheee!", "Backwards!"]), 1.2)
        elif self.state == "ink":
            self.say("*squirt!*", 1.2)
            self.squirt_ink()
        elif self.state == "colors":
            self.say(random.choice(["Ta-da! ✨", "Look, colours!", "Rainbow mode!"]))
        elif self.state == "roll":
            self.say("*curls up*", 0.8)
        elif self.state == "puff":
            self.say(random.choice(["*PUFF!*", "*gulp* PUFF!", "I'm a balloon!"]), 1.6)
        elif self.state == "quills":
            self.say(random.choice(["*quills up!*", "Don't touch! ...jk", "Spiky mode!"]), 1.6)
        elif self.state in ("spray", "dook", "clap", "binky", "slide"):
            self.say({"spray": "*PFFSHHH!*", "dook": "Dook dook dook!", "clap": "*clap clap clap*",
                      "binky": "*BINKY!*", "slide": "Wheeeee!"}[self.state], 1.6)
        elif self.state not in ("dance", "boo"):
            self.say(self.sound())

    def on_click(self):
        if self.state == "dizzy":
            self.say(random.choice(["Stop, I'm dizzy!", "Wait... @_@", "Too many of you..."]))
            return
        if self.state == "sleep":
            self.set_state("idle", 2.5)
            self.say(random.choice(["Huh?! I'm awake!", "5 more minutes...", "*blink blink*"]))
            return
        self.happy = min(100, self.happy + 5)
        self.random_trick()

    def feed(self):
        self.set_state("eat", 5.0)
        self.food = 1.0
        self.say("Yay, food!")

    def play(self):
        self.play_until = self.t + 12
        self.set_state("chase", 999)
        self.say("Catch me... no, I catch YOU!")

    def come(self, quiet=False):
        px, py = pointer_pos()
        side = 1 if px > self.x + W / 2 else -1
        self.target = self.clamp(px - W / 2 - side * 70, py - GROUND + 50)
        self.set_state("come", 999)
        if not quiet:
            self.say("Coming!")

    def toggle_sleep(self):
        if self.state == "sleep":
            self.set_state("idle", 2)
            self.say("Good morning!")
        else:
            self.say("Good night...")
            self.set_state("sleep", random.uniform(20, 40))

    # ------------------------------------------------------------ particles
    def breathe(self, kind="flame", n=1):
        """Dragon: puffs of fire (or sleepy smoke) out of the snout."""
        x, y = self.cell_point(*FLYERS["dragon"]["snout"])
        x += 4 * self.dir
        for _ in range(n):
            self.spawn(kind, x, y)
            if kind == "flame":
                self.particles[-1].update(vx=self.dir * random.uniform(70, 120),
                                          vy=random.uniform(-18, 10), life=0.55, max=0.55,
                                          size=random.uniform(4, 7))
            else:
                self.particles[-1].update(vx=self.dir * random.uniform(5, 15),
                                          vy=random.uniform(-22, -14), life=1.6, max=1.6,
                                          size=random.uniform(3, 5))

    def squirt_ink(self):
        """Octopus: a puff of ink cloud from under the tentacles."""
        for _ in range(14):
            self.spawn("ink", W / 2 + random.uniform(-25, 25), GROUND - 10 - self.jump_y)
            self.particles[-1].update(vx=random.uniform(-45, 45), vy=random.uniform(-25, 10),
                                      life=1.3, max=1.3, size=random.uniform(5, 9))

    def spout(self):
        """Whale: a little fountain of water drops out of the blowhole."""
        if self.animal in WALKERS:
            x, y = self.cell_point(*WALKERS[self.animal]["spout"])
        else:
            bx, by = swimmer_point(self.animal, *SWIMMERS[self.animal]["blow"])
            x, y = W / 2 + (bx + SWIM_P / 2) * self.dir, GROUND + by - self.jump_y
        for i in range(9):
            self.spawn("drop", x, y)
            spread = (i - 4) * 5
            self.particles[-1].update(vx=spread + random.uniform(-3, 3),
                                      vy=random.uniform(-70, -45) + abs(spread) * 0.8,
                                      life=0.9, max=0.9, size=random.uniform(2.5, 4))

    def spawn(self, kind, x=None, y=None):
        hx = W / 2 + 30 * self.dir
        self.particles.append(dict(
            kind=kind,
            x=x if x is not None else hx + random.uniform(-12, 12),
            y=y if y is not None else GROUND - 80 - self.jump_y,
            vx=random.uniform(-12, 12), vy=random.uniform(-45, -25),
            life=1.6, max=1.6, size=random.uniform(5, 8)))

    # ------------------------------------------------------------ main loop
    def step(self, dt):
        try:
            self.update(dt)
        except Exception as e:  # never let one bad frame kill the pet
            print("pet error:", e, file=sys.stderr)
        self.win.move(self.x, self.y)
        self.win.redraw()

    def update(self, dt):
        self.t += dt
        self.state_t += dt
        s = self.state
        p = self.state_t / self.state_dur if self.state_dur else 1

        # needs
        self.hunger = min(100.0, self.hunger + dt * 0.22)
        if s == "sleep":
            self.energy = min(100.0, self.energy + dt * 4)
        else:
            self.energy = max(0.0, self.energy - dt * 0.12)
        self.happy += (50 - self.happy) * dt * 0.004
        self.pet_accum = max(0.0, self.pet_accum - dt * 150)
        self.shake = max(0.0, self.shake - dt * DIZZY_DECAY)
        self.drag_vx *= max(0.0, 1 - dt * 4)

        # eyes follow the mouse
        px, py = pointer_pos()
        hx, hy = self.head_screen()
        dx, dy = px - hx, py - hy
        d = math.hypot(dx, dy) or 1
        k = min(1.0, d / 60)
        self.look = (dx / d * k, dy / d * k)

        # blinking
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink, self.next_blink = 0.14, random.uniform(2.5, 6)
        self.blink = max(0.0, self.blink - dt)

        # speech bubble / particles
        if self.bubble:
            self.bubble[1] -= dt
            if self.bubble[1] <= 0:
                self.bubble = None
        for q in self.particles:
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["life"] -= dt
        self.particles = [q for q in self.particles if q["life"] > 0]

        self.moving = False
        if s in ("walk", "come", "chase"):
            speed = {"walk": 75, "come": 160, "chase": 270}[s] * ANIMALS[self.animal].get("speed", 1)
            if s == "chase":
                if self.t > self.play_until:
                    self.say("That was fun!")
                    self.set_state("happy", 1.5)
                    return
                self.target = self.clamp(px - W / 2, py - GROUND + 30)
            tx, ty = self.target
            ddx, ddy = tx - self.x, ty - self.y
            dist = math.hypot(ddx, ddy)
            step = speed * dt
            if dist <= max(step, 3):
                self.x, self.y = tx, ty
                if s == "walk":
                    self.choose_next()
                elif s == "come":
                    self.set_state("sit", 6)
                    self.dir = 1 if px > self.x + W / 2 else -1
                    self.say(random.choice(["Hi! :)", "Here I am!", "You called?", self.sound()]))
                elif random.random() < 0.05:   # chase: caught the cursor -> pounce
                    self.set_state("jump", 0.6)
                    self.say(random.choice(["Gotcha!", "Pounce!", self.sound()]), 1.2)
            else:
                self.x += ddx / dist * step
                self.y += ddy / dist * step
                if abs(ddx) > 2:
                    self.dir = 1 if ddx > 0 else -1
                self.moving = True
                self.walk_phase += dt * speed / 7
        elif s in ("idle", "sit"):
            if abs(dx) > 40 and d < 600:
                self.dir = 1 if dx > 0 else -1
            if self.state_t > self.state_dur:
                self.choose_next()
        elif s == "sleep":
            if self.t - self.spawn_t > 1.3:
                self.spawn_t = self.t
                self.spawn("zzz", W / 2 + 40 * self.dir, GROUND - 40)
            if self.state_t > self.state_dur:
                self.say("*stretch*")
                self.set_state("idle", 2)
        elif s == "jump":
            self.jump_y = math.sin(math.pi * min(p, 1)) * 55
            if p >= 1:
                self.after_trick()
        elif s == "spin":
            self.rot = 2 * math.pi * min(p, 1)
            self.jump_y = math.sin(math.pi * min(p, 1)) * 30
            if self.t - self.spawn_t > 0.15:
                self.spawn_t = self.t
                self.spawn("star")
            if p >= 1:
                self.after_trick()
        elif s == "happy":
            if self.t - self.spawn_t > 0.25:
                self.spawn_t = self.t
                self.spawn("heart")
            self.jump_y = abs(math.sin(self.state_t * 7)) * 6
            if p >= 1:
                self.happy = min(100, self.happy + 3)
                self.after_trick()
        elif s == "fire":      # dragon: a little burst of fire
            if self.t - self.spawn_t > 0.05 and p < 0.75:
                self.spawn_t = self.t
                self.breathe("flame", 2)
            if p >= 1:
                self.after_trick()
        elif s == "peek":      # turtle: hides in its shell, then peeks back out
            if p >= 0.7 and not self.bubble:
                self.say(random.choice(["Peekaboo!", "Is it safe?", "Hehe!"]), 1.2)
            if p >= 1:
                self.after_trick()
        elif s == "flip":      # shrimp: a quick tail-flip dash backwards
            self.x, self.y = self.clamp(self.x - self.dir * 320 * dt * (1 - p), self.y)
            self.jump_y = math.sin(math.pi * min(p, 1)) * 16
            if p >= 1:
                self.after_trick()
        elif s == "spray":     # elephant: trunk up, fountain of water
            if 0.15 < p < 0.8 and self.t - self.spawn_t > 0.12:
                self.spawn_t = self.t
                self.spout()
            if p >= 1:
                self.after_trick()
        elif s == "dook":      # ferret: excited sideways war-dance hops
            self.jump_y = abs(math.sin(self.state_t * 11)) * 12
            self.dir = 1 if int(self.state_t / 0.32) % 2 == 0 else -1
            self.x, self.y = self.clamp(self.x + self.dir * 40 * dt, self.y)
            if p >= 1:
                self.after_trick()
        elif s == "clap":      # baby seal: claps its flippers
            if self.t - self.spawn_t > 0.3:
                self.spawn_t = self.t
                self.spawn("note")
            if p >= 1:
                self.after_trick()
        elif s == "binky":     # rabbit: a big happy jump with a mid-air twist
            self.jump_y = math.sin(math.pi * min(p, 1)) * 55
            if p > 0.5 and self.state_t - dt <= 0.5 * self.state_dur:
                self.dir = -self.dir
            if p >= 1:
                self.after_trick()
        elif s == "roll":      # armadillo: curls into a ball and rolls along
            if 0.15 < p < 0.85:
                nx, ny = self.clamp(self.x + self.dir * 190 * dt, self.y)
                if abs(nx - self.x) < 0.5:
                    self.dir = -self.dir      # bonk! roll back the other way
                self.x, self.y = nx, ny
                self.roll += 190 * dt
            if p >= 1:
                self.say(random.choice(["Ta-da!", "Wheee, again!", "*pops out*"]), 1.4)
                self.after_trick()
        elif s == "slide":     # penguin: belly slide!
            self.x, self.y = self.clamp(self.x + self.dir * 230 * dt * (1 - p * 0.6), self.y)
            if p >= 1:
                self.after_trick()
        elif s in ("puff", "quills"):
            if p >= 1:
                self.after_trick()
        elif s in ("ink", "colors"):
            if s == "colors" and self.t - self.spawn_t > 0.35:
                self.spawn_t = self.t
                self.spawn("star")
            if p >= 1:
                self.after_trick()
        elif s == "boo":       # ghost: fades away... then pops back with a BOO!
            if p >= 0.5 and not self.bubble:
                self.say("BOO!", 1.2)
                self.jump_y = 0
            if p >= 1:
                self.after_trick()
        elif s == "dance":
            beat = int(self.state_t / 0.4)
            self.dir = 1 if beat % 2 == 0 else -1
            self.jump_y = abs(math.sin(self.state_t * math.pi / 0.4)) * 14
            if self.t - self.spawn_t > 0.45:
                self.spawn_t = self.t
                self.spawn("note")
            if p >= 1:
                self.after_trick()
        elif s == "eat":
            self.food = max(0.0, 1 - p)
            self.hunger = max(0.0, self.hunger - dt * 30)
            if self.t - self.spawn_t > 0.5:
                self.spawn_t = self.t
                if self.animal in SWIMMERS:     # food sprinkled from above
                    mx, _ = swimmer_point(self.animal, len(SWIMMERS[self.animal]["sprite"][0]), 0)
                    self.spawn("flake", W / 2 + (mx + 4) * self.dir + random.uniform(-8, 8),
                               GROUND - 112)
                    self.particles[-1].update(vx=random.uniform(-3, 3), vy=40)
                else:
                    self.spawn("crumb", W / 2 + 50 * self.dir, GROUND - 14)
            if p >= 1:
                self.hunger = 0
                self.happy = min(100, self.happy + 15)
                self.say("Yummy! Thank you!")
                self.set_state("happy", 1.8)
        elif s == "held":
            # swings like a pendulum when you drag it sideways
            swing = max(-0.7, min(0.7, -self.drag_vx / 2500))
            self.rot = math.sin(self.t * 5) * 0.12 + swing * self.dir
            if self.shake > DIZZY_AT and not self.bubble:
                self.say(random.choice(["Wooaah!", "Stooop!", "@_@"]), 1.0)
        elif s == "dizzy":
            # wobble and stagger from side to side
            self.rot = math.sin(self.t * 3.2) * 0.22 * max(0.3, 1 - p)
            nx = self.x + math.sin(self.t * 2.3) * 45 * dt * (1 - p)
            self.x, self.y = self.clamp(nx, self.y)
            if self.state_t > 1.2 and int(self.state_t * 2) % 3 == 0 and not self.bubble:
                self.say(random.choice(["Everything is spinning...", "@_@", "Which way is up?",
                                        "Ugh... my head", "So many stars..."]), 1.4)
            if p >= 1:
                self.say(random.choice(["I'm okay!", "Phew... don't do that again!",
                                        "That was... fun?"]))
                self.set_state("sit", 3)

        # flyers take off when they move or get excited, and land to rest
        if self.animal in FLYERS:
            flying = self.moving or s in ("chase", "come", "held", "dance", "spin", "jump")
            self.fly += ((1.0 if flying else 0.0) - self.fly) * min(1.0, dt * 4)
        if self.animal == "dragon":
            if s == "sleep" and random.random() < dt * 0.5:
                self.breathe("smoke")
            elif s in ("idle", "happy") and random.random() < dt * 0.08:
                self.breathe("flame", 4)

        # swimmers: the koi blows bubbles, whales spout water from their blowhole
        if self.animal in SWIMMERS and s not in ("held", "eat"):
            blow = SWIMMERS[self.animal]["blow"]
            if blow is None and random.random() < dt * (0.15 if s == "sleep" else 0.5):
                hx, hy = self.head_screen()
                self.spawn("bubble", hx - self.x + 16 * self.dir, hy - self.y + 4)
                self.particles[-1].update(vx=random.uniform(-4, 4),
                                          vy=random.uniform(-38, -24),
                                          size=random.uniform(2.5, 4.5))
            elif blow and random.random() < dt * (0.05 if s == "sleep" else
                                                  0.6 if s in ("happy", "dance") else 0.12):
                self.spout()

        # say hi to other pets nearby
        if self.app and s in ("walk", "idle", "sit"):
            for o in self.app.pets:
                if o is self or o.state not in ("walk", "idle", "sit"):
                    continue
                if (math.hypot(o.x - self.x, o.y - self.y) < 110
                        and self.t - self.last_greet > 40 and o.t - o.last_greet > 40):
                    self.last_greet, o.last_greet = self.t, o.t
                    self.dir = 1 if o.x > self.x else -1
                    o.dir = -self.dir
                    self.say("Hi friend!")
                    o.say(o.sound())
                    self.set_state("happy", 2)
                    o.set_state("happy", 2)
                    break

    # ------------------------------------------------------------ input
    # The window backends call these with screen (root) coordinates.
    def on_press(self, xr, yr, button, native=None):
        if button == 1:
            self.press = (xr, yr, self.x, self.y)
            self.dragging = False
            self.last_drag = (xr, yr, time.monotonic())
        elif button == 3 and self.app:
            self.app.show_menu(self, xr, yr, native)

    def on_leave(self):
        self.last_mouse = None

    def on_motion(self, xr, yr):
        e = SimpleNamespace(x_root=xr, y_root=yr)
        if self.press:
            dx, dy = e.x_root - self.press[0], e.y_root - self.press[1]
            if not self.dragging and math.hypot(dx, dy) > 6:
                self.dragging = True
                self.set_state("held", 9999)
                self.say(random.choice(["Whoa!", "Wheee!", "Hey! Put me down!"]))
            if self.dragging:
                self.x, self.y = self.press[2] + dx, self.press[3] + dy
                self.win.move(self.x, self.y)
                # measure how fast it's being shaken
                now = time.monotonic()
                lx, ly, lt = self.last_drag
                step = math.hypot(e.x_root - lx, e.y_root - ly)
                self.shake = min(DIZZY_AT * 2.5, self.shake + step)
                vdt = max(now - lt, 0.004)
                self.drag_vx = 0.7 * self.drag_vx + 0.3 * (e.x_root - lx) / vdt
                self.last_drag = (e.x_root, e.y_root, now)
        else:
            # rubbing the mouse over the pet = petting
            if self.last_mouse:
                self.pet_accum += math.hypot(e.x_root - self.last_mouse[0],
                                             e.y_root - self.last_mouse[1])
            self.last_mouse = (e.x_root, e.y_root)
            if self.pet_accum > 700 and self.state not in ("sleep", "eat", "held", "happy"):
                self.pet_accum = 0
                self.happy = min(100, self.happy + 12)
                self.say(ANIMALS[self.animal]["pet_msg"])
                self.set_state("happy", 2.2)

    def on_release(self, button):
        if button != 1 or not self.press:
            return
        if self.dragging:
            self.dragging = False
            self.x, self.y = self.clamp(self.x, self.y)
            if self.shake > DIZZY_AT:
                # the harder it was shaken, the longer it stays dizzy
                self.set_state("dizzy", 3 + min(4.0, (self.shake - DIZZY_AT) / 600))
                self.say("Wooaaah... @_@")
                self.happy = max(0, self.happy - 5)
            else:
                self.set_state("idle", 2)
                self.say(random.choice(["Phew!", "Hehe, again!", "Thanks for the ride", "New spot!"]))
            self.shake = 0.0
        else:
            self.on_click()
        self.press = None

    # ------------------------------------------------------------ drawing
    def render(self, ctx):
        """Draw one frame into a W x H transparent canvas."""
        ctx.set_operator(cairo.OPERATOR_SOURCE)
        ctx.set_source_rgba(0, 0, 0, 0)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)
        self.draw_pet(ctx, W / 2, GROUND)
        if self.expression() == "dizzy":
            self.draw_dizzy_stars(ctx)
        self.draw_particles(ctx)
        self.draw_bubble(ctx)

    def pose(self):
        return {"sit": "sit", "sleep": "lie"}.get(self.state, "stand")

    def expression(self):
        if self.state == "dizzy" or (self.state == "held" and self.shake > DIZZY_AT):
            return "dizzy"
        if self.state == "sleep" or self.blink > 0:
            return "closed"
        if self.state in ("happy", "dance", "spin", "eat", "fire"):
            return "happy"
        if self.state in ("boo", "flip", "ink", "puff", "quills") or (self.state == "peek"
                                                     and self.state_t < 1.4):
            return "surprised"
        if self.state in ("colors", "dook", "clap", "binky", "slide", "spray", "roll"):
            return "happy"
        if self.state == "held":
            return "surprised"
        return "normal"

    def draw_pet(self, ctx, cx, gy):
        a = ANIMALS[self.animal]
        # shadow
        lift = self.jump_y + (self.hover if self.animal in FLYERS else 0)
        sh = max(0.4, 1 - lift / 110)
        sw = {"koi": 50, "goldfish": 40, "orca": 46, "bluewhale": 58, "ghost": 26,
              "parrot": 24, "dragon": 44, "snail": 36, "turtle": 46, "shrimp": 40,
              "octopus": 30, "elephant": 52, "ferret": 46, "seal": 44, "rabbit": 36,
              "penguin": 26, "armadillo": 44, "pufferfish": 34,
              "porcupine": 44}.get(self.animal, 36)
        ellipse(ctx, cx, gy + 1, sw * sh, 5 * sh)
        fill(ctx, (0, 0, 0), (0.16 if self.state != "held" else 0.07)
             * (self.ghost_alpha() if self.animal == "ghost" else 1))

        ctx.save()
        ctx.translate(cx, gy - self.jump_y)
        if self.rot and self.animal in PIXEL_PETS and self.state in ("dizzy", "held"):
            ctx.translate(round(self.rot * 45), 0)     # pixel art: sway, don't tilt
        elif self.rot:
            ctx.translate(0, -32)
            ctx.rotate(self.rot * self.dir)
            ctx.translate(0, 32)
        ctx.save()
        ctx.scale(self.dir, 1)
        if self.animal in SWIMMERS or self.animal == "ghost":
            (self.draw_ghost if self.animal == "ghost" else self.draw_swimmer)(ctx)
            ctx.restore()
            ctx.restore()
            return
        if self.animal in FLYERS or self.animal in GROUND_SPRITES:
            if self.state == "eat":
                self.draw_bowl(ctx, {"parrot": 46, "dragon": 70, "snail": 62, "turtle": 72,
                                     "octopus": 50, "elephant": 80, "ferret": 70, "seal": 66,
                                     "rabbit": 58, "penguin": 42,
                                     "armadillo": 70, "porcupine": 70}[self.animal])
            if self.animal in WALKERS:
                self.draw_walker(ctx)
            else:
                {"snail": self.draw_snail, "turtle": self.draw_turtle,
                 "octopus": self.draw_octopus}.get(self.animal, self.draw_flyer)(ctx)
            ctx.restore()
            ctx.restore()
            return
        if self.animal == "crab":
            if self.state == "eat":
                self.draw_bowl(ctx, 66)
            ctx.restore()
            self.draw_crab(ctx)
            ctx.restore()
            return
        if self.state == "eat":
            self.draw_bowl(ctx)
        hx, hy = self.draw_body(ctx, a, self.pose())
        ctx.restore()
        self.draw_face(ctx, a, hx * self.dir, hy, self.expression())
        ctx.restore()

    def draw_crab(self, ctx):
        """Chunky pixel-art crab. Origin = centre of the feet."""
        P = 6
        body = ANIMALS["crab"]["body"]
        under = shade(body, 0.82)
        eye = (0.12, 0.08, 0.07)
        pose, expr = self.pose(), self.expression()
        down = 2 if pose in ("sit", "lie") else 0      # sitting/sleeping: body on the ground
        left, top = -8 * P, -10 * P

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, w=1, h=1, color=body):
            ctx.rectangle(left + c * P, top + (r + down) * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        # legs (rows 8-9), alternate when walking
        if not down:
            for i, c in enumerate((4, 6, 9, 11)):
                if self.state == "held":
                    lift = int(math.sin(self.t * 10 + i * 1.7) > 0)
                    px(c, 8 + lift, 1, 2 - lift + 1, under)
                elif self.state in ("jump", "spin") or self.jump_y > 6:
                    px(c, 8, 1, 1, under)
                elif self.moving and (math.sin(self.walk_phase) > 0) == (i % 2 == 0):
                    px(c, 8, 1, 1, under)
                else:
                    px(c, 8, 1, 2, under)

        # claws: wave when excited, otherwise a gentle idle bob
        excited = self.state in ("happy", "dance", "held", "chase", "spin")
        for side in (-1, 1):
            if excited:
                lift = -1 if math.sin(self.t * 10 + (side > 0) * math.pi) > 0 else 0
            else:
                lift = -1 if (pose == "stand" and math.sin(self.t * 1.5 + side) > 0.85) else 0
            if pose == "lie":
                lift = 1
            c0 = 0 if side < 0 else 13           # claw columns c0..c0+2
            arm = 2 if side < 0 else 13
            px(arm, 4 + max(lift, 0), 1, 1)       # arm joining the body
            px(c0, 2 + lift, 3, 2)               # claw block
            px(c0, 1 + lift)                     # upper pincer prongs
            px(c0 + 2, 1 + lift)

        # body
        px(3, 3, 10, 4)
        px(3, 7, 10, 1, under)

        # eyes follow the mouse (one pixel of travel)
        lx = max(-1, min(1, round(self.look[0] * 1.4)))
        ly = -1 if self.look[1] < -0.6 else 0
        for c in (5, 10):
            if expr == "dizzy":
                # X eyes that flip to + and back, like they're spinning
                if int(self.t * 6) % 2 == 0:
                    for dc, dr in ((-1, 3), (1, 3), (0, 4), (-1, 5), (1, 5)):
                        px(c + dc, dr, 1, 1, eye)
                else:
                    for dc, dr in ((0, 3), (-1, 4), (0, 4), (1, 4), (0, 5)):
                        px(c + dc, dr, 1, 1, eye)
            elif expr == "closed":
                px(c - (1 if c == 5 else 0), 5, 2, 1, eye)
            elif expr == "happy":
                px(c - 1, 5, 1, 1, eye)
                px(c, 4, 1, 1, eye)
                px(c + 1, 5, 1, 1, eye)
            elif expr == "surprised":
                px(c - 1 + (c == 5), 4, 2, 2, eye)
            else:
                px(c + lx, 4 + ly, 1, 2, eye)
        if expr == "happy" or self.happy > 85:
            px(4, 6, 1, 1, PINK)
            px(11, 6, 1, 1, PINK)
        if self.state == "eat" and math.sin(self.t * 14) > 0:
            px(7, 6, 2, 1, eye)
        ctx.restore()

    def draw_swimmer(self, ctx):
        """Pixel-art koi / orca / blue whale: floats above the ground and wiggles its tail
        as it swims. Called with the context already mirrored so it faces self.dir."""
        spec = SWIMMERS[self.animal]
        self.sprite_top = None
        if self.animal == "pufferfish" and self.puff_amount() > 0:
            return self.draw_puffball(ctx, self.puff_amount())
        sprite, colors = spec["sprite"], spec["colors"]
        P = SWIM_P
        pose, expr = self.pose(), self.expression()
        rows, cols = len(sprite), len(sprite[0])
        # hover: swims above the ground, rests on it while asleep
        if pose == "lie":
            hover = 1
        else:
            hover = (14 if pose == "stand" else 7) + round(math.sin(self.t * 2.2) * 3)
        left, top = -cols * P // 2, -hover - rows * P

        # body wave: the tail end swings up and down, the head stays put
        fast = self.state in ("held", "chase", "dance", "happy", "spin", "come", "flip")
        if self.moving or fast:
            phase, amp = (self.walk_phase * 0.6 if self.moving else self.t * 14), 1.4
        elif pose == "lie":
            phase, amp = self.t * 1.5, 0.4
        else:
            phase, amp = self.t * 4, 0.8
        flap = math.sin(self.t * (12 if fast or self.moving else 5)) > 0

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        swing = math.sin(phase)

        def wave(c):     # tail moves as one piece, the back of the body half as much
            weight = 1.0 if c <= 4 else 0.5 if c <= 8 else 0.0
            return round(swing * amp * weight)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + (r + wave(c)) * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        eye = spec["eye_color"]
        for r, row in enumerate(sprite):
            for c, ch in enumerate(row):
                if ch == ".":
                    continue
                color = colors[ch]
                if r == rows - 1 and c > cols * 0.6 and flap and pose != "lie":
                    px(c, r - 1, shade(color, 0.92))      # front fin paddles
                    continue
                if ch == "m" and self.state == "eat" and math.sin(self.t * 14) > 0:
                    color = eye                           # mouth opens: nom
                px(c, r, color)

        ec, er = spec["eye"]
        self.pixel_eye(px, ec, er, eye, expr, big=spec.get("big_eye", False))
        if expr == "happy" or self.happy > 85:
            px(ec - 1, er + 2, PINK)
        ctx.restore()

    def puff_amount(self):
        """Pufferfish: 0 = normal fish, 1 = fully puffed. Puffs up when clicked (its
        trick) or picked up, then slowly lets the air out."""
        if self.state == "held":
            return 1.0
        if self.state != "puff":
            return 0.0
        p = self.state_t / self.state_dur
        if p < 0.12:
            return p / 0.12                       # POP! inflate fast
        if p > 0.75:
            return max(0.0, (1 - p) / 0.25)       # ...and slowly deflate
        return 1.0

    def draw_puffball(self, ctx, amount):
        """Pufferfish puffed up into a round, spiky ball. Context is already mirrored."""
        P = SWIM_P
        colors = PUFFER_COLORS
        R = 4 + round(4 * amount)                 # radius in sprite pixels
        hover = 14 + round(math.sin(self.t * 2.2) * 3)
        cy = -hover - (R + 1) * P                 # centre of the ball
        self.sprite_top = GROUND - self.jump_y + cy - (R + 2) * P
        expr = self.expression()
        spike = shade(colors["y"], 0.75)
        eye = SWIMMERS["pufferfish"]["eye_color"]

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):            # c, r measured from the ball centre
            ctx.rectangle(c * P, cy + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        # little tail and fins sticking out of the ball
        wag = 1 if math.sin(self.t * 8) > 0 else 0
        for dr in (-1, 0, 1):
            px(-R - 2, dr + wag - (1 if dr else 0), colors["t"])
        px(-R - 1, 0, colors["t"])
        # spikes all around the outside
        n = 12 + 2 * R
        for k in range(n):
            a = 2 * math.pi * k / n + 0.2
            px(math.floor(math.cos(a) * (R + 0.9)), math.floor(math.sin(a) * (R + 0.9)), spike)
        # the ball: yellow on top, pale belly underneath, a few spots
        for i in range(-R, R):
            for j in range(-R, R):
                x, y = i + 0.5, j + 0.5
                if x * x + y * y > R * R:
                    continue
                col = colors["w"] if y > R * 0.25 else colors["y"]
                if col == colors["y"] and (i * 7 + j * 5) % 9 == 0 and abs(i) < R - 1:
                    col = colors["k"]
                px(i, j, col)
        # face at the front: big eyes and a little "o" mouth
        ec, er = max(1, R // 2 - 1), -max(1, R // 3)
        self.pixel_eye(px, ec, er, eye, expr, big=True)
        px(R - 1, 1, colors["m"], 1, 2 if amount > 0.6 else 1)
        if amount > 0.5:
            px(ec - 1, er + 3, PINK)
        ctx.restore()

    def pixel_eye(self, px, ec, er, eye, expr, big=False):
        """Shared pixel-art eye: follows the mouse, blinks, ^ when happy, X when dizzy.
        big=True: a 2x2 eye with a shine that shows where it's looking."""
        if big and expr == "normal":
            lx = self.look[0] * self.dir
            px(ec, er, eye, 2, 2)
            px(ec + (1 if lx > 0.3 else 0), er + (0 if self.look[1] < 0.5 else 1), (1, 1, 1))
            return
        if big and expr == "closed":
            px(ec, er + 1, eye, 2)
            return
        if big and expr == "happy":
            px(ec - 1, er + 1, eye)
            px(ec, er, eye, 2)
            px(ec + 2, er + 1, eye)
            return
        if big and expr == "surprised":
            px(ec, er - 1, eye, 2, 3)
            px(ec, er - 1, (1, 1, 1))             # shine: wide-eyed, not angry
            return
        if expr == "dizzy":
            if int(self.t * 6) % 2 == 0:
                for dc, dr in ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)):
                    px(ec + dc, er + dr, eye)
            else:
                for dc, dr in ((0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)):
                    px(ec + dc, er + dr, eye)
        elif expr == "closed":
            px(ec, er, eye, 2)
        elif expr == "happy":
            px(ec - 1, er, eye)
            px(ec, er - 1, eye)
            px(ec + 1, er, eye)
        elif expr == "surprised":
            px(ec, er - 1, eye, 2, 2)
        else:
            lx = self.look[0] * self.dir
            ly = -1 if self.look[1] < -0.6 else 0
            px(ec + (1 if lx > 0.3 else 0), er + ly, eye)

    def draw_flyer(self, ctx):
        """Pixel parrot / dragon. Perched: wings folded. Flying: hovers and flaps.
        Called with the context already mirrored so it faces self.dir."""
        spec = FLYERS[self.animal]
        sprite, colors, P = spec["sprite"], spec["colors"], spec["P"]
        expr = self.expression()
        rows, cols = len(sprite), len(sprite[0])
        bob = round(math.sin(self.t * 6) * 3) if self.fly > 0.3 else 0
        self.hover = round(self.fly * spec["height"]) + bob
        left, top = -cols * P // 2, -self.hover - rows * P
        self.sprite_top = GROUND - self.jump_y + top - 3 * P

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        def grid(g, dc=0, dr=0):
            for r, row in enumerate(g):
                for c, ch in enumerate(row):
                    if ch != ".":
                        px(c + dc, r + dr, colors[ch])

        # wings behind the body: flapping when flying, folded when perched
        if self.fly > 0.3:
            fast = 18 if self.state == "held" else 13
            dc, dr, g = spec["up"] if math.sin(self.t * fast) > 0 else spec["down"]
            grid(g, dc, dr)
        flying = self.fly > 0.5
        for r, row in enumerate(sprite):
            for c, ch in enumerate(row):
                if ch == "." or (flying and ch == spec["feet"] and r >= rows - 3):
                    continue                     # tuck the feet in while flying
                px(c, r, colors[ch])
        if spec["fold"] and self.fly <= 0.3:
            dc, dr, g = spec["fold"]
            grid(g, dc, dr)

        mc, mr = spec["mouth"]
        if (self.state == "eat" and math.sin(self.t * 14) > 0) or self.state == "fire":
            px(mc, mr, colors[spec["mouth_open"]], 2)     # mouth open
        ec, er = spec["eye"]
        self.pixel_eye(px, ec, er, (0.08, 0.06, 0.1), expr)
        if expr == "happy" or self.happy > 85:
            px(ec - 1, er + 2, PINK)
        ctx.restore()

    def draw_snail(self, ctx):
        """Pixel snail: eye stalks that look around, inches forward, and hides in its
        shell to sleep. Called with the context already mirrored."""
        P = 5
        expr = self.expression()
        rows, cols = len(SNAIL_SPRITE), len(SNAIL_SPRITE[0])
        hiding = self.state == "sleep"
        self.hover = 0
        left, top = -cols * P // 2, -rows * P
        self.sprite_top = GROUND - self.jump_y + top
        # inching along: the head stretches forward a pixel, then the shell catches up
        stretch = 1 if self.moving and math.sin(self.walk_phase * 0.8) > 0 else 0
        body = SNAIL_COLORS["s"]
        eye = (0.1, 0.08, 0.1)

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + (c + (stretch if c >= 11 else 0)) * P, top + r * P,
                          w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        for r, row in enumerate(SNAIL_SPRITE):
            for c, ch in enumerate(row):
                if ch == ".":
                    continue
                if hiding and ch == "s":
                    continue                   # tucked away inside the shell
                # while hiding, the shell settles down onto the ground
                px(c, r + (1 if hiding else 0), SNAIL_COLORS[ch])
        if hiding:
            ctx.restore()
            return

        # eye stalks: from the head up to the eyes, which look where the mouse is
        lx = self.look[0] * self.dir
        look = 1 if lx > 0.4 else -1 if lx < -0.4 else 0
        tall = 1 if expr == "surprised" else 0
        for i, (base, tip) in enumerate(((12, 11), (14, 15))):
            tip += look
            if expr == "happy":
                tip += round(math.sin(self.t * 9 + i * math.pi))
            elif expr == "dizzy":
                tip += round(math.sin(self.t * 6 + i * math.pi) * 1.6)
            tip_r = -tall
            px(base, 3, body)
            px((base + tip) // 2 if abs(tip - base) > 1 else base, 2, body)
            px(tip, 1 - tall, body)
            if tall:
                px(tip, 0, body)
            if expr == "closed":
                px(tip, tip_r, shade(body, 0.75))
            elif expr == "dizzy":
                px(tip, tip_r, eye)
            elif expr == "surprised":
                px(tip, tip_r - 1, eye, 1, 2)
            else:
                px(tip, tip_r, eye)
        # face
        if self.state == "eat" and math.sin(self.t * 14) > 0:
            px(14, 7, eye, 1, 2)
        elif expr != "closed":
            px(14, 7, eye)
        if expr == "happy" or self.happy > 85:
            px(13, 6, PINK)
        ctx.restore()

    def draw_walker(self, ctx):
        """Elephant / ferret / baby seal / rabbit / penguin. Called with the context
        already mirrored so the pet faces self.dir."""
        spec = WALKERS[self.animal]
        if "ball" in spec and self.curled():
            return self.draw_ball(ctx, spec)
        sprite, colors, P = spec["sprite"], spec["colors"], 5
        ec, er = spec["eye"]
        bx, by = spec["blush"]
        if self.state == "slide" and "slide" in spec:          # penguin belly slide
            sprite = spec["slide"]["sprite"]
            (ec, er), (bx, by) = spec["slide"]["eye"], spec["slide"]["blush"]
        expr = self.expression()
        rows, cols = len(sprite), len(sprite[0])
        gait = spec["gait"]
        phase = self.walk_phase * 0.9

        # how this animal moves
        dx = dy = 0
        lifted = None                         # which leg group is mid-step
        if self.moving:
            step = math.sin(phase) > 0
            if gait in ("walk", "waddle"):
                lifted = "L" if step else "l"
            if gait == "waddle":
                dx = 1 if step else -1        # sway side to side
            elif gait == "scoot":
                dy = -1 if step else 0        # flop... flop...
            elif gait == "hop":
                dy = -round(abs(math.sin(phase * 0.5)) * 4)
        elif gait == "waddle" and self.state in ("happy", "dance"):
            dx = 1 if math.sin(self.t * 10) > 0 else -1
        self.hover = -dy * P
        left = -cols * P // 2 + dx * P
        top = -rows * P + dy * P
        self.sprite_top = GROUND - self.jump_y + top

        alt = spec.get("alt")
        alt_on = alt and self.state in alt["states"] and (
            not alt.get("blink") or math.sin(self.t * 16) > 0)

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        cells = {}
        for r, row in enumerate(sprite):
            for c, ch in enumerate(row):
                if ch == "." or (alt_on and ch == alt["hide"]):
                    continue
                if ch == lifted and r == rows - 1:
                    continue                  # this leg is mid-step
                cells[(c, r)] = colors[ch]
        if alt_on:
            dc, dr, g = alt["grid"]
            for r, row in enumerate(g):
                for c, ch in enumerate(row):
                    if ch != ".":
                        cells[(c + dc, r + dr)] = colors[ch]
        if spec.get("outline"):               # pale pets get a soft outline
            for (c, r) in cells:
                for oc, orr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if (c + oc, r + orr) not in cells:
                        px(c + oc, r + orr, spec["outline"])
        for (c, r), col in cells.items():
            px(c, r, col)

        eye = spec.get("eye_color", (0.08, 0.06, 0.1))
        self.pixel_eye(px, ec, er, eye, expr, big=spec.get("big_eye", False))
        if expr == "happy" or self.happy > 85:
            px(bx, by, PINK)
        if self.state == "eat" and math.sin(self.t * 14) > 0:
            px(bx + 2, by, eye)
        ctx.restore()

    def curled(self):
        """Armadillo is rolled up: asleep, picked up, or in the middle of its roll trick."""
        if self.state == "roll":
            p = self.state_t / self.state_dur
            return 0.1 < p < 0.92
        return self.state in WALKERS[self.animal]["ball"]["states"]

    def draw_ball(self, ctx, spec):
        """Armadillo curled into a ball. Its bands slide past as it rolls."""
        P, R = 5, spec["ball"]["radius"]
        colors = spec["colors"]
        light, band = colors["S"], colors["s"]
        edge = shade(band, 0.85)
        wobble = round(math.sin(self.t * 9)) if self.state == "held" else 0
        self.hover = 0
        top = -2 * R * P
        self.sprite_top = GROUND - self.jump_y + top
        shift = self.roll / P / 1.5            # rolling forward moves the stripes back

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)
        for i in range(2 * R):
            for j in range(2 * R):
                x, y = i - R + 0.5, j - R + 0.5
                d = math.hypot(x, y)
                if d > R:
                    continue
                if d > R - 1:
                    col = edge
                else:
                    # curved bands: stripes that bow around the ball, scrolling as it rolls
                    u = x + y * y * 0.12 - shift
                    col = band if int(math.floor(u / 1.5)) % 2 == 0 else light
                    if x < -R * 0.3 and y < -R * 0.3 and d < R - 2:
                        col = shade(col, 1.12)       # shine
                ctx.rectangle((i - R + wobble) * P, top + j * P, P, P)
                ctx.set_source_rgb(*[min(1.0, c) for c in col])
                ctx.fill()
        if self.state == "sleep":               # the tip of its nose peeks out
            ctx.rectangle((R - 1 + wobble) * P, top + (2 * R - 3) * P, P, P)
            ctx.set_source_rgb(*colors["n"])
            ctx.fill()
        ctx.restore()

    def draw_turtle(self, ctx):
        """Pixel turtle: plods along on four little legs, hides in its shell to sleep
        (and for its peekaboo trick). Called with the context already mirrored."""
        P = 5
        expr = self.expression()
        rows, cols = len(TURTLE_SPRITE), len(TURTLE_SPRITE[0])
        hiding = self.state == "sleep" or (self.state == "peek" and self.state_t < 1.4)
        self.hover = 0
        left, top = -cols * P // 2, -rows * P
        self.sprite_top = GROUND - self.jump_y + top
        step = math.sin(self.walk_phase * 0.9) > 0 if self.moving else None
        lifted = {(3, 4, 13, 14): step is True, (5, 6, 11, 12): step is False}

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        for r, row in enumerate(TURTLE_SPRITE):
            for c, ch in enumerate(row):
                if ch == ".":
                    continue
                if hiding:
                    if ch in "hLt":
                        continue                       # tucked inside the shell
                    px(c, r + 2, TURTLE_COLORS[ch])    # shell rests on the ground
                    continue
                if ch == "L" and r == rows - 1 and any(c in k and v for k, v in lifted.items()):
                    continue                           # this leg is mid-step
                px(c, r, TURTLE_COLORS[ch])
        if not hiding:
            ec, er = 19, 3
            self.pixel_eye(px, ec, er, (0.1, 0.08, 0.1), expr)
            if self.state == "eat" and math.sin(self.t * 14) > 0:
                px(20, 5, (0.1, 0.08, 0.1))
            if expr == "happy" or self.happy > 85:
                px(18, 4, PINK)
        ctx.restore()

    def draw_octopus(self, ctx):
        """Pixel octopus: floats and bobs, tentacles wiggle, changes colour for its
        'colors' trick. Called with the context already mirrored."""
        import colorsys
        P = 5
        expr = self.expression()
        head_rows, cols = len(OCTOPUS_HEAD), len(OCTOPUS_HEAD[0])
        rows = head_rows + OCTOPUS_LEN
        bob = math.sin(self.t * (3.4 if self.moving else 2.0))
        self.hover = (2 if self.state == "sleep" else 12) + round(bob * 3)
        left, top = -cols * P // 2, -self.hover - rows * P
        self.sprite_top = GROUND - self.jump_y + top

        body, light = ANIMALS["octopus"]["body"], ANIMALS["octopus"]["belly"]
        if self.state == "colors":     # cycle through the rainbow, then back to pink
            fade = math.sin(math.pi * min(1.0, self.state_t / self.state_dur))
            hshift = self.state_t * 0.8 * fade

            def hue(c):
                h, l, s_ = colorsys.rgb_to_hls(*c)
                return colorsys.hls_to_rgb((h + hshift) % 1.0, l, s_)
            body, light = hue(body), hue(light)
        dark = shade(body, 0.82)
        eye = (0.12, 0.07, 0.12)

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        # tentacles: each one ripples sideways, tips curl outwards
        fast = self.moving or self.state in ("held", "dance", "happy", "chase", "colors")
        speed = 10 if fast else 3 if self.state != "sleep" else 1.2
        for k, base in enumerate(OCTOPUS_TENTACLES):
            off = 0
            for i in range(OCTOPUS_LEN):
                r = head_rows + i
                off = round(math.sin(self.t * speed + k * 1.3 + i * 0.9) * i / 3)
                px(base + off, r, body if i < OCTOPUS_LEN - 1 else dark, 2)
                if i in (1, 3):
                    px(base + off + (1 if k < 2 else 0), r, light)      # suckers
            curl = -1 if k < 2 else 2
            px(base + off + curl, head_rows + OCTOPUS_LEN - 1, dark)
        for r, row in enumerate(OCTOPUS_HEAD):
            for c, ch in enumerate(row):
                if ch != ".":
                    px(c, r, light if ch == "P" else body)

        # face: big eyes that follow the mouse
        lx = self.look[0] * self.dir
        ex = 1 if lx > 0.4 else -1 if lx < -0.4 else 0
        ey = -1 if self.look[1] < -0.6 else 0
        for c in (4, 10):
            if expr == "dizzy":
                c += -1 if c == 4 else 1
                pts = (((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)) if int(self.t * 6) % 2 == 0
                       else ((0, -1), (-1, 0), (0, 0), (1, 0), (0, 1)))
                for dc, dr in pts:
                    px(c + dc, 6 + dr, eye)
            elif expr == "closed":
                px(c, 6, eye, 2)
            elif expr == "happy":
                px(c - 1, 6, eye)
                px(c, 5, eye, 2)
                px(c + 2, 6, eye)
            elif expr == "surprised":
                px(c, 4, eye, 2, 3)
            else:
                px(c + ex, 5 + ey, eye, 2, 2)
        if expr == "happy" or self.happy > 70 or self.state == "sleep":
            px(2, 7, PINK, 2)
            px(12, 7, PINK, 2)
        if expr == "surprised" or (self.state == "eat" and math.sin(self.t * 14) > 0):
            px(7, 7, eye, 2, 2)                 # little "o" mouth
        elif expr != "closed":
            px(7, 8, eye, 2)
        ctx.restore()

    def ghost_alpha(self):
        if self.state == "boo":
            p = min(1.0, self.state_t / self.state_dur)
            return 0.05 + 0.87 * abs(math.cos(math.pi * p))    # fade out, pop back in
        return 0.6 if self.state == "sleep" else 0.92

    def draw_ghost(self, ctx):
        """Pixel-art ghost: floats and bobs, wispy tail, a little see-through.
        Called with the context already mirrored so it faces self.dir."""
        P = 4
        pose, expr = self.pose(), self.expression()
        rows, cols = len(GHOST_SPRITE), len(GHOST_SPRITE[0])
        bob = math.sin(self.t * (3.2 if self.moving else 2.0))
        hover = (5 if pose == "lie" else 9 if pose == "sit" else 14) + round(bob * 4)
        left, top = -cols * P // 2, -hover - rows * P
        fast = self.moving or self.state in ("held", "chase", "dance", "happy", "spin")

        def sway(r):    # the tail ripples sideways, the head stays still
            if r < 11:
                return 0
            return round(math.sin(self.t * (9 if fast else 3.5) - r * 0.8) * (r - 10) / 4)

        cells = {(c + sway(r), r): ch for r, row in enumerate(GHOST_SPRITE)
                 for c, ch in enumerate(row) if ch != "."}

        ctx.save()
        ctx.set_antialias(cairo.ANTIALIAS_NONE)
        ctx.push_group()

        def px(c, r, color, w=1, h=1):
            ctx.rectangle(left + c * P, top + r * P, w * P, h * P)
            ctx.set_source_rgb(*color)
            ctx.fill()

        # arms: up and waving when excited, a gentle flutter otherwise
        if self.state in ("held", "dance", "happy", "chase", "boo"):
            arm_r = [5 if math.sin(self.t * 10 + i * math.pi) > 0 else 6 for i in (0, 1)]
        elif pose == "lie":
            arm_r = [9, 9]
        else:
            arm_r = [8 - (math.sin(self.t * 2 + i) > 0.8) for i in (0, 1)]
        arms = [(-1, arm_r[0]), (cols, arm_r[1])]

        # outline first (every empty neighbour of the body), then the body on top
        body = set(cells) | set(arms)
        for (c, r) in body:
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (c + dc, r + dr) not in body:
                    px(c + dc, r + dr, GHOST_LINE)
        for (c, r), ch in cells.items():
            px(c, r, GHOST_COLORS[ch])
        for (c, r) in arms:
            px(c, r, GHOST_COLORS["w"])

        # face (sits a little towards the way it's facing)
        eye = (0.16, 0.12, 0.22)
        lx = self.look[0] * self.dir
        ex = 1 if lx > 0.3 else -1 if lx < -0.5 else 0
        ey = -1 if self.look[1] < -0.6 else 1 if self.look[1] > 0.6 else 0
        for c in (5, 9):
            if expr == "dizzy":
                c += -1 if c == 5 else 1          # spread out so the X eyes don't touch
                if int(self.t * 6) % 2 == 0:
                    for dc, dr in ((-1, 4), (1, 4), (0, 5), (-1, 6), (1, 6)):
                        px(c + dc, dr, eye)
                else:
                    for dc, dr in ((0, 4), (-1, 5), (0, 5), (1, 5), (0, 6)):
                        px(c + dc, dr, eye)
            elif expr == "closed":
                px(c - 1, 6, eye, 2)
            elif expr == "happy":
                px(c - 1, 6, eye)
                px(c, 5, eye)
                px(c + 1, 6, eye)
            elif expr == "surprised":
                px(c - 1, 4, eye, 2, 3)
            else:
                px(c + ex, 5 + ey, eye, 1, 2)
        if expr == "happy" or self.happy > 70 or self.state == "sleep":
            px(2, 8, PINK, 2)
            px(10, 8, PINK, 2)
        if expr == "surprised" or self.state == "eat" and math.sin(self.t * 14) > 0:
            px(7, 8, eye, 1, 2)                   # little "o" mouth
        elif expr != "closed":
            px(7, 8, eye)

        ctx.pop_group_to_source()
        ctx.paint_with_alpha(self.ghost_alpha())
        ctx.restore()

    def draw_tail(self, ctx, a, x, y, pose):
        c = a["body"]
        fast = self.state in ("happy", "dance", "chase")
        sway = math.sin(self.t * (12 if fast else 2.2)) * (9 if fast else 5)
        kind = a["tail"]
        if kind == "pom":
            ellipse(ctx, x - 3, y + 2, 7.5, 7.5)
            fill_stroke(ctx, a["belly"])
            return
        if pose in ("sit", "lie") and kind in ("long", "bushy"):
            w = 8 if kind == "long" else 15

            def p():
                ctx.move_to(x, y)
                ctx.curve_to(x - 20, y + 6, x - 12, -2, x + 22 + sway * 0.3, -3)
            stroke_path(ctx, p, c, w)
            if kind == "bushy":
                ellipse(ctx, x + 24 + sway * 0.3, -4, 7, 6)
                fill(ctx, a["belly"])
            return
        if kind == "short":
            def p():
                ctx.move_to(x, y)
                ctx.line_to(x - 11 + sway * 0.6, y - 16)
            stroke_path(ctx, p, c, 7)
            return
        if kind == "long":
            def p():
                ctx.move_to(x, y)
                ctx.curve_to(x - 22, y - 4, x - 18 + sway, y - 30, x - 8 + sway, y - 40)
            stroke_path(ctx, p, c, 7.5)
            return
        # bushy fox tail
        tip = (x - 30, y - 18 + sway)

        def p():
            ctx.move_to(x, y)
            ctx.curve_to(x - 20, y + 8, x - 30, y, tip[0], tip[1])
        stroke_path(ctx, p, c, 15)
        ellipse(ctx, tip[0], tip[1], 7.5, 7.5)
        fill(ctx, a["belly"])

    def draw_head(self, ctx, a, hx, hy):
        ears = a["ears"]
        if ears in ("pointy", "big"):
            half, top = (7, 29) if ears == "pointy" else (9, 35)
            for ox in (-9, 11):
                ctx.move_to(hx + ox - half, hy - 9)
                ctx.line_to(hx + ox + 1, hy - top)
                ctx.line_to(hx + ox + half, hy - 9)
                ctx.close_path()
                fill_stroke(ctx, a["body"])
                ctx.move_to(hx + ox - half * 0.5, hy - 11)
                ctx.line_to(hx + ox + 1, hy - top + 7)
                ctx.line_to(hx + ox + half * 0.5, hy - 11)
                ctx.close_path()
                fill(ctx, a["ear_in"])
        elif ears == "long":
            flop = math.sin(self.t * 3) * 0.05
            for ox, ang in ((-6, -0.18 + flop), (8, 0.22 - flop)):
                ellipse(ctx, hx + ox, hy - 30, 6.5, 19, ang)
                fill_stroke(ctx, a["body"])
                ellipse(ctx, hx + ox, hy - 29, 3.3, 13, ang)
                fill(ctx, a["ear_in"])
        ellipse(ctx, hx + 1, hy, 19, 18)
        fill_stroke(ctx, a["body"])
        if a["stripes"]:
            ctx.set_source_rgb(*a["dark"])
            ctx.set_line_width(2.4)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            for ox in (-3, 2, 7):
                ctx.move_to(hx + ox, hy - 17)
                ctx.line_to(hx + ox, hy - 11)
            ctx.stroke()
        if ears == "floppy":
            for ox in (-15, 18):
                ellipse(ctx, hx + ox, hy + 1, 7, 14, 0.3 if ox < 0 else -0.3)
                fill_stroke(ctx, a["dark"])

    def draw_body(self, ctx, a, pose):
        c, b = a["body"], a["belly"]
        far = shade(c, 0.84)
        if pose == "sit":
            breathe = math.sin(self.t * 2.4) * 0.8
            self.draw_tail(ctx, a, -18, -10, pose)
            ellipse(ctx, -8, -15, 18, 15)                    # haunch
            fill_stroke(ctx, c)
            ellipse(ctx, 4, -36, 16, 22 + breathe, -0.25)    # upright body
            fill_stroke(ctx, c)
            ellipse(ctx, 10, -33, 8, 14, -0.25)              # chest
            fill(ctx, b)
            limb(ctx, 8, -26, 8, -1, c, 8)
            limb(ctx, 17, -26, 18, -1, c, 8)
            hx, hy = 13, -64 + breathe
            self.draw_head(ctx, a, hx, hy)
            return hx, hy
        if pose == "lie":
            breathe = math.sin(self.t * 1.6) * 1.0
            self.draw_tail(ctx, a, -32, -9, pose)
            ellipse(ctx, 0, -14, 36, 13 + breathe)
            fill_stroke(ctx, c)
            ellipse(ctx, 4, -8, 22, 5)
            fill(ctx, b)
            for px_ in (20, 30):
                ellipse(ctx, px_, -3, 7, 4)
                fill_stroke(ctx, c, 1.8)
            hx, hy = 32, -24
            self.draw_head(ctx, a, hx, hy)
            return hx, hy

        # standing / walking / tricks
        if self.moving:
            sw = math.sin(self.walk_phase) * 7
            bob = abs(math.cos(self.walk_phase)) * 2
        else:
            sw, bob = 0.0, math.sin(self.t * 2.5) * 0.7
        foot = 0.0
        if self.state in ("jump", "spin") or (self.state == "dance" and self.jump_y > 4):
            sw, foot = 5.0, -7.0
        if self.state == "held":
            sw, foot = math.sin(self.t * 9) * 4, 6.0
        by = -32 - bob
        self.draw_tail(ctx, a, -30, by - 4, pose)
        legc = a["dark"] if self.animal == "fox" else c
        limb(ctx, -18, by + 6, -18 - sw, foot, shade(legc, 0.84), 8.5)
        limb(ctx, 16, by + 6, 16 + sw, foot, shade(legc, 0.84), 8.5)
        ellipse(ctx, 0, by, 34, 18)
        fill_stroke(ctx, c)
        ellipse(ctx, 5, by + 6, 23, 8.5)
        fill(ctx, b)
        if a["stripes"]:
            ctx.set_source_rgb(*a["dark"])
            ctx.set_line_width(3)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            for sx in (-16, -6, 4):
                ctx.move_to(sx, by - 16)
                ctx.line_to(sx + 2, by - 8)
            ctx.stroke()
        limb(ctx, -12, by + 6, -12 + sw, foot, legc, 8.5)
        limb(ctx, 22, by + 6, 22 - sw, foot, legc, 8.5)
        if self.state == "eat":
            hx, hy = 36, by + 2 + math.sin(self.t * 14) * 1.6
        else:
            hx, hy = 31, by - 21
        self.draw_head(ctx, a, hx, hy)
        return hx, hy

    def draw_bowl(self, ctx, bx=50):
        if self.food > 0.02:
            ellipse(ctx, bx, -11, 13 * (0.5 + self.food / 2), 5 * self.food + 1)
            fill_stroke(ctx, (0.62, 0.36, 0.18), 1.5)
        ctx.move_to(bx - 17, -12)
        ctx.line_to(bx + 17, -12)
        ctx.line_to(bx + 12, 0)
        ctx.line_to(bx - 12, 0)
        ctx.close_path()
        fill_stroke(ctx, (0.30, 0.56, 0.92))

    def draw_face(self, ctx, a, hx, hy, expr):
        fx, fy = hx + 3 * self.dir, hy + 1
        lx, ly = self.look
        if a["ears"] == "floppy":
            ellipse(ctx, fx, fy + 7, 9, 6.5)
            fill_stroke(ctx, a["belly"], 1.4)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for sx in (-7.5, 7.5):
            x, y = fx + sx, fy - 3
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(2.2)
            if expr == "dizzy":
                ellipse(ctx, x, y, 6.2, 6.4)
                fill_stroke(ctx, (1, 1, 1), 1.6)
                # spinning spiral
                ctx.set_source_rgb(*OUTLINE)
                ctx.set_line_width(1.4)
                spin = self.t * 9 * (1 if sx < 0 else -1)
                ctx.move_to(x, y)
                for i in range(1, 29):
                    ang = spin + i * 0.42
                    r = i * 0.19
                    ctx.line_to(x + math.cos(ang) * r, y + math.sin(ang) * r)
                ctx.stroke()
            elif expr == "closed":
                ctx.new_sub_path()
                ctx.arc(x, y - 1, 4, 0.15 * math.pi, 0.85 * math.pi)
                ctx.stroke()
            elif expr == "happy":
                ctx.new_sub_path()
                ctx.arc(x, y + 2, 4, 1.15 * math.pi, 1.85 * math.pi)
                ctx.stroke()
            else:
                big = expr == "surprised"
                ellipse(ctx, x, y, 6.5 if big else 5.6, 6.5 if big else 6.0)
                fill_stroke(ctx, (1, 1, 1), 1.6)
                pr = 2.2 if big else 3.4
                ppx, ppy = x + lx * 2.3, y + ly * 2.4
                ellipse(ctx, ppx, ppy, pr, pr)
                fill(ctx, (0.12, 0.08, 0.06))
                ellipse(ctx, ppx - 1.1, ppy - 1.2, 1.1, 1.1)
                fill(ctx, (1, 1, 1))
        # blush
        for sx in (-12.5, 12.5):
            ellipse(ctx, fx + sx, fy + 5, 3.6, 2.2)
            fill(ctx, PINK, 0.45)
        # nose
        if a["ears"] == "floppy":
            ellipse(ctx, fx, fy + 3.5, 3.6, 2.6)
            fill(ctx, (0.15, 0.1, 0.08))
        else:
            ctx.move_to(fx - 2.6, fy + 2.5)
            ctx.line_to(fx + 2.6, fy + 2.5)
            ctx.line_to(fx, fy + 5)
            ctx.close_path()
            fill(ctx, PINK if self.animal != "fox" else (0.15, 0.1, 0.08))
        # mouth
        ctx.set_source_rgb(*OUTLINE)
        ctx.set_line_width(1.4)
        if self.state == "eat" and math.sin(self.t * 14) > 0:
            ellipse(ctx, fx, fy + 8, 2.5, 2.0)
            fill(ctx, (0.45, 0.15, 0.15))
        else:
            ctx.new_sub_path()
            ctx.arc(fx - 2.3, fy + 5.6, 2.3, 0, math.pi)
            ctx.new_sub_path()
            ctx.arc(fx + 2.3, fy + 5.6, 2.3, 0, math.pi)
            ctx.stroke()
        if a["ears"] == "floppy" and expr == "happy":
            ellipse(ctx, fx + 1, fy + 10.5, 3, 3.6)
            fill_stroke(ctx, PINK, 1.2)
        if a["whiskers"]:
            ctx.set_source_rgba(*OUTLINE, 0.55)
            ctx.set_line_width(1)
            for side in (-1, 1):
                for k in (-1, 1):
                    ctx.move_to(fx + side * 10, fy + 4)
                    ctx.line_to(fx + side * 21, fy + 2 + k * 3)
            ctx.stroke()

    def draw_dizzy_stars(self, ctx):
        """Little stars circling above the head."""
        if self.animal == "crab":
            cx, cy = W / 2, GROUND - 66 - self.jump_y
        elif self.animal in SWIMMERS:
            ex, _ = swimmer_point(self.animal, *SWIMMERS[self.animal]["eye"])
            cx = W / 2 + (ex - 10) * self.dir
            cy = GROUND - 30 - len(SWIMMERS[self.animal]["sprite"]) * SWIM_P - self.jump_y
        elif self.animal == "ghost":
            cx, cy = W / 2, GROUND - 98 - self.jump_y
        elif self.animal in FLYERS or self.animal in GROUND_SPRITES:
            cx, cy = self.head_screen()
            cx, cy = cx - self.x, cy - self.y - 22
        else:
            cx, cy = W / 2 + 31 * self.dir, GROUND - 82 - self.jump_y
        for k in range(3):
            ang = self.t * 4.5 + k * 2 * math.pi / 3
            x, y = cx + math.cos(ang) * 24, cy + math.sin(ang) * 6
            s = 5.5 + math.sin(ang) * 1.5          # bigger when "in front"
            ctx.move_to(x, y - s)
            for i in range(1, 10):
                r = s if i % 2 == 0 else s * 0.42
                a2 = -math.pi / 2 + i * math.pi / 5
                ctx.line_to(x + math.cos(a2) * r, y + math.sin(a2) * r)
            ctx.close_path()
            ctx.set_source_rgb(1.0, 0.82, 0.15)
            ctx.fill_preserve()
            ctx.set_source_rgb(*OUTLINE)
            ctx.set_line_width(1.2)
            ctx.stroke()

    def draw_particles(self, ctx):
        for q in self.particles:
            alpha = max(0.0, min(1.0, q["life"] / q["max"] * 1.5))
            x, y, s = q["x"], q["y"], q["size"]
            kind = q["kind"]
            if kind == "heart":
                heart_path(ctx, x, y, s)
                ctx.set_source_rgba(0.95, 0.25, 0.4, alpha)
                ctx.fill()
            elif kind == "star":
                ctx.move_to(x, y - s)
                for i in range(1, 8):
                    r = s if i % 2 == 0 else s * 0.35
                    ang = -math.pi / 2 + i * math.pi / 4
                    ctx.line_to(x + math.cos(ang) * r, y + math.sin(ang) * r)
                ctx.close_path()
                ctx.set_source_rgba(1.0, 0.82, 0.2, alpha)
                ctx.fill()
            elif kind == "bubble":
                ctx.new_sub_path()
                ctx.arc(x, y, s, 0, 2 * math.pi)
                ctx.set_source_rgba(0.75, 0.9, 1.0, alpha * 0.35)
                ctx.fill_preserve()
                ctx.set_source_rgba(0.35, 0.6, 0.85, alpha)
                ctx.set_line_width(1.3)
                ctx.stroke()
                ctx.rectangle(x - s * 0.5, y - s * 0.5, 1.5, 1.5)   # shine
                ctx.set_source_rgba(1, 1, 1, alpha)
                ctx.fill()
            elif kind == "ink":
                grow = 1 + (1 - q["life"] / q["max"]) * 1.2
                ctx.rectangle(round(x - s * grow / 2), round(y - s * grow / 2),
                              round(s * grow), round(s * grow))
                ctx.set_source_rgba(0.22, 0.14, 0.32, alpha * 0.75)
                ctx.fill()
            elif kind == "flame":
                age = 1 - q["life"] / q["max"]              # yellow -> orange -> red
                col = (1.0, 0.9 - 0.6 * age, 0.3 - 0.3 * age)
                ctx.rectangle(round(x - s / 2), round(y - s / 2), round(s), round(s))
                ctx.set_source_rgba(*col, alpha)
                ctx.fill()
            elif kind == "smoke":
                grow = 1 + (1 - q["life"] / q["max"]) * 1.5
                ctx.rectangle(round(x - s * grow / 2), round(y - s * grow / 2),
                              round(s * grow), round(s * grow))
                ctx.set_source_rgba(0.6, 0.6, 0.66, alpha * 0.6)
                ctx.fill()
            elif kind == "drop":
                ctx.rectangle(round(x), round(y), round(s), round(s))
                ctx.set_source_rgba(0.45, 0.72, 0.98, alpha)
                ctx.fill()
            elif kind == "flake":
                ctx.rectangle(round(x), round(y), 4, 4)
                ctx.set_source_rgba(0.85, 0.55, 0.2, alpha)
                ctx.fill()
            elif kind == "crumb":
                ellipse(ctx, x, y, 2, 2)
                ctx.set_source_rgba(0.62, 0.36, 0.18, alpha)
                ctx.fill()
            else:
                q.setdefault("glyph", "z" if kind == "zzz" else random.choice("♪♫"))
                ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                grow = (1 - q["life"] / q["max"]) if kind == "zzz" else 0.4
                ctx.set_font_size(10 + 12 * grow)
                ctx.move_to(x, y)
                col = (0.35, 0.45, 0.85) if kind == "zzz" else (0.55, 0.3, 0.85)
                ctx.set_source_rgba(*col, alpha)
                ctx.show_text(q["glyph"])

    def draw_bubble(self, ctx):
        if not self.bubble:
            return
        text = self.bubble[0]
        alpha = min(1.0, self.bubble[1] * 3)
        ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(13)
        ext = ctx.text_extents(text)
        bw, bh = ext.width + 20, 26
        hx = W / 2 + 25 * self.dir
        top = GROUND - (128 if self.pose() == "sit" else 118) - self.jump_y
        if self.sprite_top is not None and self.animal in PIXEL_PETS:
            top = min(top, self.sprite_top - 34)
        top = max(2, top)
        bx = min(max(hx - bw / 2, 2), W - bw - 2)
        r = 10
        ctx.new_sub_path()
        ctx.arc(bx + bw - r, top + r, r, -math.pi / 2, 0)
        ctx.arc(bx + bw - r, top + bh - r, r, 0, math.pi / 2)
        tail_x = min(max(hx, bx + 14), bx + bw - 14)
        ctx.line_to(tail_x + 6, top + bh)
        ctx.line_to(tail_x, top + bh + 8)
        ctx.line_to(tail_x - 6, top + bh)
        ctx.arc(bx + r, top + bh - r, r, math.pi / 2, math.pi)
        ctx.arc(bx + r, top + r, r, math.pi, 1.5 * math.pi)
        ctx.close_path()
        ctx.set_source_rgba(1, 1, 1, 0.96 * alpha)
        ctx.fill_preserve()
        ctx.set_source_rgba(*OUTLINE, alpha)
        ctx.set_line_width(1.8)
        ctx.stroke()
        ctx.move_to(bx + 10 - ext.x_bearing, top + bh / 2 - ext.y_bearing - ext.height / 2)
        ctx.set_source_rgba(0.15, 0.1, 0.08, alpha)
        ctx.show_text(text)

    def destroy(self):
        self.win.destroy()


# --------------------------------------------------------------------------- app
class App:
    """Owns all pets, runs the animation loop and builds the right-click menu."""

    def __init__(self):
        self.pets = []
        self.hidden = False
        self.ui = UI(self)
        self.last_time = time.monotonic()

    def run(self):
        self.ui.run()

    def frame(self):                      # called ~30 times per second by the UI
        now = time.monotonic()
        dt = min(0.1, now - self.last_time)
        self.last_time = now
        if not self.hidden:
            for p in list(self.pets):
                p.step(dt)

    def keep_on_top(self):                # called every 2 s by the UI
        if not self.hidden and not self.ui.menu_open():
            for p in self.pets:
                p.win.raise_()

    def add_pet(self, animal=None):
        if animal in (None, "random"):
            animal = random.choice(list(ANIMALS))
        self.pets.append(Pet(self, animal))

    def remove_pet(self, pet):
        pet.destroy()
        self.pets.remove(pet)
        if not self.pets:
            self.ui.quit()

    def change_animal(self, pet, animal):
        pet.animal = animal
        pet.set_state("happy", 1.5)
        pet.say(f"I'm a {ANIMALS[animal]['name'].lower()} now!")

    def hide_all(self, minutes=15):
        self.hidden = True
        for p in self.pets:
            p.win.hide()

        def back():
            self.hidden = False
            for p in self.pets:
                p.win.show()
                p.say("I'm back!")
        self.ui.later(minutes * 60, back)

    def show_menu(self, pet, xr, yr, native=None):
        # menu entries: ("item", icon, label, callback, sensitive) | ("sep",)
        #               ("sub", icon, label, [entries]) | ("check", label, active, callback)
        name = ANIMALS[pet.animal]["name"]
        status = (f"{name}  ·  Hunger {int(pet.hunger)}%  ·  Energy {int(pet.energy)}%  ·  "
                  f"Happy {int(pet.happy)}%")
        animals = [("item", "", ("●  " if k == pet.animal else "     ") + v["name"],
                    (lambda k=k: self.change_animal(pet, k)), True) for k, v in ANIMALS.items()]
        sleeping = pet.state == "sleep"
        spec = [
            ("item", "", status, None, False),
            ("sep",),
            ("item", "🍖", "Feed", pet.feed, True),
            ("item", "🧶", "Play (chase my cursor)", pet.play, True),
            ("item", "👋", "Come here", pet.come, True),
            ("item", "💃", "Dance", lambda: pet.do_trick("dance"), True),
            ("item", "✨", "Do a trick", pet.random_trick, True),
            ("item", "☀️" if sleeping else "😴", "Wake up" if sleeping else "Go to sleep",
             pet.toggle_sleep, True),
            ("sep",),
            ("sub", "🐾", "Change animal", animals),
            ("item", "➕", "Add a friend", self.add_pet, True),
            ("item", "🏠", "Send this one home", lambda: self.remove_pet(pet), True),
            ("item", "🙈", "Hide all for 15 minutes", self.hide_all, True),
            ("sep",),
            ("check", "Start when I log in", os.path.exists(AUTOSTART), set_autostart),
            ("item", "❌", "Quit all pets", self.ui.quit, True),
        ]
        self.ui.popup_menu(spec, xr, yr, native)


# =========================================================================== Linux (GTK)
if not IS_WIN and not IS_MAC:
    def pointer_pos():
        seat = Gdk.Display.get_default().get_default_seat()
        _, x, y = seat.get_pointer().get_position()
        return x, y

    def monitor_areas():
        d = Gdk.Display.get_default()
        return [d.get_monitor(i).get_workarea() for i in range(d.get_n_monitors())]

    def set_autostart(on):
        if on:
            os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
            with open(AUTOSTART, "w") as f:
                f.write("[Desktop Entry]\nType=Application\nName=Desktop Pet\n"
                        "Comment=A little animal that roams around your screen\n"
                        f'Exec=python3 "{SCRIPT}"\nIcon={os.path.join(APP_DIR, "icon.png")}\n'
                        "Terminal=false\nCategories=Game;Amusement;\n")
        elif os.path.exists(AUTOSTART):
            os.remove(AUTOSTART)

    class PetWindow:
        def __init__(self, pet):
            self.pet = pet
            win = Gtk.Window(type=Gtk.WindowType.POPUP)
            screen = win.get_screen()
            visual = screen.get_rgba_visual()
            if visual is not None and screen.is_composited():
                win.set_visual(visual)
            win.set_app_paintable(True)
            win.set_default_size(W, H)
            win.resize(W, H)
            win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                           Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
            win.connect("draw", lambda _w, ctx: pet.render(ctx))
            win.connect("button-press-event", self._press)
            win.connect("button-release-event", lambda _w, e: pet.on_release(e.button) or True)
            win.connect("motion-notify-event", lambda _w, e: pet.on_motion(e.x_root, e.y_root) or True)
            win.connect("leave-notify-event", lambda *_: pet.on_leave())
            win.move(int(pet.x), int(pet.y))
            win.show_all()
            # Only the area around the animal catches clicks; the rest is click-through.
            try:
                win.input_shape_combine_region(
                    cairo.Region(cairo.RectangleInt(W // 2 - 70, GROUND - 122, 140, 130)))
            except Exception:
                pass
            self.win = win

        def _press(self, _w, e):
            if e.type == Gdk.EventType.BUTTON_PRESS:      # ignore double-click extras
                self.pet.on_press(e.x_root, e.y_root, e.button, e)
            return True

        def move(self, x, y):
            self.win.move(int(x), int(y))

        def redraw(self):
            self.win.queue_draw()

        def show(self):
            self.win.show_all()

        def hide(self):
            self.win.hide()

        def raise_(self):
            gw = self.win.get_window()
            if gw:
                gw.raise_()

        def destroy(self):
            self.win.destroy()

    class UI:
        def __init__(self, app):
            self.app = app
            self.menu = None
            GLib.timeout_add(33, lambda: app.frame() or True)
            GLib.timeout_add_seconds(2, lambda: app.keep_on_top() or True)

        def run(self):
            GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, Gtk.main_quit)
            Gtk.main()

        def quit(self):
            Gtk.main_quit()

        def later(self, secs, fn):
            GLib.timeout_add_seconds(int(secs), lambda: fn() and False)

        def menu_open(self):
            return bool(self.menu and self.menu.get_visible())

        def _build(self, spec):
            m = Gtk.Menu()
            for e in spec:
                if e[0] == "sep":
                    m.append(Gtk.SeparatorMenuItem())
                elif e[0] == "check":
                    mi = Gtk.CheckMenuItem(label=e[1])
                    mi.set_active(e[2])
                    mi.connect("toggled", lambda w, cb=e[3]: cb(w.get_active()))
                    m.append(mi)
                else:
                    icon, label = e[1], e[2]
                    mi = Gtk.MenuItem(label=f"{icon}  {label}" if icon else label)
                    if e[0] == "sub":
                        mi.set_submenu(self._build(e[3]))
                    else:
                        mi.set_sensitive(e[4])
                        if e[3]:
                            mi.connect("activate", lambda *_, cb=e[3]: cb())
                    m.append(mi)
            return m

        def popup_menu(self, spec, xr, yr, native):
            self.menu = self._build(spec)
            self.menu.show_all()
            self.menu.popup_at_pointer(native)


# =========================================================================== Windows
if IS_WIN:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    class BLENDFUNCTION(ctypes.Structure):
        _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                    ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    MONITORENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                         ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    # 64-bit safe signatures
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = wintypes.LONG
    user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
    user32.SetWindowLongW.restype = wintypes.LONG
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, MONITORENUMPROC,
                                           wintypes.LPARAM]
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
    user32.UpdateLayeredWindow.argtypes = [
        wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
        wintypes.HDC, ctypes.POINTER(wintypes.POINT), wintypes.COLORREF,
        ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
    user32.UpdateLayeredWindow.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, wintypes.UINT]
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                       ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE,
                                       wintypes.DWORD]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.SelectObject.restype = wintypes.HGDIOBJ
    gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
    gdi32.DeleteDC.argtypes = [wintypes.HDC]

    GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TOOLWINDOW = -20, 0x80000, 0x80
    ULW_ALPHA, AC_SRC_OVER, AC_SRC_ALPHA = 2, 0, 1
    HWND_TOPMOST = wintypes.HWND(-1)
    SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10

    def pointer_pos():
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    _mon_cache = [0.0, None]

    def monitor_areas():
        if _mon_cache[1] and time.monotonic() - _mon_cache[0] < 3:
            return _mon_cache[1]
        areas = []

        def cb(hmon, _hdc, _rect, _data):
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcWork
                areas.append(SimpleNamespace(x=r.left, y=r.top, width=r.right - r.left,
                                             height=r.bottom - r.top))
            return True
        user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
        if not areas:
            areas = [SimpleNamespace(x=0, y=0, width=1920, height=1040)]
        _mon_cache[:] = [time.monotonic(), areas]
        return areas

    def pythonw():
        exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        return exe if os.path.exists(exe) else sys.executable

    def make_shortcut(folder, name="Desktop Pet"):
        """Create a .lnk in a special folder ('Desktop', 'Programs', 'Startup') via PowerShell."""
        ps = ("$d=[Environment]::GetFolderPath($env:PET_F);"
              "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d ($env:PET_N+'.lnk')));"
              "$s.TargetPath=$env:PET_T;$s.Arguments=$env:PET_A;$s.IconLocation=$env:PET_I;"
              "$s.WorkingDirectory=$env:PET_D;$s.Description='A little animal that roams your screen';"
              "$s.Save()")
        env = dict(os.environ, PET_F=folder, PET_N=name, PET_T=pythonw(), PET_A=f'"{SCRIPT}"',
                   PET_I=os.path.join(APP_DIR, "icon.ico"), PET_D=APP_DIR)
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       env=env, check=True, creationflags=0x08000000)

    def set_autostart(on):
        if on:
            make_shortcut("Startup")
        elif os.path.exists(AUTOSTART):
            os.remove(AUTOSTART)

    class PetWindow:
        """A borderless per-pixel-alpha window (Win32 layered window) drawn with cairo."""

        def __init__(self, pet):
            self.pet = pet
            self.pos = (int(pet.x), int(pet.y))
            self.visible = True
            top = tk.Toplevel(pet.app.ui.root)
            top.overrideredirect(True)
            top.geometry(f"{W}x{H}+{self.pos[0]}+{self.pos[1]}")
            top.attributes("-topmost", True)
            top.update_idletasks()
            self.top = top
            self.hwnd = user32.GetParent(top.winfo_id()) or top.winfo_id()
            ex = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
            # layered = transparent pixels; toolwindow = no taskbar button / alt-tab entry
            user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex | WS_EX_LAYERED | WS_EX_TOOLWINDOW)

            # an offscreen 32-bit bitmap that cairo draws straight into
            self.screen_dc = user32.GetDC(None)
            self.mem_dc = gdi32.CreateCompatibleDC(self.screen_dc)
            bmi = BITMAPINFOHEADER(biSize=ctypes.sizeof(BITMAPINFOHEADER), biWidth=W,
                                   biHeight=-H, biPlanes=1, biBitCount=32, biCompression=0)
            bits = ctypes.c_void_p()
            self.bmp = gdi32.CreateDIBSection(self.mem_dc, ctypes.byref(bmi), 0,
                                              ctypes.byref(bits), None, 0)
            self.old_bmp = gdi32.SelectObject(self.mem_dc, self.bmp)
            self.buf = (ctypes.c_ubyte * (W * H * 4)).from_address(bits.value)
            self.surface = cairo.ImageSurface.create_for_data(self.buf, cairo.FORMAT_ARGB32,
                                                              W, H, W * 4)
            self.blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)

            top.bind("<ButtonPress-1>", lambda e: pet.on_press(e.x_root, e.y_root, 1))
            top.bind("<ButtonPress-3>", lambda e: pet.on_press(e.x_root, e.y_root, 3))
            top.bind("<ButtonRelease-1>", lambda e: pet.on_release(1))
            top.bind("<Motion>", lambda e: pet.on_motion(e.x_root, e.y_root))
            top.bind("<Leave>", lambda e: pet.on_leave())
            self.redraw()

        def move(self, x, y):
            pos = (int(x), int(y))
            if pos != self.pos:
                self.pos = pos
                self.top.geometry(f"+{pos[0]}+{pos[1]}")

        def redraw(self):
            if not self.visible:
                return
            ctx = cairo.Context(self.surface)
            self.pet.render(ctx)
            del ctx
            self.surface.flush()
            gdi32.GdiFlush()
            pt_dst = wintypes.POINT(*self.pos)
            size = wintypes.SIZE(W, H)
            pt_src = wintypes.POINT(0, 0)
            user32.UpdateLayeredWindow(self.hwnd, self.screen_dc, ctypes.byref(pt_dst),
                                       ctypes.byref(size), self.mem_dc, ctypes.byref(pt_src),
                                       0, ctypes.byref(self.blend), ULW_ALPHA)

        def show(self):
            self.visible = True
            self.top.deiconify()
            self.redraw()

        def hide(self):
            self.visible = False
            self.top.withdraw()

        def raise_(self):
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

        def destroy(self):
            self.visible = False
            self.surface.finish()
            gdi32.SelectObject(self.mem_dc, self.old_bmp)
            gdi32.DeleteObject(self.bmp)
            gdi32.DeleteDC(self.mem_dc)
            user32.ReleaseDC(None, self.screen_dc)
            self.top.destroy()

    class UI:
        def __init__(self, app):
            self.app = app
            self.root = tk.Tk()
            self.root.withdraw()
            try:   # icon for any window/dialog Tk shows (Tk 8.6 reads PNG natively)
                self._icon = tk.PhotoImage(file=os.path.join(APP_DIR, "icon.png"))
                self.root.iconphoto(True, self._icon)
            except Exception:
                pass
            self.vars = []
            self._open = False
            self.root.after(33, self._frame)
            self.root.after(2000, self._top)

        def _frame(self):
            self.app.frame()
            self.root.after(33, self._frame)

        def _top(self):
            self.app.keep_on_top()
            self.root.after(2000, self._top)

        def run(self):
            self.root.mainloop()

        def quit(self):
            self.root.quit()

        def later(self, secs, fn):
            self.root.after(int(secs * 1000), fn)

        def menu_open(self):
            return self._open

        def _build(self, spec, parent):
            m = tk.Menu(parent, tearoff=0)
            for e in spec:
                if e[0] == "sep":
                    m.add_separator()
                elif e[0] == "check":
                    v = tk.BooleanVar(value=e[2])
                    self.vars.append(v)
                    m.add_checkbutton(label=e[1], variable=v,
                                      command=lambda v=v, cb=e[3]: cb(v.get()))
                elif e[0] == "sub":
                    m.add_cascade(label=e[2], menu=self._build(e[3], m))
                else:   # tk menus on Windows can't draw colour emoji, so just the label
                    m.add_command(label=e[2], command=e[3] or (lambda: None),
                                  state="normal" if e[4] else "disabled")
            return m

        def popup_menu(self, spec, xr, yr, native):
            self.vars = []
            menu = self._build(spec, self.root)
            self._open = True
            try:
                menu.tk_popup(int(xr), int(yr))
            finally:
                menu.grab_release()
                self._open = False

    def write_ico(ico_path, sizes=(16, 24, 32, 48, 64, 128, 256)):
        """A multi-size .ico (PNG-compressed entries) so Explorer shows a crisp icon at
        every size, from the taskbar/Start menu up to large desktop icons."""
        import io
        images = []
        for size in sizes:
            buf = io.BytesIO()
            render_icon(size).write_to_png(buf)
            images.append((size, buf.getvalue()))
        header = struct.pack("<HHH", 0, 1, len(images))
        offset = 6 + 16 * len(images)
        entries, blobs = b"", b""
        for size, data in images:
            dim = 0 if size >= 256 else size      # 0 means 256 in the ICO format
            entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
            blobs += data
            offset += len(data)
        with open(ico_path, "wb") as f:
            f.write(header + entries + blobs)

    def ensure_icons():
        png, ico = os.path.join(APP_DIR, "icon.png"), os.path.join(APP_DIR, "icon.ico")
        if not os.path.exists(png):
            make_icon(png)
        if not os.path.exists(ico):
            write_ico(ico)

    INSTALLED_MARK = os.path.join(APP_DIR, ".installed")

    def install_windows(quiet=False):
        for f in ("icon.png", "icon.ico"):     # always re-render, in case the art changed
            try:
                os.remove(os.path.join(APP_DIR, f))
            except OSError:
                pass
        ensure_icons()
        make_shortcut("Desktop")
        make_shortcut("Programs")
        with open(INSTALLED_MARK, "w") as f:
            f.write(SCRIPT + "\n")
        if not quiet:
            print("Installed! Double-click 'Desktop Pet' on your desktop or find it in the Start menu.")

    def first_run_setup():
        """Running `python desktop_pet.py` for the first time gives you the same desktop +
        Start menu icon that install.sh gives on Linux. Only done once, so deleting the
        shortcut later keeps it deleted (run with --install to bring it back)."""
        try:
            ensure_icons()
            if not os.path.exists(INSTALLED_MARK):
                install_windows(quiet=True)
        except Exception as e:     # never stop the pet from starting over a shortcut
            print(f"Desktop Pet: couldn't create shortcuts ({e})", file=sys.stderr)

# =========================================================================== macOS (Cocoa)
# macOS measures the screen from the BOTTOM-left corner with y going up; the pet code
# uses the top-left corner with y going down. _flip() converts between the two.
if IS_MAC:
    NSApp = NSApplication.sharedApplication()
    NSApp.setActivationPolicy_(1)      # "accessory": no Dock icon, like no taskbar entry

    def _main_height():
        return NSScreen.screens()[0].frame().size.height

    def _flip(y, h=0):
        return _main_height() - y - h

    def pointer_pos():
        p = NSEvent.mouseLocation()
        return p.x, _flip(p.y)

    def monitor_areas():
        areas = []
        for scr in NSScreen.screens():
            v = scr.visibleFrame()     # without the menu bar and the Dock
            areas.append(SimpleNamespace(x=v.origin.x, y=_flip(v.origin.y, v.size.height),
                                         width=v.size.width, height=v.size.height))
        return areas

    def set_autostart(on):
        if on:
            os.makedirs(os.path.dirname(AUTOSTART), exist_ok=True)
            with open(AUTOSTART, "wb") as f:
                plistlib.dump({"Label": "com.desktop-pet",
                               "ProgramArguments": [sys.executable, SCRIPT],
                               "RunAtLoad": True}, f)
        elif os.path.exists(AUTOSTART):
            os.remove(AUTOSTART)

    class _Caller(NSObject):
        """Lets an NSTimer / NSMenuItem call a Python function."""

        def fire_(self, _sender):
            self.fn()

    def _caller(fn):
        c = _Caller.alloc().init()
        c.fn = fn
        return c

    class _PetView(NSView):
        def isOpaque(self):
            return False

        def acceptsFirstMouse_(self, _event):
            return True                # react to the first click without focusing first

        def drawRect_(self, _rect):
            img = self.owner.image
            if img is None:
                return
            gc = NSGraphicsContext.currentContext()
            ctx = gc.CGContext() if hasattr(gc, "CGContext") else gc.graphicsPort()
            Quartz.CGContextClearRect(ctx, self.bounds())
            Quartz.CGContextSetInterpolationQuality(ctx, Quartz.kCGInterpolationNone)
            Quartz.CGContextDrawImage(ctx, self.bounds(), img)

        def mouseDown_(self, event):
            ctrl = event.modifierFlags() & (1 << 18)     # control-click = right-click
            self.owner.press(3 if ctrl else 1)

        def rightMouseDown_(self, _event):
            self.owner.press(3)

        def mouseDragged_(self, _event):
            self.owner.pet.on_motion(*pointer_pos())

        def mouseUp_(self, _event):
            self.owner.release(1)

        def rightMouseUp_(self, _event):
            self.owner.release(3)

    class PetWindow:
        """A borderless, transparent, always-on-top NSWindow drawn with cairo."""

        def __init__(self, pet):
            self.pet = pet
            self.pos = (int(pet.x), int(pet.y))
            self.visible = True
            self.pressed = False
            self.hovering = False
            self.clickable = None
            self.last_mouse = None
            self.image = None

            win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                NSMakeRect(self.pos[0], _flip(self.pos[1], H), W, H), 0, 2, False)
            win.setOpaque_(False)
            win.setBackgroundColor_(NSColor.clearColor())
            win.setHasShadow_(False)
            win.setLevel_(3)                         # floating, above normal windows
            # every Space, stays put when switching Spaces, not in Cmd-Tab / Mission Control
            win.setCollectionBehavior_((1 << 0) | (1 << 4) | (1 << 6) | (1 << 8))
            win.setReleasedWhenClosed_(False)
            view = _PetView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
            view.owner = self
            win.setContentView_(view)
            self.win, self.view = win, view

            # Retina: draw at the screen's real resolution so text stays crisp
            self.scale = max(1, int(round(win.backingScaleFactor())))
            self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, W * self.scale, H * self.scale)
            self.colorspace = Quartz.CGColorSpaceCreateDeviceRGB()
            self.redraw()
            win.orderFrontRegardless()

        # -- input
        def press(self, button):
            self.pressed = button == 1
            self.pet.on_press(*pointer_pos(), button)

        def release(self, button):
            self.pressed = False
            self.pet.on_release(button)

        def _over_pet(self, lx, ly):
            """Is the window point (lx, ly) on (or right next to) a drawn pixel?"""
            data, stride, s = self.data, self.surface.get_stride(), self.scale
            if data is None:
                return False
            for dx in (-8, 0, 8):
                for dy in (-8, 0, 8):
                    x, y = int((lx + dx) * s), int((ly + dy) * s)
                    if 0 <= x < W * s and 0 <= y < H * s and data[y * stride + x * 4 + 3] > 20:
                        return True
            return False

        def poll_mouse(self, mx, my):
            """Called every frame: click-through everywhere except on the pet itself,
            and rubbing the mouse over the pet counts as petting."""
            lx, ly = mx - self.pos[0], my - self.pos[1]
            over = self.pressed or (0 <= lx < W and 0 <= ly < H and self._over_pet(lx, ly))
            if over != self.clickable:
                self.clickable = over
                self.win.setIgnoresMouseEvents_(not over)
            if self.pressed:
                return
            if over and (mx, my) != self.last_mouse:
                self.pet.on_motion(mx, my)
            elif not over and self.hovering:
                self.pet.on_leave()
            self.hovering = over
            self.last_mouse = (mx, my)

        # -- drawing
        def redraw(self):
            if not self.visible:
                return
            ctx = cairo.Context(self.surface)
            ctx.scale(self.scale, self.scale)
            self.pet.render(ctx)
            del ctx
            self.surface.flush()
            self.data = bytes(self.surface.get_data())
            w, h = W * self.scale, H * self.scale
            provider = Quartz.CGDataProviderCreateWithCFData(
                NSData.dataWithBytes_length_(self.data, len(self.data)))
            # cairo ARGB32 = premultiplied BGRA in memory on little-endian Macs
            self.image = Quartz.CGImageCreate(
                w, h, 8, 32, self.surface.get_stride(), self.colorspace,
                Quartz.kCGBitmapByteOrder32Little | Quartz.kCGImageAlphaPremultipliedFirst,
                provider, None, False, Quartz.kCGRenderingIntentDefault)
            self.view.setNeedsDisplay_(True)

        def move(self, x, y):
            pos = (int(x), int(y))
            if pos != self.pos:
                self.pos = pos
                self.win.setFrameOrigin_(NSMakePoint(pos[0], _flip(pos[1], H)))

        def show(self):
            self.visible = True
            self.redraw()
            self.win.orderFrontRegardless()

        def hide(self):
            self.visible = False
            self.win.orderOut_(None)

        def raise_(self):
            if self.visible:
                self.win.orderFrontRegardless()

        def destroy(self):
            self.visible = False
            self.win.orderOut_(None)
            self.win.close()

    class UI:
        def __init__(self, app):
            self.app = app
            self._open = False
            self._keep = []          # keeps timer / menu targets alive
            self._timer(1 / 30, self._frame, repeat=True)
            self._timer(2.0, app.keep_on_top, repeat=True)

        def _timer(self, secs, fn, repeat=False):
            target = _caller(fn)
            t = NSTimer.timerWithTimeInterval_target_selector_userInfo_repeats_(
                secs, target, "fire:", None, repeat)
            # "common modes" = keeps animating while a menu is open
            NSRunLoop.currentRunLoop().addTimer_forMode_(t, NSRunLoopCommonModes)
            self._keep.append(target)
            return target

        def _frame(self):
            self.app.frame()
            if not self.app.hidden:
                mx, my = pointer_pos()
                for p in self.app.pets:
                    p.win.poll_mouse(mx, my)

        def run(self):
            signal.signal(signal.SIGINT, lambda *_: self.quit())   # Ctrl+C in Terminal
            NSApp.run()

        def quit(self):
            NSApp.terminate_(None)

        def later(self, secs, fn):
            holder = []

            def once():
                fn()
                if holder and holder[0] in self._keep:
                    self._keep.remove(holder[0])
            holder.append(self._timer(secs, once))

        def menu_open(self):
            return self._open

        def _build(self, spec, keep):
            m = NSMenu.alloc().init()
            m.setAutoenablesItems_(False)
            for e in spec:
                if e[0] == "sep":
                    m.addItem_(NSMenuItem.separatorItem())
                    continue
                if e[0] == "check":
                    title, cb = e[1], (lambda v=not e[2], f=e[3]: f(v))
                else:
                    title = f"{e[1]}  {e[2]}" if e[1] else e[2]
                    cb = e[3] if e[0] == "item" else None
                item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, None, "")
                if e[0] == "sub":
                    m.addItem_(item)
                    m.setSubmenu_forItem_(self._build(e[3], keep), item)
                    continue
                if e[0] == "check":
                    item.setState_(1 if e[2] else 0)
                if cb:
                    target = _caller(cb)
                    keep.append(target)
                    item.setTarget_(target)
                    item.setAction_("fire:")
                item.setEnabled_(e[0] == "check" or bool(e[4]))
                m.addItem_(item)
            return m

        def popup_menu(self, spec, xr, yr, native):
            keep = []
            menu = self._build(spec, keep)
            NSApp.activateIgnoringOtherApps_(True)
            self._open = True
            try:      # blocks until the menu closes (timers keep running meanwhile)
                menu.popUpMenuPositioningItem_atLocation_inView_(
                    None, NSMakePoint(xr, _flip(yr)), None)
            finally:
                self._open = False

    def mac_selftest(app, out_dir="."):
        """DESKTOP_PET_SELFTEST=1: on a real Mac, drives the real mouse at the first pet,
        takes screenshots and prints PASS / FAIL / SKIP lines, then quits. Used by the
        GitHub Actions Mac test, so the Mac version can be checked without owning a Mac."""
        results = []
        pet = app.pets[0]
        w = pet.win

        def report(ok, name, detail=""):
            tag = "PASS" if ok is True else "SKIP" if ok is None else "FAIL"
            results.append(f"{tag}  {name}  {detail}".rstrip())
            print(results[-1], flush=True)

        def shot(name):
            subprocess.run(["screencapture", "-x", os.path.join(out_dir, name)])

        def post(kind, x, y):
            ev = Quartz.CGEventCreateMouseEvent(None, kind, (x, y), Quartz.kCGMouseButtonLeft)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, ev)

        state = {}

        def step1():                       # window checks + find a solid pixel of the pet
            pet.set_state("sit", 999)      # hold still for the test
            pet.bubble = None
            w.redraw()
            report(w.win.isVisible(), "window is on screen")
            report(w.win.level() >= 3, "window floats above normal windows",
                   f"level={w.win.level()}")
            report(not w.win.isOpaque() and not w.win.hasShadow(), "window is transparent")
            stride, sc = w.surface.get_stride(), w.scale
            solid = [(x, y) for y in range(0, H, 2) for x in range(0, W, 2)
                     if w.data[(y * sc) * stride + (x * sc) * 4 + 3] > 220]
            report(bool(solid), "pet is drawn into the window", f"{len(solid)} solid points")
            if not solid:
                return finish()
            lx, ly = solid[len(solid) // 2]
            state["target"] = (w.pos[0] + lx, w.pos[1] + ly)
            state["start"] = (pet.x, pet.y)
            shot("selftest-1-before.png")
            post(Quartz.kCGEventMouseMoved, *state["target"])
            app.ui.later(0.5, step2)

        def step2():                       # did the cursor really move? then press
            mx, my = pointer_pos()
            tx, ty = state["target"]
            if abs(mx - tx) > 3 or abs(my - ty) > 3:
                report(None, "real mouse tests", "this Mac won't let the test move the mouse "
                       "(no Accessibility permission)")
                return finish()
            report(w.clickable is True, "pet itself catches the mouse")
            post(Quartz.kCGEventLeftMouseDown, tx, ty)
            state["i"] = 0
            app.ui.later(0.2, drag)

        def drag():                        # drag 90 px to the right in small steps
            state["i"] += 1
            tx, ty = state["target"]
            post(Quartz.kCGEventLeftMouseDragged, tx + state["i"] * 10, ty)
            if state["i"] < 9:
                app.ui.later(0.05, drag)
            else:
                shot("selftest-2-holding.png")
                report(pet.state == "held", "picking the pet up", f"state={pet.state}")
                post(Quartz.kCGEventLeftMouseUp, tx + 90, ty)
                app.ui.later(0.4, step3)

        def step3():
            moved = pet.x - state["start"][0]
            report(80 <= moved <= 100, "dragging moves the pet", f"moved {moved:.0f}px")
            report(not w.pressed and not pet.dragging, "letting go drops the pet")
            # an empty corner of the window must be click-through
            corner = (w.pos[0] + 4, w.pos[1] + 4)
            post(Quartz.kCGEventMouseMoved, *corner)
            app.ui.later(0.5, step4)

        def step4():
            report(w.clickable is False, "empty space around the pet is click-through")
            post(Quartz.kCGEventLeftMouseDown, w.pos[0] + 4, w.pos[1] + 4)
            post(Quartz.kCGEventLeftMouseUp, w.pos[0] + 4, w.pos[1] + 4)
            app.ui.later(0.4, step5)

        def step5():
            report(pet.press is None, "clicking empty space doesn't grab the pet")
            pet.set_state("happy", 2)
            app.ui.later(1.0, finish)

        def finish():
            shot("selftest-3-after.png")
            with open(os.path.join(out_dir, "selftest.txt"), "w") as f:
                f.write("\n".join(results) + "\n")
            app.ui.quit()

        app.ui.later(3.0, step1)

    MAC_APP = os.path.expanduser("~/Applications/Desktop Pet.app")
    INSTALLED_MARK = os.path.join(APP_DIR, ".installed")

    def install_mac(quiet=False):
        """Makes ~/Applications/Desktop Pet.app (with the crab icon) so the pet can be
        started from Launchpad, Spotlight or the Finder like any other app."""
        import shutil
        import tempfile
        contents = os.path.join(MAC_APP, "Contents")
        for d in ("MacOS", "Resources"):
            os.makedirs(os.path.join(contents, d), exist_ok=True)
        make_icon(os.path.join(APP_DIR, "icon.png"))
        tmp = tempfile.mkdtemp()
        try:
            iconset = os.path.join(tmp, "icon.iconset")
            os.makedirs(iconset)
            for size in (16, 32, 128, 256, 512):
                render_icon(size).write_to_png(os.path.join(iconset, f"icon_{size}x{size}.png"))
                render_icon(size * 2).write_to_png(
                    os.path.join(iconset, f"icon_{size}x{size}@2x.png"))
            subprocess.run(["iconutil", "-c", "icns", iconset, "-o",
                            os.path.join(contents, "Resources", "icon.icns")], check=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        launcher = os.path.join(contents, "MacOS", "desktop-pet")
        with open(launcher, "w") as f:   # the Python that has pycairo + PyObjC installed
            f.write(f'#!/bin/sh\nexec "{sys.executable}" "{SCRIPT}" "$@"\n')
        os.chmod(launcher, 0o755)
        with open(os.path.join(contents, "Info.plist"), "wb") as f:
            plistlib.dump({"CFBundleName": "Desktop Pet", "CFBundleDisplayName": "Desktop Pet",
                           "CFBundleIdentifier": "com.desktop-pet",
                           "CFBundleExecutable": "desktop-pet", "CFBundleIconFile": "icon",
                           "CFBundlePackageType": "APPL", "CFBundleVersion": "1.0",
                           "LSUIElement": True}, f)
        subprocess.run(["touch", MAC_APP])           # make Finder notice the new icon
        with open(INSTALLED_MARK, "w") as f:
            f.write(SCRIPT + "\n")
        if not quiet:
            print(f"Installed! Open 'Desktop Pet' from Launchpad or Spotlight ({MAC_APP}).")

    def first_run_setup():
        """Like install.sh on Linux: the first run adds a clickable app with the crab icon."""
        try:
            if not os.path.exists(INSTALLED_MARK):
                install_mac(quiet=True)
        except Exception as e:     # never stop the pet from starting over the app icon
            print(f"Desktop Pet: couldn't create the app ({e})", file=sys.stderr)


# --------------------------------------------------------------------------- entry point
def render_icon(size=256):
    pet = Pet(None, "crab", headless=True)
    pet.state, pet.dir, pet.look, pet.t = "idle", 1, (0.0, 0.0), 0.0
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surf)
    ctx.scale(2.35 * size / 256, 2.35 * size / 256)
    pet.draw_pet(ctx, 54, 84)
    surf.flush()
    return surf


def make_icon(path):
    render_icon(256).write_to_png(path)


def main():
    ap = argparse.ArgumentParser(description="A little animal that roams your desktop.")
    ap.add_argument("--animal", default="crab", choices=["random"] + list(ANIMALS))
    ap.add_argument("--count", type=int, default=1, help="how many pets to start with")
    ap.add_argument("--make-icon", metavar="PNG", help="render the app icon and exit")
    if IS_WIN or IS_MAC:
        ap.add_argument("--install", action="store_true",
                        help="create Desktop + Start menu shortcuts (Windows) or "
                             "~/Applications/Desktop Pet.app (Mac) and exit")
    args = ap.parse_args()
    if args.make_icon:
        make_icon(args.make_icon)
        return
    if (IS_WIN or IS_MAC) and args.install:
        install_windows() if IS_WIN else install_mac()
        return
    if IS_WIN or IS_MAC:
        first_run_setup()
    app = App()
    for _ in range(max(1, args.count)):
        app.add_pet(args.animal)
    if IS_MAC and os.environ.get("DESKTOP_PET_SELFTEST"):
        mac_selftest(app, os.environ.get("DESKTOP_PET_SELFTEST_DIR", "."))
    app.run()


if __name__ == "__main__":
    main()
