# ascii-christmas

A 21-second Christmas reel drawn entirely in coloured ASCII characters, in 9:16
vertical format (1080x1920) - ready for Instagram Reels, TikTok and Stories.

The top of the screen is Mei Mei (a cat) rendered as ASCII art; the bottom is
this very script scrolling past like a live coding view. Everything is timed
to the beat of the song (123 BPM).

## What happens

1. A comet flies in and traces Mei Mei's outline, and she fills in as ASCII.
2. The room appears: a snowy window, a Christmas tree with twinkling lights, a floor.
3. A Santa hat drops onto her head, she says **mew!** in a big speech bubble, and hearts float up.
4. Her paw rises and waves. A present pops in, the lid flips open, the club
   logo floats up out of the box and back down, and the lid closes.
5. "Enjoy your winter holiday!" writes itself in script lettering.
6. "with love, Mei Mei" writes itself, and a sparkle burst goes off on the song's final hit.

## Setup

```bash
pip install -r requirements.txt
```

Requires Python 3.9+ (uses OpenCV, NumPy, Pillow, pygame and imageio-ffmpeg).

## Add the song

The song is not included in this repo. Put your own audio file in the project
folder and name it exactly `song.mp3` (`song.ogg`, `song.wav` and `song.m4a`
also work).

The timings in `mei_mei.py` (the `T_*` constants near the top) are locked to a
123 BPM beat grid (`BEAT = 0.488` seconds). If you use a different song, change
`BEAT`, `LENGTH` and the `T_*` cues to match its tempo and length. To start
partway into a track, set `SONG_START` (in seconds).

## Run

```bash
python mei_mei.py          # play in a window  (R = replay, Q / Esc = quit)
python mei_mei.py --save   # render mei_mei.mp4 (with the song if found)
```

In VS Code you can also press F5 and pick "Play Mei Mei" or "Save MP4 (with song)".
On Windows you can double-click `run_windows.bat`; on macOS run `./run_mac.sh`.

## Customise

Edit the top of `mei_mei.py`:

| Setting | What it does |
| --- | --- |
| `MESSAGE`, `END_TEXT` | the two lines of lettering |
| `HANDLE` | the handle shown in the code panel's status bar |
| `TEXT_COLOR` | colour of the lettering |
| `SONG_START` | where in the song to start |
| `T_*` / `BEAT` | when each part of the animation happens |

Swap `mei.png` for another photo to change the character, and `logo.png` (a round
PNG with transparency) to change the logo in the present.

## Files

- `mei_mei.py` - the whole animation
- `mei.png` - the photo that gets turned into ASCII
- `logo.png` - the club logo that comes out of the present
- `requirements.txt` - Python dependencies
