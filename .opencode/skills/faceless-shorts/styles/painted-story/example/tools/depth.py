"""Measure how near or far everything in each picture is, so the camera can move through it (src/core/depth.js).

  python depth.py <folder with pictures>      writes NAME_depth.jpg next to every NAME.jpg (white = near)

Depth Anything V2 Small (Apache-2.0) on the processor, about a second a picture. The 99 MB model is fetched once.
Without a depth file a picture is simply panned, so a failure here never costs a video.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"
SHA = "afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c"
MODEL = Path.home() / ".faceless-shorts" / "depth" / "depth-anything-v2-small.onnx"


def model() -> str:
    if not MODEL.exists():
        MODEL.parent.mkdir(parents=True, exist_ok=True)
        part = MODEL.with_suffix(".part")
        urllib.request.urlretrieve(URL, part)
        if hashlib.sha256(part.read_bytes()).hexdigest() != SHA:
            part.unlink()
            raise SystemExit("the depth model did not download correctly")
        part.replace(MODEL)
    return str(MODEL)


def main() -> None:
    import numpy as np
    import onnxruntime
    from PIL import Image, ImageFilter

    folder = Path(sys.argv[1])
    todo = [p for p in sorted(folder.glob("*.jpg")) if not p.stem.endswith("_depth") and p.stem != "hero"]
    net = onnxruntime.InferenceSession(model(), providers=["CPUExecutionProvider"])
    for path in todo:
        im = Image.open(path).convert("RGB")
        x = (np.asarray(im.resize((294, 518), Image.BICUBIC), np.float32) / 255 - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
        d = net.run(None, {net.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})[0][0]
        lo, hi = np.percentile(d, 1), np.percentile(d, 99)
        d = Image.fromarray((np.clip((d - lo) / (hi - lo + 1e-6), 0, 1) * 255).astype(np.uint8))
        # Widen near things a little: the edge then moves with the subject and hair is not squashed.
        d.filter(ImageFilter.MaxFilter(13)).resize((376, 664), Image.BICUBIC).filter(ImageFilter.GaussianBlur(3.5)).save(
            path.with_name(path.stem + "_depth.jpg"), quality=90)
    print(f"depth for {len(todo)} pictures")


if __name__ == "__main__":
    main()
