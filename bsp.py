"""Binary Space Partitioning tree for visibility ordering."""
import math

EPSILON = 0.001


class BSPNode:
    """Internal BSP tree node."""
    __slots__ = ['wall', 'front', 'back', 'colinear']

    def __init__(self, wall, front=None, back=None):
        self.wall = wall      # partition wall
        self.front = front    # subtree in front of partition
        self.back = back      # subtree behind partition


class BSPLeaf:
    """BSP tree leaf containing wall segments."""
    __slots__ = ['walls']

    def __init__(self, walls):
        self.walls = walls


def _side(px, py, wall):
    """Classify a point relative to a wall's line.
    Returns positive for front, negative for back, ~0 for on the line.
    Front = right side when looking from v1 to v2."""
    dx = wall.x2 - wall.x1
    dy = wall.y2 - wall.y1
    return dx * (py - wall.y1) - dy * (px - wall.x1)


def _side_of_wall(wall, partition):
    """Classify a wall relative to a partition line.
    Returns: 'front', 'back', 'colinear', or 'spanning'."""
    d1 = _side(wall.x1, wall.y1, partition)
    d2 = _side(wall.x2, wall.y2, partition)

    if abs(d1) < EPSILON and abs(d2) < EPSILON:
        return 'colinear'
    if d1 >= -EPSILON and d2 >= -EPSILON:
        return 'front'
    if d1 <= EPSILON and d2 <= EPSILON:
        return 'back'
    return 'spanning'


def _split_wall(wall, partition):
    """Split a wall by a partition line. Returns (front_part, back_part)."""
    dx = wall.x2 - wall.x1
    dy = wall.y2 - wall.y1
    pdx = partition.x2 - partition.x1
    pdy = partition.y2 - partition.y1

    d1 = _side(wall.x1, wall.y1, partition)
    d2 = _side(wall.x2, wall.y2, partition)

    # Find intersection parameter t along the wall
    denom = pdx * dy - pdy * dx
    if abs(denom) < EPSILON:
        # Parallel - shouldn't happen if classified as spanning
        if d1 > 0:
            return wall, None
        return None, wall

    t = d1 / (d1 - d2)
    t = max(0.0, min(1.0, t))

    # Intersection point
    mx = wall.x1 + t * dx
    my = wall.y1 + t * dy

    # Import Wall class
    from map_data import Wall

    # Create two new walls
    front_w = Wall(wall.x1 if d1 > 0 else mx,
                   wall.y1 if d1 > 0 else my,
                   mx if d1 > 0 else wall.x2,
                   my if d1 > 0 else wall.y2,
                   wall.front_sector, wall.back_sector,
                   wall.texture, wall.upper_tex, wall.lower_tex)

    back_w = Wall(wall.x1 if d1 < 0 else mx,
                  wall.y1 if d1 < 0 else my,
                  mx if d1 < 0 else wall.x2,
                  my if d1 < 0 else wall.y2,
                  wall.front_sector, wall.back_sector,
                  wall.texture, wall.upper_tex, wall.lower_tex)

    return front_w, back_w


def _pick_partition(walls):
    """Pick the best partition wall. Prefer walls that minimize splits."""
    best = None
    best_score = float('inf')

    candidates = walls[:min(len(walls), 20)]  # limit search for performance

    for candidate in candidates:
        front_count = 0
        back_count = 0
        split_count = 0

        for w in walls:
            if w is candidate:
                continue
            side = _side_of_wall(w, candidate)
            if side == 'front' or side == 'colinear':
                front_count += 1
            elif side == 'back':
                back_count += 1
            else:
                split_count += 1

        # Score: minimize splits and balance
        score = split_count * 8 + abs(front_count - back_count)
        if score < best_score:
            best_score = score
            best = candidate

    return best


def build_bsp(walls):
    """Build a BSP tree from a list of walls."""
    if not walls:
        return BSPLeaf([])

    if len(walls) <= 2:
        return BSPLeaf(walls)

    partition = _pick_partition(walls)
    if partition is None:
        return BSPLeaf(walls)

    front_walls = []
    back_walls = []
    colinear_walls = [partition]

    for w in walls:
        if w is partition:
            continue
        side = _side_of_wall(w, partition)
        if side == 'front':
            front_walls.append(w)
        elif side == 'back':
            back_walls.append(w)
        elif side == 'colinear':
            colinear_walls.append(w)
        else:
            # Spanning - split
            fw, bw = _split_wall(w, partition)
            if fw and fw.length > 0.5:
                front_walls.append(fw)
            if bw and bw.length > 0.5:
                back_walls.append(bw)

    front_tree = build_bsp(front_walls) if front_walls else BSPLeaf([])
    back_tree = build_bsp(back_walls) if back_walls else BSPLeaf([])

    # Store colinear walls with the partition node
    node = BSPNode(partition, front_tree, back_tree)
    node.colinear = colinear_walls
    return node


def traverse_bsp(node, px, py, visit_func):
    """Traverse BSP tree front-to-back from player position (px, py).
    Calls visit_func(wall) for each wall in visibility order."""
    if isinstance(node, BSPLeaf):
        for w in node.walls:
            visit_func(w)
        return

    d = _side(px, py, node.wall)

    if d >= 0:
        # Player is in front - render back first (painter's order)
        # Actually for front-to-back with occlusion, render front first
        traverse_bsp(node.front, px, py, visit_func)
        for w in node.colinear:
            visit_func(w)
        traverse_bsp(node.back, px, py, visit_func)
    else:
        traverse_bsp(node.back, px, py, visit_func)
        for w in node.colinear:
            visit_func(w)
        traverse_bsp(node.front, px, py, visit_func)
