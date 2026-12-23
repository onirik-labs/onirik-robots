"""Write frames as a small film. The encoder is whatever this machine has: ffmpeg, else GStreamer, else an animated WebP picture."""
import functools
import shutil
import subprocess

from PIL import Image

KBITS = 900  # per second: about 1 MB for the longest film


@functools.cache
def encoder():
    """The name of the first one that works. A program can be there and not start, so it has to make a film first."""
    for name, command in COMMANDS.items():
        if shutil.which(command(64, 64, 10, "/dev/null")[0]) and _feed(command(64, 64, 10, "/dev/null"), [bytes(64 * 64 * 3)] * 5):
            return name
    return "webp"


def write(stem, frames, fps):
    """Frames are arrays of height x width x 3 bytes. Returns the file: stem.webm, or stem.webp without an encoder."""
    frames = iter(frames)
    first = next(frames)
    height, width = first.shape[:2]
    chain = (frame.tobytes() for part in ((first,), frames) for frame in part)
    if (name := encoder()) == "webp":
        return _webp(stem.with_suffix(".webp"), (width, height), chain, fps)
    file = stem.with_suffix(".webm")
    if not _feed(COMMANDS[name](width, height, fps, file), chain):
        raise RuntimeError(f"{name} could not write {file.name}")
    return file


def _ffmpeg(width, height, fps, file):
    return ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-c:v", "libvpx-vp9",
            "-b:v", f"{KBITS}k", "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-pix_fmt", "yuv420p", "-f", "webm", str(file)]  # fmt: skip


def _gstreamer(width, height, fps, file):
    return ["gst-launch-1.0", "-q", "fdsrc", "fd=0", "!", "rawvideoparse", "format=rgb", f"width={width}", f"height={height}", f"framerate={fps}/1", "!", "videoconvert",
            "!", "video/x-raw,format=I420", "!", "vp9enc", f"target-bitrate={KBITS * 1000}", "deadline=1000000", "cpu-used=4", "threads=2", "keyframe-max-dist=60",
            "!", "webmmux", "!", "filesink", f"location={file}"]  # fmt: skip


COMMANDS = {"ffmpeg": _ffmpeg, "GStreamer": _gstreamer}


def _feed(command, frames):
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with process.stdin as pipe:
            for frame in frames:
                pipe.write(frame)
    except BrokenPipeError:
        pass  # the exit code says the rest
    return process.wait() == 0


def _webp(file, size, frames, fps):
    """Every third frame, in a third of the area: an animated picture has no motion compensation."""
    small = (size[0] * 3 // 5, size[1] * 3 // 5)
    pictures = [Image.frombytes("RGB", size, frame).resize(small) for i, frame in enumerate(frames) if i % 3 == 0]
    pictures[0].save(file, save_all=True, append_images=pictures[1:], duration=round(3000 / fps), loop=0, quality=55, method=4)
    return file
