"""Stage released shot frames and rebuild the master edit's timing and spatial tracks."""

import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

FILM = Path(__file__).resolve().parent
REPO = FILM.parents[4]
# Approved editorial inputs live with the code; everything generated goes to the build directory.
EDIT = FILM / "data"
BUILD = Path(os.environ.get("SHOWCASE_BUILD", REPO / "build/bedroom-showcase")).resolve()
DATA = BUILD / "data"
PUBLIC = BUILD / "public"

sys.path.insert(0, str(REPO))
from unrender.film.assets import inter_font, mac_cursor  # noqa: E402

FPS = 30
BPM = 128


def read(path):
    return json.loads(path.read_text())


def records(path):
    data = read(path)
    return data.get("frames", data)


def write(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(value, stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    os.replace(stream.name, path)


def stage(source, name):
    dest = PUBLIC / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not (dest.exists() and dest.samefile(source)):
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            link = Path(temp) / "link"
            try:
                os.link(source, link)
            except OSError:  # Different filesystem: copy instead of linking.
                shutil.copyfile(source, link)
            link.replace(dest)
    return name


def frame(folder, name, n):
    file = f"{n:04d}.png"
    return stage(folder / "rgb" / file, f"shots/{name}/rgb/{file}")


def smooth(value):
    t = np.clip(value, 0, 1)
    return t**3 * (10 + t * (-15 + 6 * t))


def typing(text, first, last, send, section):
    rng = np.random.default_rng(1207 + first)
    steps = [1.4 if c == " " else rng.uniform(0.85, 1.25) for c in text]
    phase = np.r_[0, np.cumsum(steps[:-1])]
    keys = np.rint(first + (last - first) * phase / phase[-1]).astype(int).tolist()
    return dict(text=text, keys=keys, send=send, section=section)


def clock_for(structure_events, finale_events, windows):
    def beat(b):
        return round(b * (60 / BPM) * FPS)

    trim = beat(12) - 135

    def cut_beat(b):
        return beat(b) - (trim if b >= 8 else 0)

    bounds = [0, 12, 28, 36, 44, 50, 64, 88]
    names = ["open", "structure", "materials", "select", "add", "relight", "finale"]
    sections = {
        name: dict(start=cut_beat(a), length=cut_beat(b) - cut_beat(a))
        for name, a, b in zip(names, bounds, bounds[1:])
    }
    sections["finale"]["length"] = finale_events["hold"][1] + 1
    count = sections["structure"]["length"]
    positions = np.linspace(0, structure_events["last"], 3991)
    speed = 0.72 + 1.43 * smooth((positions - 5) / 24)
    speed -= 0.79 * smooth((positions - 218) / 22)
    speed += 0.79 * smooth((positions - 320) / 24)
    duration = np.r_[0, np.cumsum(np.diff(positions) * 0.5 * (1 / speed[1:] + 1 / speed[:-1]))]
    duration *= (count - 1) / duration[-1]
    source = np.interp(np.arange(count), duration, positions)

    def local(n):
        return int(np.argmin(abs(source - n)))

    reveals = {
        k: dict(start=local(v["start"]), end=local(v["end"]), label=v["label"])
        for k, v in structure_events["reveals"].items()
    }
    phases = {k: list(map(local, pair)) for k, pair in structure_events["phases"].items()}
    native = np.arange(170)
    first = native + np.rint(19 * smooth((native - 10) / 45) + 8 * smooth((native - 94) / 61)).astype(int)
    times = dict(
        structure=np.rint(source).astype(int).tolist(),
        add=np.rint(np.linspace(0, 85, sections["add"]["length"])).astype(int).tolist(),
        relight=(np.searchsorted(first, np.arange(sections["relight"]["length"]), side="right") - 1).tolist(),
    )
    end = sections["finale"]["start"] + sections["finale"]["length"]
    cues = dict(
        click=cut_beat(56) - 2,
        lamp=cut_beat(56),
        style=[cut_beat(b) for b in (64, 71, 78)],
        resolve=sections["finale"]["start"] + finale_events["logo_fill"],
    )
    return dict(
        bpm=BPM,
        fps=FPS,
        frames=end,
        opening_trim_frames=trim,
        sections=sections,
        times=times,
        cues=cues,
        structure_reveals=reveals,
        structure_phases=phases,
        prompts=[
            typing("Turn this photo into an editable 3D room", 97, 119, 134, "open"),
            typing("Add a paper floor lamp", 6, 27, round(34 * (sections["add"]["length"] - 1) / 85), "add"),
        ],
        finale_events=finale_events,
        finale_windows=windows,
    )


def structure_track(folder, times, events):
    cameras = records(folder / "camera.json")
    anchors = records(folder / "anchors.json")
    ids = read(folder / "ids.json")
    track = []
    for n in times:
        tags = []
        for key in ("bed", "cabinet", "picture", "rack", "lounge", "office", "desk"):
            age = n - events["reveals"][key]["end"]
            if not 0 <= age < 21:
                continue
            item = anchors[str(n)][key]
            point = np.clip([item["x"], item["y"]], 0.035, 0.965)
            masks = cv2.imread(str(folder / "ids" / f"{n:04}.png"))[:, :, 2]
            h, w = masks.shape
            code = ids[key]["id"]
            yy, xx = np.nonzero(masks >= code if key == "desk" else masks == code)
            small = smooth(n / 34)
            outside = (xx > w * (1 - 0.76 * small + (16 * small + 4) / 1920)) | (
                yy > h * (1 - 0.76 * small + (16 * small + 4) / 1080)
            )
            if outside.any():
                yy, xx = yy[outside], xx[outside]
            if len(xx):
                i = np.argmin((xx + 0.5 - point[0] * w) ** 2 + (yy + 0.5 - point[1] * h) ** 2)
                point = [(xx[i] + 0.5) / w, (yy[i] + 0.5) / h]
            tags.append(
                dict(
                    key=key,
                    label=item["label"],
                    age=age,
                    point=[round(point[0] * 1920, 1), round(point[1] * 1080, 1)],
                )
            )
        track.append(
            dict(src=frame(folder, "structure", n), matrix=cameras[str(n)]["matrix_world"], tags=tags)
        )
    return track


def box(row):
    return dict(
        corners=row["corners_unclipped"],
        size_mm=row["size_mm"],
        **{k: row[k] for k in ("degrees", "mm") if k in row},
    )


def select_track(folder, count):
    events = read(folder / "events.json")
    grips = read(folder / events["grab_points"])["frames"]
    rack = read(EDIT / "rack-grip.json")["frames"]
    obb = read(folder / "obb.json")
    keys = [
        0,
        events["lounge"]["grab"],
        events["lounge"]["release"],
        events["rack"]["grab"],
        events["rack"]["release"],
        events["frames"] - 1,
    ]
    rows = []
    for i in range(count):
        n = round(float(np.interp(i, [0, 8, 47, 68, 96, count - 1], keys)))
        key = "lounge" if i < 60 else "rack"
        points = dict(lounge=grips[str(n)]["lounge"], rack=rack[str(n)])
        rows.append(
            dict(
                source=n,
                src=frame(folder, "select", n),
                key=key,
                box=box(obb["frames"][str(n)][key]),
                points=points,
            )
        )
    cues = {
        k: {
            name: next(i for i, r in enumerate(rows) if r["source"] >= events[k][name])
            for name in ("grab", "release")
        }
        for k in ("lounge", "rack")
    }
    return rows, cues, obb["edges"]


def relight_track(folder):
    anchors = records(folder / "anchors.json")
    lamp = read(folder / "ids.json")["lamp"]["id"]
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    rows = []
    for n in range(len(anchors)):
        target = anchors[str(n)]["lamp"]
        row = dict(src=frame(folder, "relight", n), target=[target["x"] * 1920, target["y"] * 1080])
        if 39 <= n <= 80:
            mask = cv2.imread(str(folder / "ids" / f"{n:04}.png"))[:, :, 2] == lamp
            yy, xx = np.nonzero(mask)
            k = np.argmin((xx + 0.5 - row["target"][0]) ** 2 + (yy + 0.5 - row["target"][1]) ** 2)
            row["target"] = [xx[k] + 0.5, yy[k] + 0.5]
            if 63 <= n <= 77:
                x, y = max(0, int(xx.min()) - 4), max(0, int(yy.min()) - 4)
                crop = mask[y : yy.max() + 5, x : xx.max() + 5].astype("uint8")
                edge = cv2.morphologyEx(crop, cv2.MORPH_GRADIENT, kernel)
                rgba = np.empty((*crop.shape, 4), np.uint8)
                rgba[:, :, :3] = (20, 91, 255)
                rgba[:, :, 3] = cv2.GaussianBlur(edge * 255, (3, 3), 0.58)
                name = f"shots/relight/outline-{n:04}.png"
                if not cv2.imwrite(str(PUBLIC / name), rgba):
                    raise OSError(name)
                row.update(outline=name, offset=[x, y])
        rows.append(row)
    return rows


def finale_track(folder, clock, daylight):
    events, windows = clock["finale_events"], clock["finale_windows"]
    names = ["watercolour", "painted", "golden"]
    rows = []
    for n in range(events["hold"][1] + 1):

        def plate(style):
            name = f"styles/{style}/post/{n:04}.png"
            return stage(folder / name, "shots/finale/" + name)

        i = max(j for j, name in enumerate(names) if windows[name][0] <= n)
        front = back = plate(names[i])
        amount = 1.0
        if n < 16:
            back, amount = daylight, smooth(n / 16)
        elif i and n <= windows[names[i - 1]][1]:
            start, end = windows[names[i]][0], windows[names[i - 1]][1]
            back, amount = plate(names[i - 1]), smooth((n - start) / (end - start))
        rows.append(
            dict(
                front=front, back=back, amount=amount, ui=1 - smooth((n - events["cover_open"][0] + 20) / 15)
            )
        )
    return rows


def prepare(root, photo_source):
    # A new render can provide a single shots directory. The published footage
    # collection groups the same seven sets by their production release.
    groups = {
        "build": "",
        "structure": "v2",
        "addlamp": "v2",
        "assemble": "v3",
        "select": "v3",
        "relight": "v3",
        "finale": "v3",
    }
    folders = {}
    for shot, group in groups.items():
        folder = root / group / "shots" / shot if (root / "v3/shots").is_dir() else root / "shots" / shot
        if not (folder / "DONE").is_file():
            raise FileNotFoundError(f"Missing released shot {shot} under {root}")
        folders[shot] = folder
    structure = read(folders["structure"] / "events.json")
    finale = folders["finale"]
    clock = clock_for(structure, read(finale / "events.json"), read(finale / "windows.json"))
    assembly = read(folders["assemble"] / "events.json")
    assert assembly["fps"] == FPS and assembly["hold"][0] <= assembly["shutter"] <= assembly["hold"][1]
    stage(inter_font(), "brand/InterVariable.woff2")
    for pose in ("closed", "open"):
        stage(mac_cursor(f"{pose}hand"), f"cursors/{pose}.png")
    photo = "original-photo.png"
    with Image.open(photo_source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        w, h = image.size
        crop = (h - w * 9 / 16) / 2
        image.resize((1920, 1080), Image.Resampling.LANCZOS, box=(0, crop, w, h - crop)).save(PUBLIC / photo)
    passes = [
        stage(folders["build"] / f"{name}.png", f"passes/{name}.png")
        for name in ("clay", "base", "light", "gloss", "dirt", "photo")
    ]
    select, gestures, edges = select_track(folders["select"], clock["sections"]["select"]["length"])
    lamp = folders["addlamp"]
    boxes = read(lamp / "obb.json")["frames"]
    add = []
    for f in clock["times"]["add"]:
        n = round(float(np.interp(f, [0, 34, 37, 70, 85], [0, 0, 14, 84, 99])))
        add.append(dict(src=frame(lamp, "addlamp", n), box=box(boxes[str(n)]["lamp"])))
    cut = dict(
        photo=photo,
        passes=passes,
        edges=edges,
        add=add,
        structure=structure_track(folders["structure"], clock["times"]["structure"], structure),
    )
    lights = relight_track(folders["relight"])
    plan = dict(
        shift=assembly["shutter"] - 78,
        shutter=assembly["shutter"],
        gestures=gestures,
        assembly=[frame(folders["assemble"], "assemble", n) for n in range(assembly["frames"])],
        select=select,
        relight=lights,
        finale=finale_track(finale, clock, lights[-1]["src"]),
    )
    DATA.mkdir(parents=True, exist_ok=True)
    for name, value in (("cut", cut), ("conform", plan), ("clock", clock), ("assembly-events", assembly)):
        write(DATA / f"{name}.json", value)
    print(f"Staged {clock['frames'] + plan['shift']} film frames from {len(folders)} released sets.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input-root",
        type=Path,
        default=os.environ.get("SHOWCASE_INPUT_ROOT", BUILD / "inputs"),
        help="Released footage collection (default SHOWCASE_INPUT_ROOT or inputs/ in the build directory)",
    )
    parser.add_argument(
        "--photo",
        type=Path,
        default=REPO / "examples/IMG_3282.JPG",
        help="Source photograph for the registered 16:9 crop",
    )
    args = parser.parse_args()
    prepare(args.input_root.resolve(), args.photo)
