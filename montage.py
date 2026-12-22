#!/usr/bin/env python3
"""Assemble vertical (9:16) short-form video montages using FFmpeg."""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def run(cmd: list[str]) -> None:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"FFmpeg error:\n{result.stderr}")


def collect_clips(inputs: list[str]) -> list[Path]:
    clips: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            clips.extend(sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTS))
        elif p.is_file():
            clips.append(p)
        else:
            sys.exit(f"Input not found: {raw}")
    if not clips:
        sys.exit("No video clips found.")
    return clips


def build_montage(clips: list[Path], output: Path, audio: Path | None, fps: int) -> None:
    if not shutil.which("ffmpeg"):
        sys.exit("FFmpeg is required. Install it and ensure 'ffmpeg' is on your PATH.")

    vf = (
        f"scale=1080:1920:force_original_aspect_ratio=increase,"
        f"crop=1080:1920,fps={fps},format=yuv420p"
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        normalized: list[Path] = []

        for idx, clip in enumerate(clips, start=1):
            out_clip = tmp_dir / f"clip_{idx:03d}.mp4"
            run([
                "ffmpeg", "-y", "-i", str(clip),
                "-vf", vf,
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(out_clip),
            ])
            normalized.append(out_clip)

        concat_file = tmp_dir / "clips.txt"
        concat_file.write_text(
            "\n".join(f"file '{c.as_posix()}'" for c in normalized) + "\n",
            encoding="utf-8",
        )

        merged = tmp_dir / "merged.mp4" if audio else output
        run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_file), "-c", "copy", str(merged),
        ])

        if audio:
            run([
                "ffmpeg", "-y", "-i", str(merged), "-i", str(audio),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(output),
            ])


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a 1080x1920 (9:16) video montage.")
    parser.add_argument("inputs", nargs="+", help="Video files or a directory of clips")
    parser.add_argument("-o", "--output", default="montage.mp4", help="Output MP4 path")
    parser.add_argument("-a", "--audio", default=None, help="Optional voiceover/music track")
    parser.add_argument("--fps", type=int, default=30, help="Target frame rate (default: 30)")
    args = parser.parse_args()

    clips = collect_clips(args.inputs)
    audio_path = Path(args.audio) if args.audio else None
    if audio_path and not audio_path.is_file():
        sys.exit(f"Audio file not found: {audio_path}")

    out_path = Path(args.output)
    build_montage(clips, out_path, audio_path, args.fps)
    print(f"Montage saved to {out_path} ({len(clips)} clips)")


if __name__ == "__main__":
    main()
