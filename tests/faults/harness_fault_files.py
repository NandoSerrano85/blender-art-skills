"""Faults of the reader of this folder (`table` in tests/mutations.py). K, RIG and the other folder names need no import here."""
M_PY = ['tests/mutations.py']

FIXES = [
    ('the files in tests/faults/ are part of the table', M_PY,
     "FIXES = table(FIXES, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'faults'), FOLDERS)", "pass", 'test_static', 'a run from a copy finds them'),
    ('fault files are taken in the order of their names', M_PY,
     "for name in sorted(os.listdir(folder)):", "for name in sorted(os.listdir(folder), reverse=True):", 'test_static', 'a run from a copy finds them'),
    ('a fault file reads the short names of the folders without an import', M_PY,
     "init_globals=dict(names)", "init_globals={}", 'test_static', 'a run from a copy finds them'),
    ('a file in tests/faults/ that is not Python is not passed over', M_PY,
     "if not name.endswith('.py'): raise ValueError(f'{where} is not a .py file: its faults would not be read')", "if not name.endswith('.py'): continue", 'test_static', 'cannot be taken whole'),
    ('a fault file that does not load is named', M_PY,
     "except (Exception, SystemExit) as e: raise", "except ImportError as e: raise", 'test_static', 'cannot be taken whole'),
    ('a fault file with an empty FIXES is refused', M_PY,
     "if not isinstance(fixes, list) or not fixes: raise", "if fixes is None: raise", 'test_static', 'cannot be taken whole'),
    ('an entry that is not of the form is refused where it stands', M_PY,
     "if not formed: raise", "if False: raise", 'test_static', 'cannot be taken whole'),
    ('two faults of one name are refused', M_PY,
     "if entry[0] in seen: raise", "if False: raise", 'test_static', 'cannot be taken whole'),
]
