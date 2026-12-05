"""Separate display conversion and optional SDR finishing for footage."""

TONE_MAPS = ("legacy", "soft")
COLOR_GRADES = ("none", "neutral")


def color_pipeline(transfer, tone_map="legacy", grade="none"):
    if tone_map not in TONE_MAPS or grade not in COLOR_GRADES:
        raise ValueError("Choose a supported talking-head tone map and SDR grade.")
    filters = []
    report = dict(toneMapping="none", colorGrade=grade)
    if transfer in ("arib-std-b67", "smpte2084"):
        nits = 400 if transfer == "arib-std-b67" else 100
        curve = "hable"
        if transfer == "arib-std-b67" and tone_map == "soft":
            nits, curve = 650, "mobius:param=0.24"
        peak = ":peak=4" if curve.startswith("mobius") else ""
        filters += [f"zscale=t=linear:npl={nits}", "format=gbrpf32le", "zscale=p=bt709",
                    f"tonemap={curve}:desat=2{peak}", "zscale=t=bt709:m=bt709:r=limited",
                    "format=yuv420p"]
        report.update(toneMapping="zscale", toneMapReferenceNits=nits, toneMapCurve=curve.split(":")[0])
    if grade == "neutral":
        filters += ["eq=contrast=0.985:gamma=1.035:saturation=0.94",
                    "colorbalance=rm=-0.008:bm=0.01:pl=1", "format=yuv420p"]
    return filters, report
