"""Harness profiles — every harness-specific fact behind one module.

A profile owns its in-image config paths, its repo-side generated config
files, its config emission format, and its policy verification. Swapping or
adding a harness means adding a module here; nothing above this package
changes.
"""
