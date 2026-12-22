# WebSight

A browser extension that describes images for people who use a screen reader. When a page has images without alt text, WebSight writes a short description for each one, and the screen reader reads it out.

Everything runs on your own computer. Images are only sent to a small server on your machine, never to a cloud service.

| Image on the page | Description added |
|---|---|
| A dog on a porch, next to a bicycle | "A dog sitting on a porch with a bicycle" |
| A person, a dog and a horse in a field | "A man and a dog are standing in a field with a horse" |

## Set it up

You need Python 3.11 or newer and Chrome, Edge or another Chromium browser.

**1. Start the server.** The first run downloads the model, which is about 1 GB.

```bash
git clone https://github.com/isri-ram/WebSight.git
cd WebSight
pip install -r requirements.txt
python server/app.py
```

**2. Add the extension.** Open `chrome://extensions`, turn on **Developer mode**, choose **Load unpacked** and select the `extension` folder.

That's it. Open any page and images without alt text are described as they load. The toolbar button shows how many were described, and lets you try again if you started the server late.

## What it describes

WebSight only fills gaps. It leaves an image alone when:

- it already has alt text, even empty alt text, which is how authors mark an image as decorative
- it is labelled or hidden for screen readers in another way
- it is smaller than 48 pixels, because those are usually icons

It also picks up images that appear later, through lazy loading or endless scrolling. Each description it adds is marked with `data-websight="generated"` in the page.

Descriptions come from an AI model and can be wrong. They give the gist of a photo, but do not rely on them for text inside images, charts or anything important.

## How it works

```
web page  →  content_script.js  →  background.js  →  server/app.py  →  BLIP model
             finds images           downloads          runs on             writes the
             without alt text       each image         127.0.0.1:5005      description
```

The model is [BLIP](https://huggingface.co/Salesforce/blip-image-captioning-base) by Salesforce. It takes about a second per image on an ordinary processor, and uses a GPU or Apple Silicon if there is one. For more detailed descriptions, start the server with a larger model:

```bash
python server/app.py --model Salesforce/blip-image-captioning-large
```

## Tests

```bash
pip install -r requirements-dev.txt
playwright install chromium
pytest
```

The tests cover the server and load the real extension in a browser. They use a stand-in for the model, so they do not download it.

## The first version

The original 2023 version used a VGG16 image encoder and a caption decoder trained on Flickr8k. Its trained weights were not published, so it cannot run, but the code is kept in [`legacy/`](legacy/) for reference.
