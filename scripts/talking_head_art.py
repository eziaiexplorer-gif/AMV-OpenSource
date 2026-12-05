"""Editable native artwork for supported spoken actions."""

import re


PALETTES = {
    "editorial": ("#eee9de", "#182e29", "#a5ceb3", "#537e6d"),
    "explainer": ("#15192b", "#f9ece9", "#ffac91", "#5b547b"),
}


def spoken_visual(text, recent=""):
    """Recognize an action and its object. Leave ungrounded examples to an editor."""
    if re.search(r"\b(?:jangan|tanpa|tidak perlu|never|without|tidak (?:akan )?(?:menulis|memotong|membantu))\b", text, re.I):
        return None
    if re.search(r"\b(?:nge[ -]?cut|memotong|potong|trim|splice|cutting)\b", text, re.I) and re.search(
            r"\b(?:klip|clip|video|adegan|satu per satu|one by one)\b", text, re.I):
        return "clip-sequence", ["Potong klip", "Satu per satu"]
    if re.search(r"\b(?:AI agent|agen AI)\b", text, re.I) and re.search(r"\b(?:bantu\w*|dibantu|helps?)\b", text, re.I):
        return "assisted-process", ["Perintah", "Potong klip" if "clip-sequence" == (
            spoken_visual(recent) or ("", []))[0] else "Langkah edit"]
    if re.search(r"\b(?:tulis\w*|nulis\w*|menulis\w*|write)\b", text, re.I) and re.search(
            r"\b(?:perintah|instruksi|prompt|instruction)\b", recent + " " + text, re.I):
        output = re.search(r"\b(?:kode|code)(?:\s+React\b)?", text, re.I)
        if output:
            return "instruction-result", ["Perintah", output.group(0).capitalize().replace("react", "React")]
    return None


def rect(x, y, w, h, color, radius=0):
    return dict(tag="rect", attrs=dict(x=x,y=y,width=w,height=h,rx=radius,fill=color))


def line(x1, y1, x2, y2, ink, width=2):
    return dict(tag="line", attrs=dict(x1=x1,y1=y1,x2=x2,y2=y2,stroke=ink,**{"stroke-width":width}))


def label(x, y, text, size, ink, font="TH Space"):
    return dict(tag="text", attrs=dict(x=x, y=y, fill=ink, **{"font-size":size, "font-family":font}), text=text)


def path(d, ink):
    return dict(tag="path", attrs=dict(d=d,fill=ink))


def layer(shapes, start=0, end=.15, dx=0, dy=0):
    return dict(shapes=shapes, motion=dict(start=start,end=end,dx=dx,dy=dy,fade=True))


def native_asset(identifier, size, layers):
    return dict(id=identifier, kind="native", template_id="drawing", params=dict(viewBox=size, layers=layers),
                provenance="Native SVG illustration generated from the spoken operation.",
                rights="Original production artwork, MIT with repository notice.")


def sequence_art(identifier, width, height, labels, look):
    paper, ink, accent, rule = PALETTES[look]
    mid = height * .48
    opening = [rect(0,0,width,height,paper),line(width*.11,mid-93,width*.89,mid-93,rule,3),
               rect(width*.10,mid,width*.8,218,ink,24),rect(width*.135,mid+30,width*.73,103,rule,12),
               line(width*.14,mid+160,width*.86,mid+160,accent)]
    header_y = mid - 275
    layers = [dict(shapes=opening),
              layer([label(width*.11,header_y,labels[0],min(152,width*.145),ink,"TH Barlow"),
                     label(width*.11,header_y+107,labels[1],min(96,width*.094),rule)], .03,.25,dy=-18)]
    body_x, clip_w = width*.145, width*.235
    for i in range(3):
        x = body_x+i*(clip_w+width*.006)
        beat = .16+i*.19
        layers.append(layer([rect(x,mid+35,clip_w-12,84,accent,8),
                             line(x+19,mid+84,x+clip_w-34,mid+84,rule,3),
                             line(x+clip_w-8,mid+20,x+clip_w-8,mid+136,paper,3)],beat,beat+.19,dy=7))
    cursor = [line(body_x,mid+6,body_x,mid+181,paper,4),rect(body_x-7,mid+7,14,16,paper,3)]
    layers.append(layer(cursor,.08,.86,dx=width*.70))
    return native_asset(identifier, [width, height], layers)


def process_art(identifier, labels, kind, look):
    if look == "editorial":
        paper, ink, accent, rule = "#192e2a", "#f4eedf", "#c0e6ce", "#577c6a"
    else:
        paper, ink, accent, rule = PALETTES["explainer"]
    width, height = 480, 190
    frame = [rect(2,3,475,181,paper,17),line(18,83,455,83,rule)]
    heading = [label(22,49,labels[0],39,ink,"TH Barlow"),label(282,49,labels[1],39,accent,"TH Barlow")]
    left = [rect(22,97,160,61,rule,7),line(44,119,138,119,ink,3),line(44,135,155,135,ink,3)]
    connector = [line(192,128,269,128,rule,3),path("M257 120 L273 128 L257 136 Z",accent)]
    signal = [rect(196,125,12,6,accent,3)]
    if kind == "instruction-result":
        result = [rect(283,96,173,65,rule,8),path("M306 118 L294 129 L306 141 L310 137 L300 129 L310 122 Z", accent),
                  path("M424 118 L436 129 L424 141 L420 137 L430 129 L420 122 Z", accent),
                  line(326,120,407,120,ink,3),line(327,138,392,138,ink,3)]
    else:
        result = [rect(283,101,173,57,rule,8),rect(294,115,146,24,accent,4),
                  rect(341,112,9,30,paper,0),line(346,102,346,152,ink,3)]
    layers = [layer(frame,0,.16),layer(heading,.03,.27,dy=-5),layer(left,.07,.29,dy=-3),
              layer(connector,.14,.33),layer(signal,.31,.64,dx=65),layer(result,.48,.73,dx=-9)]
    return native_asset(identifier, [width,height], layers)
