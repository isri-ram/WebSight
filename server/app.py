"""Local server that describes images for the WebSight browser extension."""

import argparse
import io
import threading

from flask import Flask, jsonify, request
from PIL import Image, ImageOps, UnidentifiedImageError

HOST, PORT = "127.0.0.1", 5005  # keep in step with SERVER in extension/background.js
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def open_image(data: bytes) -> Image.Image:
    """Decode an image, turn it upright, and put transparent images on white."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if image.has_transparency_data:
        image = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image)
    return image.convert("RGB")


def create_app(captioner) -> Flask:
    """`captioner` is any object with a `describe(image) -> str` method."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
    one_at_a_time = threading.Lock()

    @app.get("/health_check")
    def health_check():
        return jsonify(status="ok")

    @app.post("/process_image")
    def process_image():
        # Web pages cannot send this content type to another site without permission, which this
        # server never gives. So only the extension can use it, not every page you visit.
        if not request.mimetype.startswith("image/"):
            return jsonify(error="Send the image itself, with an image/* content type"), 415
        try:
            image = open_image(request.get_data())
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
            return jsonify(error="This image format is not supported"), 422
        with one_at_a_time:
            return jsonify(text=captioner.describe(image))

    return app


def main() -> None:
    from captioner import DEFAULT_MODEL, Captioner

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", default=DEFAULT_MODEL, help="BLIP captioning model: Hugging Face name or local folder"
    )
    args = parser.parse_args()
    print(f"Loading {args.model}. The first run downloads about 1 GB.")
    app = create_app(Captioner(args.model))
    app.run(host=HOST, port=PORT)


if __name__ == "__main__":
    main()
