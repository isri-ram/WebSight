"""Turns an image into a one-sentence description."""

import re

import torch
from PIL import Image
from transformers import BlipForConditionalGeneration, BlipProcessor

DEFAULT_MODEL = "Salesforce/blip-image-captioning-base"


def best_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def tidy(caption: str) -> str:
    """Screen readers already announce "image", so drop openings such as "a photo of"."""
    caption = re.sub(r"^(an?|the) (photo|picture|image)( of)?\s+", "", caption.strip(), flags=re.IGNORECASE)
    return caption[:1].upper() + caption[1:]


class Captioner:
    """A BLIP captioning model. The weights are downloaded the first time and cached."""

    def __init__(self, model: str = DEFAULT_MODEL):
        self.device = best_device()
        self.processor = BlipProcessor.from_pretrained(model)
        self.model = BlipForConditionalGeneration.from_pretrained(model).to(self.device).eval()

    @torch.inference_mode()
    def describe(self, image: Image.Image) -> str:
        inputs = self.processor(images=image, return_tensors="pt").to(self.device)
        output = self.model.generate(**inputs, max_new_tokens=40)
        return tidy(self.processor.decode(output[0], skip_special_tokens=True))
