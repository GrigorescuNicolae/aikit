#!/usr/bin/env python3
"""Slice a rendered diagram PNG into native-resolution tiles for full-resolution verification.

A large diagram is downscaled when viewed whole, which hides the exact defects that
matter (edges routed through node bodies, floating labels, icon/text overlap). This
writes readable tiles (each <= --max-tile px on a side) so every region can be
inspected at true pixel size.

The image is tiled at NATIVE resolution into a grid of cells in BOTH dimensions, so
wide diagrams are handled as well as tall ones, with a small --overlap so nothing
important falls on a seam. If the image already fits in one tile, a single ".full"
copy is written. Tile paths (row/col) are printed; read every one.

    crop-verify.py diagram.png
    crop-verify.py diagram.png --out-dir /tmp/tiles --max-tile 1400 --overlap 120

Uses Pillow when installed, otherwise ImageMagick (`magick`, or `convert` on IM6).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def size_of(png: Path) -> tuple[int, int]:
	try:
		from PIL import Image
		with Image.open(png) as img:
			return img.size
	except ImportError:
		out = subprocess.run([*magick("identify"), "-format", "%w %h", str(png)],
							 capture_output=True, text=True, check=True).stdout
		width, height = out.split()
		return int(width), int(height)


def magick(tool: str) -> list[str]:
	if shutil.which("magick"):
		return ["magick", tool] if tool != "convert" else ["magick"]
	if shutil.which(tool):
		return [tool]
	sys.exit("crop-verify: needs Pillow (pip install pillow) or ImageMagick")


def crop(png: Path, box: tuple[int, int, int, int], dest: Path) -> None:
	left, top, width, height = box
	try:
		from PIL import Image
		with Image.open(png) as img:
			img.crop((left, top, left + width, top + height)).save(dest)
	except ImportError:
		subprocess.run([*magick("convert"), str(png), "-crop", f"{width}x{height}+{left}+{top}",
						"+repage", str(dest)], check=True)


def starts(full: int, tile: int, step: int) -> list[int]:
	return list(range(0, full, step)) if full > tile else [0]


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
	parser.add_argument("png", type=Path)
	parser.add_argument("--out-dir", type=Path)
	parser.add_argument("--max-tile", type=int, default=1500)
	parser.add_argument("--overlap", type=int, default=120)
	args = parser.parse_args()

	png = args.png.resolve()
	if not png.is_file():
		sys.exit(f"crop-verify: not found: {png}")
	if args.overlap >= args.max_tile:
		sys.exit("crop-verify: --overlap must be smaller than --max-tile")
	out_dir = args.out_dir or png.parent / "verify-tiles"
	out_dir.mkdir(parents=True, exist_ok=True)

	full_w, full_h = size_of(png)
	print(f"source: {full_w}x{full_h}  ({png})")

	written = []
	if full_w <= args.max_tile and full_h <= args.max_tile:
		dest = out_dir / f"{png.stem}.full.png"
		shutil.copyfile(png, dest)  # already small enough to read whole
		written.append(dest)
	else:
		step = args.max_tile - args.overlap
		for row, top in enumerate(starts(full_h, args.max_tile, step)):
			for col, left in enumerate(starts(full_w, args.max_tile, step)):
				box = (left, top, min(args.max_tile, full_w - left), min(args.max_tile, full_h - top))
				dest = out_dir / f"{png.stem}.r{row}c{col}.png"
				crop(png, box, dest)
				written.append(dest)

	print(f"tiles ({len(written)}) at native resolution:")
	for path in written:
		print(f"  {path}")


if __name__ == "__main__":
	main()
