"""Small four-legged bodies for tests/test_fourlegs.py and the proof sheets: each returns (mesh, points). Made with lowpoly.from_side_outline."""
import lowpoly as lp


def _body(name, loops, widths, front, hind, x, tail=None, mass=(1.0, 1.0), budget=900):
    fy, fw, fstance = front; hy, hw, hstance = hind
    body = lp.from_side_outline(name, loops, widths, legs=[lp.leg(fy, fw, stance=fstance, x=x, mass=mass[0]), lp.leg(hy, hw, end='hind', stance=hstance, x=x * 1.1, mass=mass[1])], budget=budget, quiet=True)
    return body, {'tail': [(0, y, z) for y, z in tail]} if tail else {}


def dog():
    body = lp.from_side_outline('dog', [((.36, .50), (.34, .40)), (.27, .30, .53), (.08, .31, .52), (-.08, .25, .53), (-.18, .24, .56),
        ((-.25, .62), (-.30, .38)), ((-.30, .70), (-.36, .50)), ((-.40, .69), (-.43, .52)), ((-.50, .62), (-.50, .54))],
        [.06, .17, .14, .20, .20, .13, .12, .12, .05], legs=[lp.leg(-.16, .10, x=.08), lp.leg(.22, .13, end='hind', x=.09)], budget=1200, quiet=True)
    return body, {'tail': [(0, .60, .65), (0, .54, .57), (0, .45, .50), (0, .34, .46)]}


def horse():
    body = lp.from_side_outline('horse',
        [((.76, 1.42), (.74, 1.14)), (.60, 1.00, 1.545), (.30, .94, 1.50), (-.05, .82, 1.50), (-.40, .77, 1.58),
         ((-.55, 1.67), (-.75, 1.04)), ((-.72, 1.95), (-.88, 1.50)), ((-.87, 2.14), (-.90, 1.80)), ((-1.01, 2.10), (-.94, 1.72)),
         ((-1.19, 1.84), (-1.06, 1.65)), ((-1.31, 1.69), (-1.16, 1.52)), ((-1.33, 1.62), (-1.22, 1.51))],
        [.34, .56, .50, .58, .54, .34, .22, .22, .27, .13, .14, .11],
        legs=[lp.leg(-.38, .24, stance='hoof', x=.17, mass=1.14), lp.leg(.52, .33, end='hind', stance='hoof', x=.19, mass=1.06)], budget=1200, quiet=True)
    return body, {'tail': [(0, .99, .50), (0, 1.0, .70), (0, .96, 1.02), (0, .86, 1.28), (0, .74, 1.40)]}


def _plain(name, s, y, z0, z1, w, neck, front, hind, x, **k):
    """A trunk of four loops from y[0] (rump) to y[1] (chest), belly z0, back z1, then the neck and head loops ((y, back z), (y, belly z))."""
    a, b = y
    loops = [(a, z0 + (z1 - z0) * .3, z1 * .99), (a * .55 + b * .45, z0, z1), (a * .15 + b * .85, z0 * .97, z1), (b, z0 + (z1 - z0) * .12, z1 * 1.02)] + neck
    widths = [w * .7, w, w * .95, w * .9] + [w * f for f in (.5, .42, .5, .25)[:len(neck)]]
    return _body(name, loops, widths, front, hind, x, **k)


def bear():
    return _plain('bear', 1, (.60, -.45), .50, 1.10, .62, [((-.62, 1.20), (-.68, .78)), ((-.82, 1.22), (-.86, .86)), ((-1.02, 1.08), (-1.02, .92))],
                  (-.35, .20, 'flat'), (.45, .24, 'flat'), .22)


def giraffe():
    return _plain('giraffe', 1, (.65, -.60), 1.85, 2.70, .70, [((-.85, 3.40), (-1.00, 2.60)), ((-1.10, 4.20), (-1.22, 3.90)), ((-1.40, 4.15), (-1.35, 3.90))],
                  (-.45, .22, 'hoof'), (.48, .28, 'hoof'), .20)


def deer(x=.08):
    return _plain('deer', 1, (.40, -.36), .68, 1.05, .30, [((-.50, 1.25), (-.55, .90)), ((-.60, 1.45), (-.68, 1.25)), ((-.80, 1.34), (-.78, 1.22))],
                  (-.28, .10, 'hoof'), (.30, .14, 'hoof'), x)


def cat():
    return _plain('cat', 1, (.20, -.16), .16, .30, .13, [((-.22, .36), (-.24, .24)), ((-.30, .38), (-.30, .27)), ((-.37, .33), (-.36, .28))],
                  (-.11, .045, 'paw'), (.14, .06, 'paw'), .045, tail=[(.44, .38), (.34, .30), (.20, .27)])


def pig():
    return _plain('pig', 1, (.55, -.40), .32, .80, .45, [((-.55, .82), (-.62, .45)), ((-.72, .76), (-.76, .50)), ((-.90, .66), (-.88, .54))],
                  (-.28, .14, 'hoof'), (.40, .18, 'hoof'), .15)


def dachshund():
    return _plain('dachshund', 1, (.35, -.25), .13, .33, .16, [((-.32, .40), (-.36, .24)), ((-.42, .42), (-.44, .30)), ((-.54, .36), (-.52, .30))],
                  (-.18, .06, 'paw'), (.26, .075, 'paw'), .065)


def elephant():
    return _plain('elephant', 1, (1.10, -.80), 1.10, 2.50, 1.20, [((-1.10, 2.90), (-1.15, 1.80)), ((-1.45, 2.85), (-1.55, 1.90)), ((-1.75, 2.30), (-1.70, 2.00))],
                  (-.60, .45, 'column'), (.80, .48, 'column'), .42)


ALL = (dog, horse, dachshund, giraffe, bear, cat, pig, elephant, deer)
