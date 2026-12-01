<p align="center"><img src="assets/icon.png" width="120" alt="Pixel crab icon"></p>

<h1 align="center">Desktop Pet</h1>

<p align="center">A little animal that lives on your desktop: it roams around, watches your mouse, does tricks, naps, gets hungry — and gets dizzy if you shake it. Works on <b>Linux</b>, <b>Windows</b> and <b>macOS</b>.</p>

<p align="center"><img src="assets/preview.png" alt="The pets: pixel crab, cat, dog, bunny and fox"></p>

## Features

- 🦀 **24 animals** — Pixel Crab (default), Pixel Pufferfish 🐡 (puffs up into a spiky ball when clicked or picked up), Pixel Porcupine (raises its quills when clicked or picked up), Pixel Armadillo (curls into a ball and rolls; sleeps curled up), Pixel Elephant 🐘 (sprays water from its trunk), Pixel Ferret (does the *dook dook* war dance), Pixel Baby Seal 🦭 (scoots and claps), Pixel Rabbit 🐇 (hops and does binkies), Pixel Penguin 🐧 (waddles and belly-slides), Pixel Koi and Pixel Goldfish 🐟 (float, swim and blow bubbles), Pixel Shrimp 🦐 (does a backwards tail-flip), Pixel Turtle 🐢 (plods along; peekaboo from its shell), Pixel Octopus 🐙 (wiggly tentacles, squirts ink and changes colour), Pixel Orca and Pixel Blue Whale 🐋 (swim and spout water), Pixel Parrot 🦜 (flies, and repeats what the other pets say), Pixel Dragon 🐉 (flies and breathes fire), Pixel Snail 🐌 (very slow; hides in its shell to sleep), Pixel Ghost 👻 (see-through, does a fade-away *BOO!*), Cat, Dog, Bunny, Fox
- 👀 **Eyes follow your mouse**, and it turns to face you
- 🚶 **Roams on its own** — walks, sits, naps (with floating *z*s), chats in speech bubbles
- 🖱️ **Left-click** → a trick: jump, spin, dance, hearts
- ✋ **Drag it** to pick it up — it swings as you move it
- 😵 **Shake it fast** → it gets dizzy (spiral / X eyes, circling stars, staggering)
- 🤗 **Rub the mouse over it** to pet it
- 🍖 **Needs** — hunger, energy and happiness; it tells you when it's hungry or sleepy
- 👫 **Add friends** — several pets at once, and they say hi when they meet
- 🪟 Fully transparent, click-through background, always on top, no taskbar / Dock entry

### Right-click menu

Feed · Play (chases your cursor) · Come here · Dance · Do a trick · Sleep / Wake up · Change animal · Add a friend · Send this one home · Hide all for 15 minutes · Start when I log in · Quit

## Install

### Ubuntu / Linux

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo   # usually only python3-gi-cairo is missing
git clone https://github.com/kakada4life/desktop-pet.git
cd desktop-pet
bash install.sh
```

Then open **Desktop Pet** from the app menu (Super key) or the desktop icon.
On GNOME, if the desktop icon says *untrusted*, right-click it → **Allow Launching**.

Works on X11 and Wayland (it runs through XWayland so it can move its window freely).

### Windows

1. Install **Python 3** from [python.org](https://www.python.org/downloads/) — tick **"Add python.exe to PATH"**.
2. Download this repo (green **Code** button → **Download ZIP**) and unzip it.
3. Double-click **`install_windows.bat`**.

It installs `pycairo`, adds a **Desktop Pet** shortcut to your desktop and Start menu, and starts the pet.

Already have `pycairo`? Just run `python desktop_pet.py`. The first run adds the same crab-icon shortcuts. Run `python desktop_pet.py --install` to add them again.

### macOS

1. Download this repo (green **Code** button → **Download ZIP**) and unzip it — or `git clone` it.
2. Open **Terminal** in that folder and run:

   ```bash
   bash install_mac.sh
   ```

It installs the `cairo` library (with [Homebrew](https://brew.sh)), sets up a private Python environment with `pycairo` and `pyobjc`, then creates **Desktop Pet.app** in your `~/Applications` folder with the crab icon and starts the pet. Open it again any time from **Launchpad** or **Spotlight** (⌘ Space → "Desktop Pet").

On a Mac, **control-click** works the same as right-click to open the pet's menu.

> **Heads-up:** the macOS version is new and hasn't been tested on a real Mac yet. If something looks off, please [open an issue](https://github.com/kakada4life/desktop-pet/issues) describing what you see.

## Run from a terminal

```bash
python3 desktop_pet.py                      # one pixel crab
python3 desktop_pet.py --animal random      # a random animal
python3 desktop_pet.py --animal fox --count 3
python3 desktop_pet.py --animal koi         # a pixel koi fish
python3 desktop_pet.py --animal ghost       # a cute pixel ghost
python3 desktop_pet.py --animal orca        # a killer whale
python3 desktop_pet.py --animal bluewhale   # a blue whale
python3 desktop_pet.py --animal dragon      # a baby dragon
python3 desktop_pet.py --animal octopus     # a wiggly octopus
python3 desktop_pet.py --animal penguin     # a waddling penguin
python3 desktop_pet.py --animal armadillo   # curls up into a ball
python3 desktop_pet.py --animal pufferfish  # click it and it puffs up!
python3 desktop_pet.py --animal parrot --count 2
```

Animals: `crab`, `pufferfish`, `porcupine`, `armadillo`, `elephant`, `ferret`, `seal`, `rabbit`, `penguin`, `koi`, `goldfish`, `shrimp`, `turtle`, `octopus`, `orca`, `bluewhale`, `parrot`, `dragon`, `snail`, `ghost`, `cat`, `dog`, `bunny`, `fox`, `random`.

## Tweaking

Everything is in the single file [`desktop_pet.py`](desktop_pet.py) and all the art is drawn in code with cairo — no image files.

- `DIZZY_AT` — how hard you need to shake it before it gets dizzy (lower = dizzier)
- `ANIMALS` — colours, sounds and petting messages for each animal
- `CHATTER` — random things it says

## How it works

- **Drawing:** every frame is drawn with [pycairo](https://pycairo.readthedocs.io/) at ~30 fps.
- **Linux:** a GTK 3 override-redirect window with an RGBA visual; only the area around the pet receives clicks.
- **macOS:** a borderless, clear `NSWindow` (via [PyObjC](https://pyobjc.readthedocs.io/)) floating on every Space. cairo draws at Retina resolution into a buffer that is shown as a Core Graphics image; each frame the app checks whether the mouse is over a drawn pixel and makes the rest of the window click-through.
- **Windows:** a tkinter window turned into a Win32 *layered window*; cairo draws straight into a DIB that is shown with `UpdateLayeredWindow`, giving per-pixel transparency (fully transparent pixels are click-through).
