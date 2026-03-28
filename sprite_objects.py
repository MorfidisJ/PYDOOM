"""Game sprites - enemies, items, and barrels with billboarding."""
import math
from map_data import find_sector


class Sprite:
    """Base class for all game sprites (billboarded 2D objects)."""

    def __init__(self, x, y, kind, angle=0):
        self.x = float(x)
        self.y = float(y)
        self.z = 0.0           # base z (set to sector floor)
        self.kind = kind
        self.angle = float(angle)
        self.alive = True
        self.hp = 1
        self.sector = 0
        self.width = 48
        self.height = 48

        # Configure based on type
        if kind == 'demon':
            self.hp = 80
            self.width = 50
            self.height = 56
            self.speed = 120.0
            self.damage = 15
            self.attack_range = 80.0
            self.sight_range = 800.0
            self.state = 'idle'
            self.state_timer = 0.0
            self.attack_cooldown = 0.0
            self.pain_timer = 0.0
        elif kind == 'barrel':
            self.hp = 30
            self.width = 40
            self.height = 56
        elif kind == 'health':
            self.width = 24
            self.height = 24
        elif kind == 'ammo':
            self.width = 24
            self.height = 24

    def get_texture(self, sprite_textures):
        """Get the current texture for this sprite."""
        if self.kind == 'demon':
            if not self.alive:
                return sprite_textures.get('demon_dead')
            return sprite_textures.get('demon')
        return sprite_textures.get(self.kind)

    def take_damage(self, amount, player):
        """Apply damage to this sprite."""
        if not self.alive:
            return
        self.hp -= amount
        if self.kind == 'demon':
            self.state = 'pain'
            self.pain_timer = 0.2
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            if self.kind == 'demon':
                player.kills += 1
                self.height = 28  # Flatten dead demon
            elif self.kind == 'barrel':
                self.alive = False

    def update(self, dt, player, walls, sectors):
        """Update sprite state."""
        if not self.alive:
            return

        # Update sector and floor height
        self.sector = find_sector(self.x, self.y, sectors)
        if 0 <= self.sector < len(sectors):
            self.z = sectors[self.sector].floor_h

        if self.kind == 'demon':
            self._update_demon(dt, player, walls, sectors)
        elif self.kind in ('health', 'ammo'):
            self._check_pickup(player)

    def _check_pickup(self, player):
        """Check if player picks up this item."""
        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 40:
            if self.kind == 'health' and player.hp < 100:
                player.hp = min(100, player.hp + 25)
                self.alive = False
            elif self.kind == 'ammo' and player.ammo < 50:
                player.ammo = min(50, player.ammo + 10)
                self.alive = False

    def _update_demon(self, dt, player, walls, sectors):
        """Update demon enemy AI."""
        if not player.alive:
            self.state = 'idle'
            return

        dx = player.x - self.x
        dy = player.y - self.y
        dist = math.sqrt(dx * dx + dy * dy)

        # Pain state
        if self.state == 'pain':
            self.pain_timer -= dt
            if self.pain_timer <= 0:
                self.state = 'chase'
            return

        # Attack cooldown
        if self.attack_cooldown > 0:
            self.attack_cooldown -= dt

        # State transitions
        if self.state == 'idle':
            if dist < self.sight_range:
                self.state = 'chase'
        elif self.state == 'chase':
            if dist < self.attack_range:
                if self.attack_cooldown <= 0:
                    self.state = 'attack'
            elif dist > self.sight_range * 1.5:
                self.state = 'idle'
        elif self.state == 'attack':
            self.state = 'chase'

        # Actions
        if self.state == 'chase' and dist > self.attack_range:
            # Move toward player
            if dist > 0:
                move_x = (dx / dist) * self.speed * dt
                move_y = (dy / dist) * self.speed * dt
                new_x = self.x + move_x
                new_y = self.y + move_y
                # Simple collision check
                if not self._check_wall_collision(new_x, new_y, walls, sectors):
                    self.x = new_x
                    self.y = new_y

        elif self.state == 'attack':
            if self.attack_cooldown <= 0:
                player.take_damage(self.damage)
                self.attack_cooldown = 1.5

    def _check_wall_collision(self, nx, ny, walls, sectors):
        """Simple collision check for enemy movement."""
        r = 20
        for wall in walls:
            if wall.back_sector >= 0:
                # Check height for portals
                fs = sectors[wall.front_sector]
                bs = sectors[wall.back_sector]
                if abs(bs.floor_h - fs.floor_h) <= 24:
                    continue

            dx = wall.x2 - wall.x1
            dy = wall.y2 - wall.y1
            len_sq = dx * dx + dy * dy
            if len_sq < 0.01:
                continue
            t = max(0, min(1, ((nx - wall.x1) * dx + (ny - wall.y1) * dy) / len_sq))
            cx = wall.x1 + t * dx
            cy = wall.y1 + t * dy
            if (nx - cx) ** 2 + (ny - cy) ** 2 < r * r:
                return True
        return False


def create_sprites(things):
    """Create sprite objects from map things."""
    sprites = []
    for t in things:
        if t.kind != 'player':
            sprites.append(Sprite(t.x, t.y, t.kind, t.angle))
    return sprites
