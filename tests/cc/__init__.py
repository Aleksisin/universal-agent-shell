# -*- coding: utf-8 -*-
"""Consistency contour of the shell: fifteen checks over the document layer.

The package is stdlib-only and reads text files; it never imports the project
under test. ``check_consistency.py`` is the entry point, ``main`` runs the
checks in order, ``checks`` holds one function per check, ``base`` holds the
shared ground (root, report, file index, frontmatter).
"""
