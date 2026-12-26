"""Supported NetBox minor lines and the tags exercised by the boot tests.

Keep this table in sync with the compatibility matrix in ``README.md``. The
``test_readme_compatibility_matrix_matches_boot_matrix`` test enforces that
both sources agree.
"""

SUPPORTED_NETBOX_MINORS = {
    "4.1": "v4.1.11",
    "4.2": "v4.2.9",
    "4.3": "v4.3.7",
    "4.4": "v4.4.10",
    "4.5": "v4.5.10",
    "4.6": "v4.6.10",
    "4.7": "v4.7.8",
}

# NetBox 4.1-4.4 expose a module-level MENUS tuple; 4.5+ expose get_menus().
STATIC_MENUS_LAST_MINOR = "4.4"
