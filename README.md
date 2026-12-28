# Vinyl MP4

Run `uv run vinyl-mp4 "My Track.mp3"` to create `My Track.mp4` beside it.
The default DSNK treatment combines audio-reactive VHS glitches, a spinning
photographic LP with a hot-pink label, and Y2K GIFs timed to four-bar phrases.
The label uses the MP3 title tag, falling back to the filename without the
extension. Use `--name` to override it.

The full-length output is 1920×1080 at 30 fps with H.264 video (26 Mbps target)
and AAC audio (320 kbps target). An existing output at the same path is replaced
after a successful render. Use `-o` to choose a different destination.

## Requirements

- **Python 3.13+**
- **FFmpeg** - Must be installed and available in PATH
- **OpenGL** - Required for GPU-accelerated rendering

### Installing FFmpeg

**macOS (Homebrew):**

```bash
brew install ffmpeg
```

**Ubuntu/Debian:**

```bash
sudo apt install ffmpeg
```

**Windows:**
Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH.

## Installation

Using [uv](https://docs.astral.sh/uv/) (recommended):

```bash
git clone https://github.com/davidhughhenrymack/vinyl-mp4.git
cd vinyl-mp4
uv sync
```

Or with pip:

```bash
pip install -e .
```

## Quick Start

```bash
# Render a full track (outputs song.mp4 next to the input file)
uv run vinyl-mp4 song.mp3

# Render 20 seconds at 480p with a specific shader
uv run vinyl-mp4 song.flac --limit 20 --480p --shader terrain

# Override the printed title
uv run vinyl-mp4 song.mp3 --name "Track Title"

# Preview a single frame at the 10-second mark
uv run vinyl-mp4 song.mp3 --frame 10
```

## Usage

```
vinyl-mp4 INPUT [OPTIONS]
```

`INPUT` can be any audio file supported by FFmpeg (MP3, FLAC, WAV, etc.).

### Resolution Presets

| Flag     | Resolution  |
|----------|-------------|
| `--480p` | 854 x 480   |
| `--720p` | 1280 x 720  |
| `--1080p`| 1920 x 1080 (default) |
| `--1440p`| 2560 x 1440 |
| `--4k`   | 3840 x 2160 |

Or pass `--width` and `--height` directly to override presets.

### Options

| Option | Description |
|--------|-------------|
| `-o, --output PATH` | Output file path (MP4 for video, PNG for `--frame`) |
| `--fps INT` | Frames per second (default: 30) |
| `--limit SECONDS` | Render only the first N seconds |
| `--start SECONDS` | Start from N seconds into the audio |
| `--name TEXT` | Override the track name on the vinyl label |
| `--rim-text TEXT` | Rim text for classic vinyl designs |
| `--frame SECONDS` | Render a single frame to PNG instead of video |
| `--shader NAME` | Background shader (see below) |
| `--color NAME` | Base color: red, orange, yellow, lime, green, teal, cyan, sky, blue, indigo, purple, violet, magenta, pink |
| `--als PATH` | Optional Ableton `.als` file to feed per-track MIDI note signals to shaders |
| `--no-audio-viz` | Use ALS-only visualization inputs (requires `--als`) |

### Shaders

| Name | CLI flag | Description |
|------|----------|-------------|
| DSNK (default) | `--shader dsnk` | Tape feedback, Y2K GIFs and photographic vinyl |
| FBM Warp | `--shader fbm` | Flowing fractal Brownian motion patterns |
| Melted Sphere | `--shader melted` | Raymarched iridescent blob |
| Retro Terrain | `--shader terrain` | Wireframe terrain with perspective projection |
| Aurora Wave | `--shader aurora` | Undulating aurora borealis waves |

Use `--shader auto --fps 60` for the original filename-based shader selection and frame rate.

### Examples

```bash
# Basic conversion (DSNK, 1080p, 30 fps)
uv run vinyl-mp4 song.mp3

# Custom output path
uv run vinyl-mp4 song.mp3 -o output/my_video.mp4

# First 30 seconds only (output: song-30s.mp4)
uv run vinyl-mp4 song.mp3 --limit 30

# Start from 60 seconds in, render 20 seconds
uv run vinyl-mp4 song.mp3 --start 60 --limit 20

# Custom label text
uv run vinyl-mp4 song.mp3 --name "My Track" --rim-text "SIDE A"

# Pick shader + color
uv run vinyl-mp4 song.mp3 --shader terrain --color cyan

# Drive visualization from Ableton MIDI tracks only
uv run vinyl-mp4 song.flac --als media/hey.als --no-audio-viz --shader terrain

# Quick frame preview
uv run vinyl-mp4 song.mp3 --frame 5.5 -o preview.png

# Lower FPS for smaller file
uv run vinyl-mp4 song.mp3 --fps 24
```

## How It Works

1. **Audio Analysis** - Loads the audio file, extracts metadata (title/artist), and computes per-frame energy in three frequency bands:
   - **Low** (<250 Hz) - Bass and kick drums
   - **Mid** (250-4000 Hz) - Vocals, instruments
   - **High** (>4000 Hz) - Hi-hats, cymbals, brightness
2. **Beat detection** estimates the phrase grid for DSNK. Other shaders can use filename-derived colors.
3. **Rendering** uses ModernGL to composite the background, animated stickers and record.
4. **Encoding** streams frames to FFmpeg, selecting the source audio even if the MP3 has embedded cover art.

### DSNK Wall

The DSNK shader plays the 24 animated GIFs from the DJ wall behind the record.
The title and `--gif-seed` (default 6) determine the shuffled order, sizes
and positions. The detector estimates a steady tempo (85–180 BPM) from
the full recording, then uses bass accents and changes in the spectrum
to estimate downbeats and phrase alignment in 4/4. The opening phrase is
clear. GIFs alternate one phrase on, one off. Set `--phrase-bars 8` for
32-beat phrases (default 4 bars, 16 beats). The grid continues across
breaks and stays anchored with `--start` and `--limit`. Tracks with tempo
changes can drift. Without a reliable pulse, stickers are skipped.
Use `--no-gifs` to keep just the audio-reactive tape effect. Sources are in
`src/vinyl_mp4/gifs/SOURCES.md`.

### Release-specific reels

The captioned, 32-beat promo edits are separate from full-track rendering.
For the original two releases, run `uv run python scripts/dsnk_reels.py 1 --audio song.mp3`
(or use `2` for the second release) from the project root. This requires the
original matching `promo/DSNK001-Vertical.mp4` or `promo/DSNK002-Vertical.mp4`,
the landscape render (override with `--video`), and Montserrat Bold and BlackItalic
in `~/Library/Fonts`. Use `--proof` for stills. The source media are not in Git.

## Development

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=vinyl_mp4

# Run a specific test file
uv run pytest tests/test_audio.py -v
```

### Project Structure

```
vinyl-mp4/
├── pyproject.toml
├── README.md
├── src/
│   └── vinyl_mp4/
│       ├── __init__.py
│       ├── __main__.py          # python -m entry point
│       ├── cli.py               # Command-line interface
│       ├── audio.py             # Audio loading and energy analysis
│       ├── renderer.py          # OpenGL rendering pipeline
│       ├── encoder.py           # FFmpeg video encoding
│       └── shaders/
│           ├── __init__.py      # Shader registry
│           ├── base.py          # BaseShader abstract class
│           ├── fbm_warp.py      # FBM Warp shader
│           ├── melted_sphere.py # Melted Sphere shader
│           ├── retro_terrain.py # Retro Terrain shader
│           ├── aurora_wave.py   # Aurora Wave shader
│           └── vinyl.py         # Vinyl record overlay
└── tests/
```

## License

MIT License - see [LICENSE](LICENSE) for details.
