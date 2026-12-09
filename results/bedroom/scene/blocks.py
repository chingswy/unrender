"""Surveyed entity placements (x, y, yaw in degrees) and matte IDs."""

PLACEMENT = {
    "envelope": (0, 0, 0), "picture": (0, 0, 0),
    "desk": (.986, .329, 180), "office": (.911, .646, 30),
    "lounge": (2.0234, 1.2639, -66), "rack": (2.386, .516, 137),
    "cabinet": (.179, 1.642, 90), "bed": (.992, 2.688, 90),
}
PASS_IDS = {name: i for i, name in enumerate(
    ("envelope", "picture", "desk", "office", "lounge", "rack", "cabinet", "bed"), 1)}
