"""Snow and wind on a roof sheet that lies on parallel rails, as strips of 1 mm width.

Guide values in the style of EN 1991, no proof of stability for a certain place.
"""
E_STEEL = 210000.0   # N/mm²


def snow_deflection(load, span, thickness):
    """Deflection in mm of a sheet over two equal spans. load in kN/m², span and thickness in mm."""
    q, inertia = load / 1000, thickness ** 3 / 12
    return q * span ** 4 / (185 * E_STEEL * inertia)


def snow_safety(load, span, thickness, yield_strength):
    """Safety against yielding over the middle rail. load in kN/m², span and thickness in mm, yield_strength in N/mm²."""
    stress = load / 1000 * span ** 2 / 8 / (thickness ** 2 / 6)
    return yield_strength / stress


def uplift_per_screw(pressure, factor, area, screws):
    """Force in N on one screw. pressure in kN/m², factor for suction from above and pressure from below together, area in mm²."""
    return pressure / 1000 * factor * area / screws
