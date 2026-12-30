"""Hype's moves. Each one sets a few body values from t (seconds since it began).

Add a move: write a function, list it in ANIMS with its length (None = until something else happens).
Body values ease from one move to the next, so every change is smooth.
"""
from math import sin

REST = dict(head=0.0, hx=0.0, hy=0.0, ears=0.0, wing=0.0, paw=0.0, jaw=0.0, lid=0.0, lift=0.0, squash=0.0,
            lean=0.0, wag=5.0, wagspeed=1.6, pupil=5.2, lx=0.0, ly=0.0, turn=0.0)
up = lambda x: max(0.0, min(1.0, x))          # clamp to 0..1
bump = lambda t, a, b: up((t - a) * 4) * up((b - t) * 4)  # rises after a, falls before b


# ---------------------------------------------------------------- while working for you
def idle(t, p): p.update(head=sin(t * .8) * 2)
def listening(t, p): p.update(head=7 + sin(t * 1.5) * 4, ears=24, pupil=6.8, wagspeed=5, prop="waves")
def thinking(t, p): p.update(head=9, lx=-2 + sin(t * 2) * 2, ly=-4, watch=0, prop="dots")
def talking(t, p): p.update(head=sin(t * 3) * 3, ears=8, jaw=2.5 + 5 * abs(sin(t * 11)), pupil=6, wagspeed=5)
def reading(t, p): p.update(head=-13, hy=3, lx=-1 + sin(t * 5) * 3, ly=4, watch=0, paw=34, prop="book")
def looking(t, p): p.update(head=-6 + sin(t * 2) * 5, paw=52 + sin(t * 2) * 7, pupil=7, lx=-3, watch=0, prop="lens")
def typing(t, p): p.update(head=-11, hy=2, ly=4, lx=-2, watch=0, paw=15 + abs(sin(t * 15)) * 17, wing=2, prop="keys")
def poking(t, p): p.update(head=-3, paw=38 + 30 * up(sin(t * 8) * 2), lean=-3 * up(sin(t * 8)), lx=-3, watch=0,
                           prop="button")
def scrolling(t, p): p.update(head=sin(t * 4) * 6, paw=42 + sin(t * 4) * 24, ly=sin(t * 4) * 4, watch=0, prop="page")
def flying(t, p): p.update(lift=14 + sin(t * 7) * 4, wing=-28 + sin(t * 17) * 34, ears=-12, paw=-12, lean=-6, wag=8)
flying_by, poked = lambda t, p: flying(t, p), lambda t, p: poking(t, p)  # the short versions
def waiting(t, p): p.update(head=-2, wagspeed=3, paw=up(sin(t * 6) * 3) * 12, lx=sin(t) * 3, watch=0, prop="hourglass")
def asking(t, p): p.update(head=10, ears=20, paw=66 + sin(t * 6) * 9, pupil=7.2, prop="question")
def success(t, p): p.update(lift=abs(sin(t * 6.5)) * 11 * up(1.9 - t), wing=-20 + sin(t * 18) * 26, ears=18, jaw=6,
                            happy=1, lid=1, wagspeed=9, prop="sparkles")
def oops(t, p): p.update(head=-10, hy=4, ears=-32, pupil=3.2, wag=1, prop="smoke")
def startled(t, p): p.update(lift=16 * up(1 - t * 3), ears=34, wing=-30 * up(1.2 - t), pupil=2.8, head=6, prop="alert")
def greeting(t, p): p.update(head=6 + sin(t * 6) * 4, paw=92 + sin(t * 11) * 20, ears=15, jaw=4, happy=1, lid=1, wagspeed=8)


# ---------------------------------------------------------------- on its own
def yawn(t, p): p.update(head=16 * bump(t, .1, 1.9), jaw=17 * bump(t, .3, 1.8), lid=bump(t, .2, 2), ears=-18 * bump(t, 0, 2))
def stretch(t, p): p.update(wing=-62 * bump(t, .1, 2), lean=7 * bump(t, .1, 1.8), head=8, lid=bump(t, .4, 1.7), paw=24 * bump(t, .1, 2))
def scratch(t, p): p.update(head=-14 + sin(t * 24) * 3, hy=5, paw=118 + sin(t * 24) * 13, lid=1, happy=1, ears=-10)
def look_round(t, p): p.update(turn=float(.7 < t < 1.9), head=4, ears=14, lx=-3, watch=0)
def sniff(t, p): p.update(head=-15 + abs(sin(t * 9)) * 5, hx=-4, hy=5, ly=3, watch=0, ears=9)
def fire(t, p): p.update(head=12 * bump(t, 0, .6) - 2, hx=-4 * bump(t, .6, 1.9), jaw=15 * bump(t, .5, 2),
                         lid=.4, ears=-22, prop="fire" if .7 < t < 1.9 else "")
def hiccup(t, p): p.update(lift=9 * abs(sin(t * 5)) * float(t % 1.2 < .6), jaw=8 * bump(t % 1.2, 0, .5),
                           ears=20, prop="puff" if t % 1.2 < .7 else "")
def fish(t, p): p.update(head=-14 * bump(t, .2, 1.1) + 14 * bump(t, 1.2, 1.9), hy=9 * bump(t, .2, 1.1),
                         jaw=15 * bump(t, .3, 1.2) + (5 * abs(sin(t * 9)) if t > 1.7 else 0),
                         lid=up(t - 1.6), happy=1, prop="fish" if t < 1.05 else "")
def butterfly(t, p): p.update(head=8 + sin(t * 2) * 10, lx=sin(t * 1.4) * 3 - 1, ly=-3 + sin(t * 2) * 2, watch=0,
                              ears=14, pupil=7, paw=60 * bump(t, 1.6, 2.4), prop="butterfly")
def dance(t, p): p.update(squash=sin(t * 9) * 4, lean=sin(t * 4.5) * 8, head=sin(t * 9) * 9, wing=-14 + sin(t * 9) * 16,
                          paw=26 + sin(t * 9) * 22, ears=12, lid=1, happy=1, wagspeed=9, prop="notes")
def sneeze(t, p): p.update(head=18 * bump(t, 0, .8) - 20 * bump(t, .85, 1.3), jaw=9 * bump(t, .1, 1.3), lid=bump(t, .3, 1.4),
                           ears=-20, prop="puff" if .9 < t < 1.6 else "")
def shiver(t, p): p.update(lean=sin(t * 34) * 2.2, wing=sin(t * 30) * 6, ears=sin(t * 32) * 12, lid=1, happy=1)
def tail_watch(t, p): p.update(turn=1.0, head=-7, ly=4, lx=-3, watch=0, wag=12, wagspeed=6, pupil=7)
def sleepy(t, p): p.update(head=-10 + sin(t * 1.3) * 6, hy=4, lid=float(sin(t * 1.3) < .3) * .5 + .3, ears=-20, wag=1)
def sleep(t, p): p.update(head=-20 + sin(t * 1.4) * 2, hy=13 + sin(t * 1.4) * 1.6, lid=1, ears=-34, wag=1, wagspeed=.7,
                          squash=2 + sin(t * 1.4) * 1.5, prop="zzz")


# ---------------------------------------------------------------- when you touch it
def petted(t, p): p.update(head=9 + sin(t * 4) * 5, ears=-26, lid=1, happy=1, wagspeed=8, lean=sin(t * 4) * 2, prop="hearts")
def carried(t, p): p.update(lift=8, wing=-26 + sin(t * 20) * 30, paw=-18 + sin(t * 8) * 16, ears=26, pupil=7.4, lean=sin(t * 5) * 6)
def landed(t, p): p.update(squash=11 * up(1 - t * 3), ears=-14 * up(1 - t * 2), wing=-24 * up(1 - t * 2))


ANIMS = {"flying_by": (1.4, flying_by), "poked": (1.2, poked)} | {f.__name__: (secs, f) for secs, f in [
    (None, idle), (None, listening), (None, thinking), (None, talking), (None, reading), (None, looking),
    (None, typing), (None, poking), (None, scrolling), (None, flying), (None, waiting), (None, asking),
    (2.0, success), (4.0, oops), (1.4, startled), (2.0, greeting),
    (2.2, yawn), (2.2, stretch), (1.8, scratch), (2.6, look_round), (2.0, sniff), (2.2, fire), (2.4, hiccup),
    (3.2, fish), (3.6, butterfly), (4.0, dance), (1.8, sneeze), (.9, shiver), (3.0, tail_watch),
    (6.0, sleepy), (None, sleep), (1.6, petted), (None, carried), (.6, landed)]}
FIDGETS = ["yawn", "stretch", "scratch", "look_round", "sniff", "fire", "hiccup", "fish", "butterfly", "dance",
           "sneeze", "shiver", "tail_watch"]


def pose_at(name, t):
    p = dict(REST, prop="", happy=0, watch=1)
    ANIMS[name][1](t, p)
    return p


def ease(old, new, k):
    """Move body values part of the way; props and faces switch at once."""
    return {n: old[n] + (v - old[n]) * k if n in REST and n != "turn" and n in old else v for n, v in new.items()}
