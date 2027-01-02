"""Faults of the figure's stance and hair (issue 181)."""
F_FIG = ['skills/blender-character-modeling/scripts/figure.py']
F_CHECK = ['skills/blender-character-modeling/scripts/figure_check.py']

FIXES = [
    ('the chest stands before the thigh', F_CHECK, "if not low_ <= lead <= high_:", "if False:", 'test_character', 'legs in front of the trunk'),
    ('hair that ends in a flat lid is said', F_CHECK, "if rise < HAIR_RISE:", "if rise < 0:", 'test_character', 'flat box'),
    ('hair with corners is said', F_CHECK, "if out['narrows'] > HAIR_NARROWS:", "if out['narrows'] > 9:", 'test_character', 'flat box'),
    ('check() looks at the outline of the hair', F_CHECK, "if len(heads) == 1 and locks: notes +=", "if False: notes +=", 'test_character', 'flat box'),
    ('the crown of the hair rises', F_FIG, "D = _Dome(head, lift, lift * (.80 + .80 * wild))", "D = _Dome(head, lift, 0.0)", 'test_character', 'flat box'),
    ('the default fringe ends at the brows', F_FIG,
     "a = at * 50 + jit(2.5); z1 = fringe_z + up", "a = at * 50 + jit(2.5); z1 = fringe_z + .08 + up", 'test_character', 'points of the fringe'),
    ('the fringe comes down over eyes drawn narrow', F_FIG,
     "if not getattr(head, '_cut', None): fringe_z = min(", "if False: fringe_z = min(", 'test_character', 'points of the fringe'),
    ('the upper layer of the back lies clear of the lower', F_FIG,
     "width * 1.62 * big, (-.045, .034, .036), .036,", "width * 1.62 * big, (-.045, -.010, -.012), .036,", 'test_character', 'clear of the lower'),
    ('the roots of the upper locks lie in the cap', F_FIG,
     "width * 1.62 * big, (-.045, .034, .036), .036,", "width * 1.62 * big, (.012, .034, .036), .036,", 'test_character', 'turns no corner'),
    ('the hair is lit from a shell round it', F_FIG, "seed=2, wild=.5, calm=.4):", "seed=2, wild=.5, calm=0):", 'test_character', 'shell round the whole'),
    ('the cap does not hang down past the ears', F_FIG, "(.14 * min(1, max(0, abs(a) - 2.25) / .6))", "(.30 * min(1, max(0, abs(a) - 1.75)))", 'test_character', 'cap ends behind'),
    ('the fringe says it is the front and does not swing', F_FIG, "group = 'front' if kind == 'fringe' else", "group =", 'test_character', 'says its group'),
    ('short hair does not swing', F_FIG, "< head.at.z + (.25 if group == 'ears' else .05) * S", "< head.at.z + 9 * S", 'test_character', 'says its group'),
    ('no shelf where the trunk meets the thighs', F_FIG, "        _one_line(b.mesh, J, H,", "        0 and _one_line(b.mesh, J, H,", 'test_character', 'front comes forward in one line'),
    ('the ledge at the crotch is evened out', F_FIG, "24 if even else 0", "0", 'test_character', 'front comes forward in one line'),
    ('the knee stands before the line from hip to ankle', F_FIG, "mix(-.0035, .007)", "mix(.012, .007)", 'test_character', 'weight stands between'),
    ('the weight stands over the feet', F_FIG, "mix(.0125, .027)", "mix(-.030, .027)", 'test_character', 'weight stands between'),
    ('the head stands over the trunk', F_FIG, "b.head_at = chin\n", "b.head_at = chin + Vector((0, .05, 0))\n", 'test_character', 'weight stands between'),
]
