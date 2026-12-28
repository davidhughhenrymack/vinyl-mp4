"""Video encoding using FFmpeg subprocess."""

import subprocess
import shutil
from typing import Optional


class FFmpegNotFoundError(Exception):
    """Raised when FFmpeg is not available."""

    pass


def check_ffmpeg() -> bool:
    """Check if FFmpeg is available on the system.

    Returns:
        True if ffmpeg is available, False otherwise.
    """
    return shutil.which("ffmpeg") is not None


def get_ffmpeg_version() -> Optional[str]:
    """Get the FFmpeg version string.

    Returns:
        Version string if ffmpeg is available, None otherwise.
    """
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0:
            # First line typically contains version
            first_line = result.stdout.split("\n")[0]
            return first_line
        return None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


class VideoEncoder:
    """Encodes raw video frames to MP4 using FFmpeg.

    Streams raw RGBA frames to ffmpeg via stdin and muxes with
    the original audio track.
    """

    def __init__(
        self,
        output_path: str,
        audio_path: str,
        width: int,
        height: int,
        fps: int,
        duration_limit: Optional[float] = None,
        start_offset: Optional[float] = None,
        release: bool = False,
    ):
        """Initialize the encoder and start FFmpeg process.

        Args:
            output_path: Path for output MP4 file.
            audio_path: Path to audio file for muxing.
            width: Video frame width in pixels.
            height: Video frame height in pixels.
            fps: Video frames per second.
            release: Use the DSNK release encoding settings.
            duration_limit: Optional limit on output duration in seconds.
            start_offset: Optional start position in seconds to seek into audio.

        Raises:
            FFmpegNotFoundError: If FFmpeg is not installed.
        """
        self.output_path = output_path
        self.audio_path = audio_path
        self.width = width
        self.height = height
        self.fps = fps
        self.duration_limit = duration_limit
        self.start_offset = start_offset

        # Build FFmpeg command
        # Input: raw RGBA video from stdin
        # Input: audio from file
        # Output: H.264 video + AAC audio in MP4 container
        cmd = [
            "ffmpeg",
            "-y",  # Overwrite output without asking
            "-hide_banner",
            "-loglevel",
            "error",
            # Video input (raw frames from pipe)
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{width}x{height}",
            "-r",
            str(fps),
            "-i",
            "pipe:0",
        ]

        # Add audio input with optional seek
        if start_offset is not None and start_offset > 0:
            cmd.extend(["-ss", str(start_offset)])
        cmd.extend(["-i", audio_path, "-map", "0:v:0", "-map", "1:a:0"])

        # Add duration limit if specified
        if duration_limit is not None:
            cmd.extend(["-t", str(duration_limit)])

        cmd.extend(
            [
                "-c:v", "libx264",
                "-preset", "veryfast" if release else "ultrafast",
                # Match the 1080p releases. Keep constant quality at other sizes.
                *(["-b:v", "26M"] if release and (width, height) == (1920, 1080)
                  else ["-crf", "18"]),
                "-pix_fmt",
                "yuv420p",
                # Audio codec settings
                "-c:a",
                "aac",
                "-b:a",
                "320k" if release else "192k",
                "-movflags", "+faststart",
                # Use shortest stream (in case of length mismatch)
                "-shortest",
                # Output
                output_path,
            ]
        )

        try:
            self.proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
        except FileNotFoundError as e:
            raise FFmpegNotFoundError(
                "FFmpeg not found. Please install FFmpeg to use this tool.\n"
                "On macOS: brew install ffmpeg\n"
                "On Ubuntu: sudo apt install ffmpeg"
            ) from e
        self._cmd = cmd

    def write_frame(self, frame_data: bytes) -> None:
        """Write a single frame to the encoder.

        Args:
            frame_data: Raw RGBA pixel data (width * height * 4 bytes).
        """
        if not self.proc.stdin:
            raise RuntimeError("FFmpeg stdin is not available.")
        try:
            self.proc.stdin.write(frame_data)
        except BrokenPipeError as e:
            # FFmpeg exited early; surface stderr instead of a generic pipe error.
            # (Most commonly: missing encoder like libx264, invalid paths, or FFmpeg failing to open output.)
            try:
                self.proc.stdin.close()
            except Exception:
                pass
            # Prevent subprocess.communicate() from trying to flush a closed stdin (py3.13).
            self.proc.stdin = None

            stderr_data = b""
            try:
                # If ffmpeg already exited, communicate() returns immediately.
                _, stderr_data = self.proc.communicate(timeout=1)
            except Exception:
                # Fall back to whatever we can read without hanging.
                if self.proc.stderr:
                    try:
                        stderr_data = self.proc.stderr.read()
                    except Exception:
                        stderr_data = b""

            stderr_text = (stderr_data or b"").decode("utf-8", errors="replace").strip()
            msg = "FFmpeg exited early while writing frames."
            if stderr_text:
                msg += f"\n\nffmpeg stderr:\n{stderr_text}"
            raise RuntimeError(msg) from e

    def finish(self) -> None:
        """Finish encoding and wait for FFmpeg to complete.

        This closes the input stream and waits for FFmpeg to finish
        writing the output file.
        """
        if self.proc.stdin:
            self.proc.stdin.close()
            # Prevent subprocess.communicate() from trying to flush a closed stdin (py3.13).
            self.proc.stdin = None

        # Wait for FFmpeg to complete and capture output.
        # communicate() is safe here; stdin is closed and stdout is DEVNULL.
        _, stderr_data = self.proc.communicate()

        if self.proc.returncode != 0:
            raise RuntimeError(
                f"FFmpeg failed with return code {self.proc.returncode}:\n"
                f"{(stderr_data or b'').decode('utf-8', errors='replace')}"
            )

    def abort(self) -> None:
        """Abort encoding and terminate FFmpeg process."""
        if self.proc.stdin:
            try:
                self.proc.stdin.close()
            except BrokenPipeError:
                pass

        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
