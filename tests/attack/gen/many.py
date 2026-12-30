"""Writes the modules of a generator beside this file for many seeds at once: many.py NAME FROM TO DIR."""
import importlib, sys

name, first, last, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
made = importlib.import_module(name)
Gen = getattr(made, 'Gen', None) or made.G
for seed in range(first, last):
    with open(f'{out}/{name}-{seed}.wat', 'w') as f:
        f.write(Gen(seed).module())
