"""Sector-based level data with automatic wall generation."""
import math


class Sector:
    """A map sector with floor/ceiling properties."""
    def __init__(self, floor_h, ceil_h, light, floor_color, ceil_color):
        self.floor_h = floor_h
        self.ceil_h = ceil_h
        self.light = light          # 0-255
        self.floor_color = floor_color
        self.ceil_color = ceil_color


class Wall:
    """A wall segment between two points."""
    def __init__(self, x1, y1, x2, y2, front_sector, back_sector=-1,
                 texture='brick', upper_tex='stone', lower_tex='stone'):
        self.x1, self.y1 = float(x1), float(y1)
        self.x2, self.y2 = float(x2), float(y2)
        self.front_sector = front_sector
        self.back_sector = back_sector
        self.texture = texture
        self.upper_tex = upper_tex
        self.lower_tex = lower_tex
        dx = self.x2 - self.x1
        dy = self.y2 - self.y1
        self.length = math.sqrt(dx * dx + dy * dy)
        self.nx = -dy / self.length if self.length > 0 else 0
        self.ny = dx / self.length if self.length > 0 else 0


class Thing:
    """An entity spawn point."""
    def __init__(self, x, y, kind, angle=0):
        self.x, self.y = float(x), float(y)
        self.kind = kind
        self.angle = angle


def _overlap(a1, a2, b1, b2):
    """Return the overlapping range of [a1,a2] and [b1,b2], or None."""
    lo = max(min(a1, a2), min(b1, b2))
    hi = min(max(a1, a2), max(b1, b2))
    if hi - lo > 1:
        return (lo, hi)
    return None


def create_level():
    """Build and return (sectors, walls, things) for the demo level."""
    # Sector definitions: (x1, y1, x2, y2, floor_h, ceil_h, light, floor_col, ceil_col, wall_tex)
    sector_defs = [
        # 0: Starting Room - well lit
        (100, 100, 500, 500, 0, 220, 210,
         (70, 68, 78), (45, 43, 53), 'brick'),
        # 1: Corridor
        (500, 200, 850, 400, 0, 150, 140,
         (60, 58, 65), (40, 38, 48), 'metal'),
        # 2: Main Hall - tall ceiling
        (850, 50, 1450, 650, 0, 320, 230,
         (80, 78, 88), (35, 33, 55), 'stone'),
        # 3: Outdoor Area
        (1450, 50, 1850, 650, 0, 500, 255,
         (85, 100, 75), (25, 25, 55), 'brick'),
        # 4: Dark Corridor South
        (100, 500, 500, 800, 0, 130, 70,
         (50, 48, 48), (30, 28, 28), 'tech'),
        # 5: Equipment Room - stepped up
        (500, 500, 850, 800, 32, 200, 170,
         (65, 63, 70), (42, 40, 50), 'metal'),
        # 6: Storage - higher floor
        (850, 650, 1250, 950, 64, 220, 190,
         (72, 70, 78), (48, 46, 54), 'wood'),
    ]

    sectors = []
    rects = []
    tex_map = []
    for sd in sector_defs:
        x1, y1, x2, y2, fh, ch, lt, fc, cc, tx = sd
        sectors.append(Sector(fh, ch, lt, fc, cc))
        rects.append((x1, y1, x2, y2))
        tex_map.append(tx)

    # Find portal connections between sectors
    portals = {}  # (si, sj, axis, coord) -> (lo, hi)
    n = len(sectors)
    for i in range(n):
        ix1, iy1, ix2, iy2 = rects[i]
        for j in range(i + 1, n):
            jx1, jy1, jx2, jy2 = rects[j]
            # Check right edge of i == left edge of j (vertical shared edge)
            if abs(ix2 - jx1) < 1:
                ov = _overlap(iy1, iy2, jy1, jy2)
                if ov:
                    portals[(i, j, 'v', ix2)] = ov
            # Check left edge of i == right edge of j
            if abs(ix1 - jx2) < 1:
                ov = _overlap(iy1, iy2, jy1, jy2)
                if ov:
                    portals[(j, i, 'v', ix1)] = ov
            # Check bottom edge of i == top edge of j (horizontal shared edge)
            if abs(iy2 - jy1) < 1:
                ov = _overlap(ix1, ix2, jx1, jx2)
                if ov:
                    portals[(i, j, 'h', iy2)] = ov
            # Check top edge of i == bottom edge of j
            if abs(iy1 - jy2) < 1:
                ov = _overlap(ix1, ix2, jx1, jx2)
                if ov:
                    portals[(j, i, 'h', iy1)] = ov

    # Generate walls for each sector
    walls = []
    for si in range(n):
        x1, y1, x2, y2 = rects[si]
        tex = tex_map[si]
        edges = [
            ('h', y1, x1, x2, -1),   # top edge (normal points up / inward)
            ('v', x2, y1, y2, -1),    # right edge
            ('h', y2, x1, x2, 1),     # bottom edge
            ('v', x1, y1, y2, 1),     # left edge
        ]
        for axis, coord, lo, hi, _dir in edges:
            # Find portals on this edge
            edge_portals = []
            for (pi, pj, pa, pc), (plo, phi) in portals.items():
                if pa == axis and abs(pc - coord) < 1:
                    if pi == si:
                        edge_portals.append((plo, phi, pj))
                    elif pj == si:
                        edge_portals.append((plo, phi, pi))
            # Sort portals along the edge
            edge_portals.sort()
            # Generate wall segments with gaps for portals
            cursor = lo
            for plo, phi, other_si in edge_portals:
                if plo > cursor + 0.5:
                    # Solid wall before portal
                    if axis == 'h':
                        walls.append(Wall(cursor, coord, plo, coord, si, -1, tex))
                    else:
                        walls.append(Wall(coord, cursor, coord, plo, si, -1, tex))
                # Portal wall (two-sided)
                upper_t = tex_map[other_si] if sectors[other_si].ceil_h < sectors[si].ceil_h else tex
                lower_t = tex_map[other_si] if sectors[other_si].floor_h > sectors[si].floor_h else tex
                if axis == 'h':
                    walls.append(Wall(plo, coord, phi, coord, si, other_si,
                                      tex, upper_t, lower_t))
                else:
                    walls.append(Wall(coord, plo, coord, phi, si, other_si,
                                      tex, upper_t, lower_t))
                cursor = phi
            if cursor < hi - 0.5:
                # Solid wall after last portal
                if axis == 'h':
                    walls.append(Wall(cursor, coord, hi, coord, si, -1, tex))
                else:
                    walls.append(Wall(coord, cursor, coord, hi, si, -1, tex))

    # Things - enemies, items, player start
    things = [
        Thing(300, 300, 'player', 0),
        # Enemies
        Thing(1100, 300, 'demon', math.pi),
        Thing(1200, 500, 'demon', math.pi),
        Thing(700, 700, 'demon', math.pi / 2),
        Thing(1000, 850, 'demon', math.pi),
        Thing(1650, 350, 'demon', math.pi),
        Thing(350, 650, 'demon', 0),
        # Health packs
        Thing(680, 300, 'health', 0),
        Thing(1150, 150, 'health', 0),
        Thing(600, 650, 'health', 0),
        # Ammo
        Thing(400, 250, 'ammo', 0),
        Thing(1300, 400, 'ammo', 0),
        Thing(750, 750, 'ammo', 0),
        # Barrels
        Thing(950, 200, 'barrel', 0),
        Thing(1350, 550, 'barrel', 0),
        Thing(300, 700, 'barrel', 0),
    ]

    return sectors, walls, things


def find_sector(x, y, sectors, sector_defs=None):
    """Find which sector a point is in. Returns sector index or -1."""
    # Use the same rect definitions
    rects = [
        (100, 100, 500, 500),
        (500, 200, 850, 400),
        (850, 50, 1450, 650),
        (1450, 50, 1850, 650),
        (100, 500, 500, 800),
        (500, 500, 850, 800),
        (850, 650, 1250, 950),
    ]
    for i, (x1, y1, x2, y2) in enumerate(rects):
        if x1 <= x <= x2 and y1 <= y <= y2:
            return i
    return 0


SECTOR_RECTS = [
    (100, 100, 500, 500),
    (500, 200, 850, 400),
    (850, 50, 1450, 650),
    (1450, 50, 1850, 650),
    (100, 500, 500, 800),
    (500, 500, 850, 800),
    (850, 650, 1250, 950),
]
