"""Original deterministic foley at 48 kHz."""
from array import array
import math
import random

RATE = 48000
TEXTURES = {
    "drum": "Low rolling motor with vane pulses",
    "beans": "Irregular dry grains hitting a hard surface",
    "grinder": "Coarse regulated friction",
    "pour": "Continuous narrow liquid stream",
    "drop": "Short resonant droplets",
    "paper": "Soft paper friction",
    "tap": "Damped button click",
    "settle": "Muted placement accent",
    "chord": "Quiet two-note mark",
    "seal": "Thread friction and cap release",
    "motion_sweep": "Band-shaped air following a visual sweep",
    "motion_riser": "Short filtered rise into a change of state",
    "room_air": "Quiet room air with low movement",
    "glass_contact": "Small bright glass resonance",
    "metal_contact": "Damped metal contact with a low body",
    "wood_contact": "Short warm wood knock",
    "wood_slide": "Soft wood friction",
    "type_tick": "Dry short typeset tick",
}
LEGACY = {
    "odometer_tick": "synth_odometer_tick", "spring_pop": "synth_spring_pop",
    "verdict_chime": "synth_verdict_chime", "whoosh_pan": "synth_whoosh_pan",
    "xray_scan_hum": "synth_xray_scan",
}


def synthesize(asset, count, seed):
    if asset in LEGACY:
        import sfx_generator as legacy
        source = getattr(legacy, LEGACY[asset])()
        step = legacy.SAMPLE_RATE / RATE
        take = min(count, int(len(source) / step))
        return array("f", (source[int(i * step)] for i in range(take)))
    rng = random.Random(seed)
    bursts = sorted([0.0] + [rng.uniform(.04, .99) for _ in range(14)])
    pos = 0
    low = smooth = 0.0
    samples = array("f")
    tau = math.tau
    for i in range(count):
        t, u = i / RATE, i / count
        white = rng.uniform(-1, 1)
        low += .095 * (white - low)
        smooth += .021 * (white - smooth)
        band = low - smooth
        while pos+1 < len(bursts) and u >= bursts[pos+1]:
            pos += 1
        age = (u-bursts[pos]) * count / RATE
        if asset == "drum":
            value = (.15 * math.sin(tau*85*t) + .38*band) * (.71 + .29*math.sin(tau*5.7*t))
        elif asset == "grinder":
            value = (.21*math.sin(tau*132*t + .32*math.sin(tau*21*t)) + .65*band) * (.68 + .32*math.sin(tau*19*t))
        elif asset == "beans":
            value = (.36*white + .16*math.sin(tau*(745+47*(pos%5))*age)) * math.exp(-age*105)
        elif asset == "pour":
            value = (.78*band + .23*smooth) * (.81 + .10*math.sin(tau*5.4*t) + .09*math.sin(tau*11.9*t))
        elif asset == "drop":
            value = .35*math.sin(tau*(t*610-t*t*95)) * math.exp(-age*91)
        elif asset == "paper":
            value = .87*band * math.sin(math.pi*u)**1.8
        elif asset == "tap":
            value = (.25*band + .34*math.sin(tau*980*t)) * math.exp(-t*84)
        elif asset == "settle":
            value = (.41*math.sin(tau*(185*t-180*t*t)) + .23*band) * math.exp(-t*18)
        elif asset == "chord":
            value = .18*(math.sin(tau*523.25*t) + .53*math.sin(tau*783.99*t)) * math.exp(-t*6)
        elif asset == "motion_sweep":
            value = (.62*band + .16*(white-low)*math.sin(math.pi*u)**2) * math.sin(math.pi*u)**1.4
        elif asset == "motion_riser":
            value = (.39*band + .075*math.sin(tau*(240*t+360*t*u))) * u**1.5
        elif asset == "room_air":
            value = .39*smooth*(.82+.18*math.sin(tau*.67*t))
        elif asset == "glass_contact":
            value = (.16*math.sin(tau*1773*t) + .09*math.sin(tau*2591*t)) * math.exp(-t*32) + .19*band*math.exp(-t*100)
        elif asset == "metal_contact":
            value = .34*math.sin(tau*(188*t-58*t*t))*math.exp(-t*28) + .14*math.sin(tau*917*t)*math.exp(-t*54) + .24*band*math.exp(-t*90)
        elif asset == "wood_contact":
            value = (.35*math.sin(tau*236*t) + .15*math.sin(tau*317*t) + .28*band) * math.exp(-t*54)
        elif asset == "wood_slide":
            value = (.65*band + .13*smooth) * math.sin(math.pi*u)**1.3 * (.75+.25*math.sin(tau*23*t))
        elif asset == "type_tick":
            value = (.17*math.sin(tau*1148*t) + .42*band) * math.exp(-t*145)
        else:
            release = max(0.0, t - .13)
            value = .68*band * math.sin(math.pi*u)**2 + .32*math.sin(tau*560*release) * math.exp(-release*45)
        samples.append(value)
    return samples
