"""Player movement, collision detection, and shooting."""
import math
from settings import (PLAYER_SPEED, PLAYER_STRAFE, MOUSE_SENS, PLAYER_EYE,
                      PLAYER_RADIUS, STEP_HEIGHT, MAX_HP, START_AMMO, FOCAL_LEN,
                      HALF_WIDTH, HALF_HEIGHT)
from map_data import find_sector, SECTOR_RECTS


class Player:
    """First-person player with WASD + mouse controls."""

    def __init__(self, x, y, angle):
        self.x = float(x)
        self.y = float(y)
        self.angle = float(angle)
        self.floor_h = 0.0
        self.hp = MAX_HP
        self.ammo = START_AMMO
        self.kills = 0
        self.alive = True
        self.damage_flash = 0
        self.sector = 0

    def update(self, dt, keys, mouse_dx, walls, sectors):
        """Update player position and rotation."""
        if not self.alive:
            return

        # Mouse look (horizontal only, like DOOM)
        self.angle -= mouse_dx * MOUSE_SENS
        self.angle %= 2 * math.pi

        # Movement
        move_x = 0.0
        move_y = 0.0
        cos_a = math.cos(self.angle)
        sin_a = math.sin(self.angle)

        import pygame
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move_x += cos_a * PLAYER_SPEED * dt
            move_y += sin_a * PLAYER_SPEED * dt
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move_x -= cos_a * PLAYER_SPEED * dt
            move_y -= sin_a * PLAYER_SPEED * dt
        if keys[pygame.K_a]:
            move_x -= sin_a * PLAYER_STRAFE * dt
            move_y += cos_a * PLAYER_STRAFE * dt
        if keys[pygame.K_d]:
            move_x += sin_a * PLAYER_STRAFE * dt
            move_y -= cos_a * PLAYER_STRAFE * dt

        # Try to move with collision detection
        if abs(move_x) > 0.01 or abs(move_y) > 0.01:
            new_x = self.x + move_x
            new_y = self.y + move_y

            # Check collision against walls
            if not self._collides(new_x, new_y, walls, sectors):
                self.x = new_x
                self.y = new_y
            elif not self._collides(new_x, self.y, walls, sectors):
                self.x = new_x  # Slide along Y axis
            elif not self._collides(self.x, new_y, walls, sectors):
                self.y = new_y  # Slide along X axis

        # Update current sector and floor height
        self.sector = find_sector(self.x, self.y, sectors)
        if 0 <= self.sector < len(sectors):
            target_h = sectors[self.sector].floor_h
            # Smooth height transition
            diff = target_h - self.floor_h
            self.floor_h += diff * min(1.0, dt * 10)

        # Damage flash decay
        if self.damage_flash > 0:
            self.damage_flash -= dt * 3
            if self.damage_flash < 0:
                self.damage_flash = 0

    def _collides(self, nx, ny, walls, sectors):
        """Check if position (nx, ny) collides with any solid wall."""
        r = PLAYER_RADIUS

        for wall in walls:
            # Only check solid walls and portals with height differences
            is_portal = wall.back_sector >= 0

            if is_portal:
                # Check if we can pass through this portal
                front_sec = sectors[wall.front_sector]
                back_sec = sectors[wall.back_sector]
                # Can pass if floor height difference is small enough
                floor_diff = abs(back_sec.floor_h - front_sec.floor_h)
                ceil_min = min(front_sec.ceil_h, back_sec.ceil_h)
                floor_max = max(front_sec.floor_h, back_sec.floor_h)
                if floor_diff <= STEP_HEIGHT and (ceil_min - floor_max) >= PLAYER_EYE + 10:
                    continue  # Passable portal

            # Point-to-line-segment distance check
            dx = wall.x2 - wall.x1
            dy = wall.y2 - wall.y1
            len_sq = dx * dx + dy * dy
            if len_sq < 0.01:
                continue

            t = ((nx - wall.x1) * dx + (ny - wall.y1) * dy) / len_sq
            t = max(0.0, min(1.0, t))

            closest_x = wall.x1 + t * dx
            closest_y = wall.y1 + t * dy

            dist_sq = (nx - closest_x) ** 2 + (ny - closest_y) ** 2
            if dist_sq < r * r:
                return True

        return False

    def take_damage(self, amount):
        """Apply damage to the player."""
        if not self.alive:
            return
        self.hp -= amount
        self.damage_flash = 1.0
        if self.hp <= 0:
            self.hp = 0
            self.alive = False

    def shoot(self, sprites, sectors):
        """Fire weapon - hitscan against sprites."""
        if self.ammo <= 0:
            return False

        self.ammo -= 1
        cos_a = math.cos(self.angle)
        sin_a = math.sin(self.angle)

        # Check each enemy sprite
        best_dist = 9999
        best_target = None

        for sp in sprites:
            if not sp.alive or sp.kind != 'demon':
                continue

            dx = sp.x - self.x
            dy = sp.y - self.y
            dist = math.sqrt(dx * dx + dy * dy)

            if dist < 1:
                continue

            # Check if sprite is roughly in front of player
            # Project sprite to screen X
            tx = dx * sin_a - dy * cos_a
            tz = dx * cos_a + dy * sin_a

            if tz <= 0:
                continue

            screen_x = HALF_WIDTH + (tx / tz) * FOCAL_LEN

            # Sprite screen width
            sprite_w = (sp.width / tz) * FOCAL_LEN

            # Check if crosshair hits the sprite (center of screen)
            if abs(screen_x - HALF_WIDTH) < sprite_w * 0.6:
                if dist < best_dist:
                    best_dist = dist
                    best_target = sp

        if best_target is not None:
            # Damage falls off with distance
            damage = max(5, int(40 - best_dist * 0.05))
            best_target.take_damage(damage, self)

        return True
