"""Validated editable SVG geometry and frame-relative layer motion for shot plans."""
import math
import re

NUMERIC = {"x","y","width","height","rx","cx","cy","r","x1","x2","y1","y2","stroke-width","font-size","opacity"}

def finite(value):
    return type(value) in (float, int) and math.isfinite(value) and abs(value) <= 10000

def drawing(params):
    if not isinstance(params, dict):
        raise ValueError("Drawing needs a viewport and layers.")
    box, layers = params.get("viewBox"), params.get("layers")
    if not isinstance(box, list) or len(box) != 2 or not all(finite(v) and v > 0 for v in box):
        raise ValueError("Drawing viewport needs positive width and height.")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 64:
        raise ValueError("Drawing needs one to 64 layers.")
    for layer in layers:
        shapes = layer.get("shapes") if isinstance(layer, dict) else None
        if not isinstance(shapes, list) or not 1 <= len(shapes) <= 256:
            raise ValueError("Drawing layer needs shapes.")
        for shape in shapes:
            if not isinstance(shape, dict) or shape.get("tag") not in ("rect","line","circle","path","text"):
                raise ValueError("Unsupported drawing primitive.")
            attrs = shape.get("attrs")
            if not isinstance(attrs, dict):
                raise ValueError("Drawing shape needs attributes.")
            for key, value in attrs.items():
                valid = key in NUMERIC and finite(value)
                if key in ("fill","stroke"):
                    valid = isinstance(value,str) and bool(re.fullmatch(r"none|#[a-fA-F0-9]{6}",value))
                if key == "d":
                    valid = isinstance(value,str) and len(value)<=12000 and bool(re.fullmatch(r"[mMzZlLhHvVcCsSqQtTaA0-9., +eE-]+",value))
                if key == "font-family":
                    valid = value in ("TH Space","TH Instrument","TH Barlow","Studio Mono")
                if not valid:
                    raise ValueError(f"Invalid drawing attribute {key}.")
            if "text" in shape and (not isinstance(shape["text"],str) or len(shape["text"])>160):
                raise ValueError("Invalid drawing text.")
        if "motion" in layer:
            m = layer["motion"]
            if (not isinstance(m, dict) or not all(finite(m.get(k)) for k in ("start","end","dx","dy"))
                    or not 0 <= m["start"] < m["end"] <= 1 or type(m.get("fade",False)) is not bool):
                raise ValueError("Drawing motion needs normalized bounds and a translation.")
    return dict(viewBox=box,layers=layers)
