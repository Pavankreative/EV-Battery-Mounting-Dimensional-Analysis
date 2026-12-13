"""Check the proposed EV battery tray at its centered, untilted nominal pose.

Run with Python 3.8 or newer: python ws01_nominal_check.py
Uses the Python standard library. Lengths are in mm. All dimensions and
acceptance limits are design assumptions for this independent case study.
"""

from math import hypot, isclose


# Coordinates refer to the cradle origin at the tray plan center, at seat height.
SEATS_XY = ((-160.0, -90.0), (-160.0, 90.0), (160.0, 0.0))
LOCATORS_XY = ((-150.0, -55.0), (150.0, -55.0))
TRAY_LENGTH = 400.0
TRAY_WIDTH = 260.0
RAIL_OPENING = 264.0
PIN_DIAMETER = 10.00
ROUND_HOLE_DIAMETER = 10.20
SLOT_WIDTH = 10.20
SLOT_OVERALL_LENGTH = 14.00  # Includes both semicircular ends.
BOLT_ENVELOPE_DIAMETER = 8.00
BOLT_HOLE_DIAMETER = 9.00
TRAY_PROBE_HEIGHT = 8.00
RAIL_PROBE_HEIGHT = 8.00
STATION_X = (-180.0, 180.0)
TRAY_PROBE_ABS_Y = 126.0
RAIL_PROBE_ABS_Y = 136.0
RAIL_TOP_LAND_WIDTH = 12.0  # Extends outward from each inner rail wall.

GAP_LIMITS = (1.00, 3.00)
FLUSH_LIMITS = (-0.50, 0.50)
MIN_BOLT_MARGIN = 0.20


def signed_double_area(a, b, c):
    """Signed double area of triangle ABC, in square mm."""
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    seat_a, seat_b, seat_c = SEATS_XY
    side_tests = (
        signed_double_area(seat_a, seat_b, (0.0, 0.0)),
        signed_double_area(seat_b, seat_c, (0.0, 0.0)),
        signed_double_area(seat_c, seat_a, (0.0, 0.0)),
    )
    require(min(side_tests) > 0 or max(side_tests) < 0,
            "The assumed center of gravity must project inside the seat triangle.")
    double_area = signed_double_area(seat_a, seat_b, seat_c)
    rear_pin, front_pin = LOCATORS_XY
    dx, dy = front_pin[0] - rear_pin[0], front_pin[1] - rear_pin[1]
    require(dx > 0 and isclose(dy, 0.0, abs_tol=1e-10),
            "The slot must lie along the nominal line joining the locators (+X).")
    require(SLOT_OVERALL_LENGTH >= SLOT_WIDTH, "Invalid round-ended slot.")
    require(max(map(abs, STATION_X)) < TRAY_LENGTH / 2,
            "A measurement station lies outside the tray.")
    require(0 < TRAY_PROBE_ABS_Y < TRAY_WIDTH / 2, "Invalid tray probe position.")
    require(RAIL_OPENING / 2 < RAIL_PROBE_ABS_Y < RAIL_OPENING / 2 + RAIL_TOP_LAND_WIDTH,
            "A rail probe lies outside its top land.")

    round_margin = (ROUND_HOLE_DIAMETER - PIN_DIAMETER) / 2
    slot_margin = (SLOT_WIDTH - PIN_DIAMETER) / 2
    slot_travel = (SLOT_OVERALL_LENGTH - PIN_DIAMETER) / 2
    bolt_margin = (BOLT_HOLE_DIAMETER - BOLT_ENVELOPE_DIAMETER) / 2
    gap = (RAIL_OPENING - TRAY_WIDTH) / 2
    flush = TRAY_PROBE_HEIGHT - RAIL_PROBE_HEIGHT

    # Independent hand references recorded in the WS-01 brief, revision 0.1.
    # The axial slot travel is one-sided, with zero transverse offset.
    results = (
        ("Seat triangle area", abs(double_area) / 2, 28800.0, "mm^2"),
        ("Locator spacing", hypot(dx, dy), 300.0, "mm"),
        ("Round locator radial clearance", round_margin, 0.10, "mm"),
        ("Slot side clearance", slot_margin, 0.10, "mm"),
        ("Slot travel per axial direction", slot_travel, 2.00, "mm"),
        ("Bolt radial margin, each of 3", bolt_margin, 0.50, "mm"),
        ("Bolt margin above project minimum", bolt_margin - MIN_BOLT_MARGIN, 0.30, "mm"),
        ("Side gap, each of 4 stations", gap, 2.00, "mm"),
        ("Flush, each of 4 stations", flush, 0.00, "mm"),
    )
    for label, value, hand_reference, unit in results:
        require(isclose(value, hand_reference, rel_tol=0.0, abs_tol=1e-10),
                f"{label} differs from the revision 0.1 hand reference.")
        print(f"{label:38} {value:9.2f} {unit}")

    require(min(round_margin, slot_margin, slot_travel) > 0, "Nominal locator interference.")
    require(bolt_margin >= MIN_BOLT_MARGIN, "Nominal bolt margin below its limit.")
    require(GAP_LIMITS[0] <= gap <= GAP_LIMITS[1], "Nominal side gap outside its limits.")
    require(FLUSH_LIMITS[0] <= flush <= FLUSH_LIMITS[1], "Nominal flush outside its limits.")
    print("PASS: centered nominal geometry and WS-01 hand references agree.")


if __name__ == "__main__":
    main()
