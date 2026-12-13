"""ffprobe / ffmpeg wrappers: probe, encode with x265, verify, score with VMAF."""
import json
import logging
import subprocess
from dataclasses import dataclass

from .config import Config

log = logging.getLogger(__name__)

# Pixel formats x265 can take as they are; anything else is converted to 10-bit
X265_PIX_FMTS = {"yuv420p", "yuv420p10le", "yuv422p", "yuv422p10le", "yuv444p", "yuv444p10le"}


class MediaError(RuntimeError):
    pass


@dataclass
class Probe:
    codec: str
    width: int
    height: int
    pix_fmt: str
    fps: float
    duration: float
    bitrate: int
    video_packets: int
    audio_streams: int
    dolby_vision: bool

    @property
    def bpp(self) -> float:
        """Bits per pixel per frame of the video stream."""
        pixels = self.width * self.height * (self.fps or 30.0)
        return self.bitrate / pixels if pixels else 0.0


def _run(cmd: list[str], timeout: int | None = None) -> subprocess.CompletedProcess:
    log.debug("run: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise MediaError(f"{cmd[0]} exited {proc.returncode}: {' | '.join(tail)}")
    return proc


def _fraction(value: str) -> float:
    try:
        num, _, den = value.partition("/")
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(path: str) -> Probe:
    out = _run(["ffprobe", "-v", "error", "-count_packets", "-show_streams", "-show_format",
                "-of", "json", path]).stdout
    data = json.loads(out)
    videos = [s for s in data.get("streams", []) if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")]
    if not videos:
        raise MediaError("no video stream")
    v = videos[0]
    fmt = data.get("format", {})
    duration = float(v.get("duration") or fmt.get("duration") or 0)
    bitrate = int(v.get("bit_rate") or fmt.get("bit_rate") or 0)
    dv = any(sd.get("side_data_type", "").startswith("DOVI") for sd in v.get("side_data_list", []))
    return Probe(
        codec=v.get("codec_name", ""),
        width=int(v.get("width") or 0),
        height=int(v.get("height") or 0),
        pix_fmt=v.get("pix_fmt", ""),
        fps=_fraction(v.get("avg_frame_rate") or v.get("r_frame_rate") or "0"),
        duration=duration,
        bitrate=bitrate,
        video_packets=int(v.get("nb_read_packets") or 0),
        audio_streams=sum(1 for s in data.get("streams", []) if s.get("codec_type") == "audio"),
        dolby_vision=dv,
    )


def encode(cfg: Config, src: str, dst: str, crf: int, pix_fmt: str) -> None:
    """Re-encode the first video stream with x265; copy audio and container metadata.

    -noautorotate keeps the rotation flag instead of rotating pixels, and
    -fps_mode passthrough keeps every frame timestamp of the original.
    """
    out_pix = pix_fmt if pix_fmt in X265_PIX_FMTS else "yuv420p10le"
    x265_params = f"log-level=error:frame-threads=2:pools={cfg.threads_effective()}"
    _run([
        "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
        "-threads", str(cfg.decode_threads), "-noautorotate", "-i", src,
        "-map", "0:v:0", "-map", "0:a?", "-map_metadata", "0",
        "-movflags", "+use_metadata_tags+faststart",
        "-c:v", "libx265", "-preset", cfg.x265_preset, "-crf", str(crf),
        "-pix_fmt", out_pix, "-tag:v", "hvc1", "-x265-params", x265_params,
        "-fps_mode", "passthrough", "-c:a", "copy", dst,
    ])


def count_frames(path: str, threads: int) -> int:
    """Frames a player shows: decodes the stream and honours the edit list
    (phones mark a few leading frames as not displayed)."""
    out = _run(["ffprobe", "-v", "error", "-threads", str(threads), "-count_frames",
                "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                "-of", "default=nw=1:nk=1", path]).stdout
    return int(out.strip().splitlines()[0])


def verify(src: Probe, src_frames: int, out: Probe) -> None:
    """Structural checks: same shown frames, same length, same audio, same geometry."""
    if out.video_packets != src_frames:
        raise MediaError(f"frame count {out.video_packets} != {src_frames}")
    if abs(out.duration - src.duration) > 0.2:
        raise MediaError(f"duration {out.duration:.2f}s != {src.duration:.2f}s")
    if out.audio_streams != src.audio_streams:
        raise MediaError(f"audio streams {out.audio_streams} != {src.audio_streams}")
    if (out.width, out.height) != (src.width, src.height):
        raise MediaError(f"size {out.width}x{out.height} != {src.width}x{src.height}")


def vmaf(cfg: Config, distorted: str, reference: str, log_path: str) -> float:
    """Mean VMAF of distorted against reference, both scaled to fit 1920 px.

    Frames are paired by index (settb=1/30,setpts=N): pairing by timestamp
    misaligns variable-frame-rate phone videos.
    """
    scale = ("scale=w='if(gte(iw,ih),min(1920,iw),-2)':h='if(gte(iw,ih),-2,min(1920,ih))'"
             ":flags=bicubic,format=yuv420p10le")
    prep = f"settb=1/30,setpts=N,{scale}"
    graph = (f"[0:v]{prep}[d];[1:v]{prep}[r];"
             f"[d][r]libvmaf=n_subsample={cfg.vmaf_subsample}:n_threads={cfg.threads_effective()}"
             f":log_fmt=json:log_path={log_path}")
    dt = str(cfg.decode_threads)
    _run(["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-filter_threads", dt,
          "-threads", dt, "-noautorotate", "-i", distorted,
          "-threads", dt, "-noautorotate", "-i", reference,
          "-an", "-lavfi", graph, "-f", "null", "-"])
    with open(log_path) as fh:
        data = json.load(fh)
    return float(data["pooled_metrics"]["vmaf"]["mean"])
