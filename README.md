# Live File Size

A small Blender add-on that shows your `.blend` file size in the status bar, estimated live between saves.

Blender only reports a file's size after you save it. This add-on shows roughly how big the file will be before you do.

## What it shows

The label sits at the bottom right of the status bar.

| State | Example | Meaning |
|---|---|---|
| Saved, no changes | `45.4 MB` | Real size on disk |
| Unsaved changes | `~91.6 MB (saved 45.4 MB)` | Live estimate and last saved size |
| Never saved | `~504 KB (unsaved)` | Estimate only |

A `~` always means the number is an estimate.

## Requirements

Written for Blender 4.2 or newer. The size calculation has been tested on 5.3.1.

## Installation

1. Download `live_file_size.py`.
2. In Blender, open **Edit > Preferences > Add-ons**.
3. Open the arrow menu at the top right and choose **Install from Disk**.
4. Select `live_file_size.py` and make sure **Live File Size** is enabled.

If the status bar is hidden, turn on **Window > Show Status Bar**.

There are no settings.

## How it works

On load and on save, the add-on reads the real file size from disk. Between saves, it estimates how much data has been added or removed and applies that difference to the saved size. Every save resets the estimate to the real size.

It counts meshes, shape keys, multires, curves, hair curves, point clouds, objects, node trees, and packed images, sounds, fonts and volumes. Linked data and unused data-blocks are skipped, because Blender doesn't write them to the file.

For compressed files, it learns the compression ratio from the file itself.

## Accuracy

Estimates compared with real saves in Blender 5.3.1, without compression:

| Change | Estimate | Actual |
|---|---|---|
| Added a 490k-face grid | 47.64 MB | 47.65 MB |
| Added a heavy subdivided mesh | 96.03 MB | 96.03 MB |
| Packed a 1K texture | 99.19 MB | 99.19 MB |
| Added 1,500 instances | 101.44 MB | 101.41 MB |
| Added 300 materials | 108.91 MB | 108.47 MB |
| Deleted the heavy mesh | 57.84 MB | 57.87 MB |

With **Compress** enabled, estimates in the same test were usually within about 10–15%, because compression depends on the content.

## Performance

The add-on checks for changes every 2 seconds. A check took about 50 ms in a scene with 5,000 unique meshes. Slower scenes are checked less often, to keep the cost to about 2% of the time, and checks pause while rendering.

## Limitations

- Changes made in Edit or Sculpt Mode may only appear after you leave the mode.
- Grease Pencil, animation keyframes and packed simulation bakes are not counted until the next save.
- The label may update a moment late while a modal tool is running.

## Author

Nana Beniako ([@roggii](https://github.com/roggii))
