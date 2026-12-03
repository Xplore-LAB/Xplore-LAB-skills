"""Compare or rank raster images from local files and direct image URLs."""

import argparse
import json
from io import BytesIO
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageOps, ImageStat


NORMALIZED_SIZE = (160, 160)
FOREGROUND_TOLERANCE = 18
MAX_REMOTE_IMAGE_BYTES = 15 * 1024 * 1024


def load_rgba(source):
    if source.lower().startswith(("https://", "http://")):
        request = Request(source, headers={"User-Agent": "find-image-source/1.0"})
        with urlopen(request, timeout=12) as response:
            if response.headers.get_content_type() == "text/html":
                raise ValueError("URL points to a web page. Pass a direct raster image URL.")
            data = response.read(MAX_REMOTE_IMAGE_BYTES + 1)
        if len(data) > MAX_REMOTE_IMAGE_BYTES:
            raise ValueError("Remote image exceeds the 15 MiB download limit.")
        source = BytesIO(data)

    with Image.open(source) as image:
        return ImageOps.exif_transpose(image).convert("RGBA")


def threshold(mask):
    return mask.point(lambda value: 255 if value > FOREGROUND_TOLERANCE else 0)


def difference_from_white(rgb):
    red, green, blue = ImageOps.invert(rgb).split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def trim_and_composite(image):
    alpha = image.getchannel("A")
    background = Image.new("RGBA", image.size, "white")
    rgb = Image.alpha_composite(background, image).convert("RGB")
    if alpha.getextrema()[0] < 255:
        bounds = threshold(alpha).getbbox()
    else:
        width, height = image.size
        corners = [(0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)]
        white_corners = all(min(rgb.getpixel(point)) >= 245 for point in corners)
        bounds = threshold(difference_from_white(rgb)).getbbox() if white_corners else None
    return rgb.crop(bounds) if bounds else rgb


def normalize(image):
    rgb = trim_and_composite(image)
    thumbnail = ImageOps.contain(rgb, NORMALIZED_SIZE, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", NORMALIZED_SIZE, "white")
    x = (canvas.width - thumbnail.width) // 2
    y = (canvas.height - thumbnail.height) // 2
    canvas.paste(thumbnail, (x, y))
    aspect = rgb.width / rgb.height
    return canvas, threshold(difference_from_white(canvas)), aspect


def compare(reference, candidate, reference_norm):
    ref_canvas, ref_mask, ref_aspect = reference_norm
    candidate_canvas, candidate_mask, candidate_aspect = normalize(candidate)
    union = ImageChops.lighter(ref_mask, candidate_mask)
    intersection = ImageChops.darker(ref_mask, candidate_mask)
    visible = union.histogram()[255]
    difference = ImageChops.difference(ref_canvas, candidate_canvas)
    color_error = sum(ImageStat.Stat(difference, mask=union).mean) / (3 * 255) if visible else 0.0
    return {
        "same_rgba_pixels": reference.size == candidate.size and reference.tobytes() == candidate.tobytes(),
        "normalized_foreground_color_error_pct": round(100 * color_error, 2),
        "normalized_foreground_overlap_pct": (
            round(100 * intersection.histogram()[255] / visible, 2) if visible else None
        ),
        "trimmed_aspect_gap_pct": round(
            100 * (1 - min(ref_aspect, candidate_aspect) / max(ref_aspect, candidate_aspect)), 2
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", help="Local raster image or direct image URL.")
    parser.add_argument("candidates", nargs="+", help="Local raster images or direct image URLs.")
    parser.add_argument("--crop", type=int, nargs=4, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    parser.add_argument("--rank", action="store_true", help="Order candidates by visual similarity.")
    args = parser.parse_args()

    try:
        reference = load_rgba(args.reference)
        if args.crop:
            left, top, right, bottom = args.crop
            if not (0 <= left < right <= reference.width and 0 <= top < bottom <= reference.height):
                parser.error("--crop must describe a positive-area rectangle inside the reference image")
            reference = reference.crop(tuple(args.crop))
        reference_norm = normalize(reference)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.error(f"Reference image: {error}")

    results = []
    errors = []
    for source in args.candidates:
        try:
            candidate = load_rgba(source)
            metrics = compare(reference, candidate, reference_norm)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            errors.append({"candidate": source, "error": str(error)})
            continue
        results.append({"candidate": source, "candidate_size": list(candidate.size), **metrics})

    if args.rank:
        results.sort(
            key=lambda item: (
                not item["same_rgba_pixels"],
                item["normalized_foreground_color_error_pct"],
                -(item["normalized_foreground_overlap_pct"] or 0),
                item["trimmed_aspect_gap_pct"],
            )
        )

    output = {"reference_size": list(reference.size), "candidates": results}
    if errors:
        output["errors"] = errors
    print(json.dumps(output, ensure_ascii=False, indent=2))
    if not results:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
