"""DOOM-style column-based renderer with BSP traversal."""
import pygame
import math
from settings import (WIDTH, HEIGHT, HALF_WIDTH, HALF_HEIGHT, FOCAL_LEN,
                      NEAR_Z, MAX_DEPTH, TEX_SIZE, AMBIENT, LIGHT_RANGE,
                      SKY_TOP, SKY_BOT, PLAYER_EYE)
from bsp import traverse_bsp


class Renderer:
    """Renders the 3D view using BSP-ordered wall segments."""

    def __init__(self, screen, sectors, walls, bsp_tree, wall_textures, sprite_textures):
        self.screen = screen
        self.sectors = sectors
        self.walls = walls
        self.bsp_tree = bsp_tree
        self.wall_textures = wall_textures
        self.sprite_textures = sprite_textures

        # Occlusion tracking: upper and lower clip bounds per column
        self.upper_clip = [0] * WIDTH
        self.lower_clip = [HEIGHT - 1] * WIDTH
        self.columns_done = 0

        # Pre-render sky gradient
        self.sky = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HALF_HEIGHT):
            t = y / HALF_HEIGHT
            r = int(SKY_TOP[0] + (SKY_BOT[0] - SKY_TOP[0]) * t)
            g = int(SKY_TOP[1] + (SKY_BOT[1] - SKY_TOP[1]) * t)
            b = int(SKY_TOP[2] + (SKY_BOT[2] - SKY_TOP[2]) * t)
            pygame.draw.line(self.sky, (r, g, b), (0, y), (WIDTH - 1, y))

        # Pre-compute column angles for texture mapping
        self.col_angles = []
        for x in range(WIDTH):
            self.col_angles.append(math.atan2(x - HALF_WIDTH, FOCAL_LEN))

        # Depth buffer for sprite clipping
        self.depth_buf = [MAX_DEPTH] * WIDTH

        # Light lookup cache
        self._light_cache = {}

    def _calc_light(self, base_light, dist):
        """Calculate lighting factor (0.0-1.0) based on sector light and distance."""
        if dist <= 0:
            dist = 1
        falloff = LIGHT_RANGE / (LIGHT_RANGE + dist)
        light = (base_light / 255.0) * falloff
        return max(AMBIENT, min(1.0, light))

    def _get_tex_column(self, tex_name, tex_x, light_factor):
        """Get a lit texture column surface."""
        tex = self.wall_textures.get(tex_name)
        if tex is None:
            tex = self.wall_textures.get('brick')
        tx = int(tex_x) % TEX_SIZE
        if tx < 0:
            tx += TEX_SIZE

        # Extract column
        col_surf = tex.subsurface(tx, 0, 1, TEX_SIZE).copy()

        # Apply lighting
        lv = int(light_factor * 255)
        col_surf.fill((lv, lv, lv), special_flags=pygame.BLEND_MULT)
        return col_surf

    def render_frame(self, player, sprites):
        """Render a complete frame."""
        # Reset occlusion
        for i in range(WIDTH):
            self.upper_clip[i] = 0
            self.lower_clip[i] = HEIGHT - 1
            self.depth_buf[i] = MAX_DEPTH
        self.columns_done = 0

        # Draw sky
        self.screen.blit(self.sky, (0, 0))

        # Draw floor gradient (below sky)
        for y in range(HALF_HEIGHT, HEIGHT):
            t = (y - HALF_HEIGHT) / HALF_HEIGHT
            v = int(30 + 40 * t)
            pygame.draw.line(self.screen, (v, v - 5, v - 3), (0, y), (WIDTH - 1, y))

        # Store player info for wall rendering
        self.px = player.x
        self.py = player.y
        self.pangle = player.angle
        self.pz = player.floor_h + PLAYER_EYE
        self.cos_a = math.cos(self.pangle)
        self.sin_a = math.sin(self.pangle)

        # Traverse BSP and render walls
        traverse_bsp(self.bsp_tree, self.px, self.py, self._render_wall)

        # Render sprites
        self._render_sprites(sprites)

    def _transform_point(self, wx, wy):
        """Transform world point to camera space. Returns (tx, tz)."""
        dx = wx - self.px
        dy = wy - self.py
        tx = dx * self.sin_a - dy * self.cos_a
        tz = dx * self.cos_a + dy * self.sin_a
        return tx, tz

    def _render_wall(self, wall):
        """Render a single wall segment."""
        if self.columns_done >= WIDTH:
            return

        # Transform wall endpoints to camera space
        tx1, tz1 = self._transform_point(wall.x1, wall.y1)
        tx2, tz2 = self._transform_point(wall.x2, wall.y2)

        # Both behind camera
        if tz1 <= 0 and tz2 <= 0:
            return

        # Clip against near plane
        u_start = 0.0
        wall_len = wall.length
        if tz1 <= 0 or tz2 <= 0:
            # Clip
            if tz1 <= 0:
                t = (NEAR_Z - tz1) / (tz2 - tz1) if abs(tz2 - tz1) > 0.001 else 0
                tx1 = tx1 + t * (tx2 - tx1)
                tz1 = NEAR_Z
                u_start = t * wall_len
            if tz2 <= 0:
                t = (NEAR_Z - tz1) / (tz2 - tz1) if abs(tz2 - tz1) > 0.001 else 1
                tx2 = tx1 + t * (tx2 - tx1)
                tz2 = NEAR_Z

        # Project to screen X
        sx1 = int(HALF_WIDTH + (tx1 / tz1) * FOCAL_LEN)
        sx2 = int(HALF_WIDTH + (tx2 / tz2) * FOCAL_LEN)

        if sx1 == sx2:
            return
        if sx1 > sx2:
            sx1, sx2 = sx2, sx1
            tz1, tz2 = tz2, tz1
            tx1, tx2 = tx2, tx1
            u_start = wall_len - u_start
            wall_len = -wall_len

        # Clamp to screen
        x_start = max(0, sx1)
        x_end = min(WIDTH - 1, sx2)
        if x_start > x_end:
            return

        # Get sector properties
        front_sec = self.sectors[wall.front_sector]
        front_floor = front_sec.floor_h
        front_ceil = front_sec.ceil_h
        front_light = front_sec.light

        is_portal = wall.back_sector >= 0
        if is_portal:
            back_sec = self.sectors[wall.back_sector]
            back_floor = back_sec.floor_h
            back_ceil = back_sec.ceil_h
        else:
            back_floor = front_floor
            back_ceil = front_ceil

        # Render each column
        inv_range = 1.0 / max(1, sx2 - sx1)

        for x in range(x_start, x_end + 1):
            if self.upper_clip[x] >= self.lower_clip[x]:
                continue

            # Interpolate depth
            t = (x - sx1) * inv_range
            z = 1.0 / (((1.0 - t) / tz1) + (t / tz2)) if tz1 > 0 and tz2 > 0 else tz1

            if z <= 0:
                continue

            # Texture U coordinate with perspective correction
            u = u_start + t * wall_len
            u = u % (TEX_SIZE * 4)  # tile texture

            # Calculate screen Y for ceiling and floor
            y_ceil = int(HALF_HEIGHT - ((front_ceil - self.pz) / z) * FOCAL_LEN)
            y_floor = int(HALF_HEIGHT - ((front_floor - self.pz) / z) * FOCAL_LEN)

            # Lighting
            light = self._calc_light(front_light, z)

            upper_bound = self.upper_clip[x]
            lower_bound = self.lower_clip[x]

            # Update depth buffer
            if z < self.depth_buf[x]:
                self.depth_buf[x] = z

            if is_portal:
                # Two-sided wall - render upper and lower portions
                y_back_ceil = int(HALF_HEIGHT - ((back_ceil - self.pz) / z) * FOCAL_LEN)
                y_back_floor = int(HALF_HEIGHT - ((back_floor - self.pz) / z) * FOCAL_LEN)

                # Upper wall (between front ceiling and back ceiling)
                if back_ceil < front_ceil:
                    draw_top = max(y_ceil, upper_bound)
                    draw_bot = min(y_back_ceil, lower_bound)
                    if draw_top < draw_bot:
                        self._draw_wall_column(x, draw_top, draw_bot,
                                               wall.upper_tex, u, light,
                                               y_ceil, y_floor)

                # Lower wall (between back floor and front floor)
                if back_floor > front_floor:
                    draw_top = max(y_back_floor, upper_bound)
                    draw_bot = min(y_floor, lower_bound)
                    if draw_top < draw_bot:
                        self._draw_wall_column(x, draw_top, draw_bot,
                                               wall.lower_tex, u, light,
                                               y_ceil, y_floor)

                lv = light

                # Draw ceiling above wall
                ceil_top = max(upper_bound, 0)
                ceil_bot = min(y_ceil, lower_bound)
                if ceil_top < ceil_bot:
                    fc = front_sec.ceil_color
                    c = (int(fc[0]*lv), int(fc[1]*lv), int(fc[2]*lv))
                    pygame.draw.line(self.screen, c, (x, ceil_top), (x, ceil_bot))

                # Draw floor below wall
                floor_top = max(y_floor, upper_bound)
                floor_bot = min(lower_bound, HEIGHT)
                if floor_top < floor_bot:
                    fc = front_sec.floor_color
                    c = (int(fc[0]*lv), int(fc[1]*lv), int(fc[2]*lv))
                    pygame.draw.line(self.screen, c, (x, floor_top), (x, floor_bot))

                # Update clip bounds
                new_upper = max(upper_bound, max(y_ceil, y_back_ceil if back_ceil < front_ceil else y_ceil))
                new_lower = min(lower_bound, min(y_floor, y_back_floor if back_floor > front_floor else y_floor))
                self.upper_clip[x] = max(self.upper_clip[x], new_upper)
                self.lower_clip[x] = min(self.lower_clip[x], new_lower)

            else:
                # Solid wall - render full wall
                draw_top = max(y_ceil, upper_bound)
                draw_bot = min(y_floor, lower_bound)

                # Ceiling
                ceil_top = max(upper_bound, 0)
                ceil_bot = min(y_ceil, lower_bound)
                if ceil_top < ceil_bot:
                    fc = front_sec.ceil_color
                    lv = light
                    c = (int(fc[0]*lv), int(fc[1]*lv), int(fc[2]*lv))
                    pygame.draw.line(self.screen, c, (x, ceil_top), (x, ceil_bot))

                # Wall
                if draw_top < draw_bot:
                    self._draw_wall_column(x, draw_top, draw_bot,
                                           wall.texture, u, light,
                                           y_ceil, y_floor)

                # Floor
                floor_top = max(y_floor, upper_bound)
                floor_bot = min(lower_bound, HEIGHT)
                if floor_top < floor_bot:
                    fc = front_sec.floor_color
                    lv = light
                    c = (int(fc[0]*lv), int(fc[1]*lv), int(fc[2]*lv))
                    pygame.draw.line(self.screen, c, (x, floor_top), (x, floor_bot))

                # Mark column as fully occluded
                self.upper_clip[x] = lower_bound
                self.lower_clip[x] = upper_bound
                self.columns_done += 1

    def _draw_wall_column(self, x, draw_top, draw_bot, tex_name, u_coord, light, full_top, full_bot):
        """Draw a single textured wall column."""
        wall_h = full_bot - full_top
        if wall_h <= 0:
            return

        draw_h = draw_bot - draw_top
        if draw_h <= 0:
            return

        # Get texture column
        tex_col = self._get_tex_column(tex_name, u_coord, light)

        # Calculate the portion of texture to show
        tex_top = (draw_top - full_top) / wall_h * TEX_SIZE
        tex_bot = (draw_bot - full_top) / wall_h * TEX_SIZE
        tex_h = tex_bot - tex_top

        if tex_h < 0.5:
            return

        try:
            src_y = max(0, int(tex_top))
            src_h = min(TEX_SIZE - src_y, max(1, int(tex_h)))
            if src_h <= 0 or src_y >= TEX_SIZE:
                return
            strip = tex_col.subsurface(0, src_y, 1, src_h)
            scaled = pygame.transform.scale(strip, (1, draw_h))
            self.screen.blit(scaled, (x, draw_top))
        except (ValueError, pygame.error):
            # Fallback: draw colored line
            pygame.draw.line(self.screen, (int(100*light), int(100*light), int(100*light)),
                             (x, draw_top), (x, draw_bot))

    def _render_sprites(self, sprites):
        """Render all sprites sorted by distance."""
        visible = []
        for sp in sprites:
            if not sp.alive:
                continue
            dx = sp.x - self.px
            dy = sp.y - self.py
            # Transform to camera space
            tx = dx * self.sin_a - dy * self.cos_a
            tz = dx * self.cos_a + dy * self.sin_a

            if tz <= NEAR_Z:
                continue

            visible.append((tz, tx, sp))

        # Sort back to front (far first for painter's algorithm)
        visible.sort(key=lambda s: -s[0])

        for dist, tx, sprite in visible:
            # Project to screen
            sx = int(HALF_WIDTH + (tx / dist) * FOCAL_LEN)

            # Sprite dimensions
            sprite_h = sprite.height
            sprite_w = sprite.width

            # Screen height of sprite
            screen_h = int((sprite_h / dist) * FOCAL_LEN)
            screen_w = int((sprite_w / dist) * FOCAL_LEN)

            if screen_w <= 0 or screen_h <= 0:
                continue

            # Get sprite floor height
            sp_floor = sprite.z
            y_bottom = int(HALF_HEIGHT - ((sp_floor - self.pz) / dist) * FOCAL_LEN)
            y_top = y_bottom - screen_h

            x_left = sx - screen_w // 2
            x_right = sx + screen_w // 2

            # Get the sprite texture
            tex = sprite.get_texture(self.sprite_textures)
            if tex is None:
                continue

            # Scale texture
            try:
                scaled = pygame.transform.scale(tex, (max(1, screen_w), max(1, screen_h)))
            except (ValueError, pygame.error):
                continue

            # Draw column by column (for depth clipping)
            for col in range(max(0, x_left), min(WIDTH, x_right)):
                if dist > self.depth_buf[col]:
                    continue  # Behind a wall

                src_x = int((col - x_left) / screen_w * tex.get_width())
                src_x = max(0, min(src_x, tex.get_width() - 1))

                # Apply lighting
                sec_idx = sprite.sector
                if sec_idx >= 0 and sec_idx < len(self.sectors):
                    light = self._calc_light(self.sectors[sec_idx].light, dist)
                else:
                    light = self._calc_light(200, dist)

                try:
                    strip = scaled.subsurface(col - x_left, 0, 1, screen_h)
                    lit_strip = strip.copy()
                    lv = int(light * 255)
                    lit_strip.fill((lv, lv, lv), special_flags=pygame.BLEND_MULT)
                    self.screen.blit(lit_strip, (col, y_top),
                                     special_flags=pygame.BLEND_ALPHA_SDL2)
                except (ValueError, pygame.error):
                    pass

    def render_weapon(self, weapon):
        """Render the weapon overlay."""
        frame = weapon.get_current_frame()
        if frame is None:
            return
        # Scale weapon
        w_scale = int(WIDTH * 0.35)
        h_scale = int(HEIGHT * 0.5)
        scaled = pygame.transform.scale(frame, (w_scale, h_scale))
        x = (WIDTH - w_scale) // 2
        y = HEIGHT - h_scale + weapon.bob_offset
        self.screen.blit(scaled, (x, y), special_flags=pygame.BLEND_ALPHA_SDL2)

    def render_hud(self, player):
        """Render the HUD overlay."""
        from settings import HUD_BG, HUD_TEXT, HUD_HP, HUD_AMMO
        # Background bar
        hud_rect = pygame.Rect(0, HEIGHT - 50, WIDTH, 50)
        hud_surf = pygame.Surface((WIDTH, 50), pygame.SRCALPHA)
        hud_surf.fill((HUD_BG[0], HUD_BG[1], HUD_BG[2], 180))
        self.screen.blit(hud_surf, (0, HEIGHT - 50))

        font = pygame.font.SysFont('consolas', 28, bold=True)

        # Health
        hp_text = font.render(f"HP: {player.hp}", True, HUD_HP)
        self.screen.blit(hp_text, (30, HEIGHT - 42))

        # Health bar
        bar_w = 200
        bar_h = 12
        pygame.draw.rect(self.screen, (40, 40, 40), (130, HEIGHT - 38, bar_w, bar_h))
        hp_frac = max(0, player.hp / 100.0)
        hp_color = HUD_HP if hp_frac > 0.3 else (200, 50, 50)
        pygame.draw.rect(self.screen, hp_color, (130, HEIGHT - 38, int(bar_w * hp_frac), bar_h))

        # Ammo
        ammo_text = font.render(f"AMMO: {player.ammo}", True, HUD_AMMO)
        self.screen.blit(ammo_text, (WIDTH - 250, HEIGHT - 42))

        # Kills
        kill_text = font.render(f"KILLS: {player.kills}", True, HUD_TEXT)
        self.screen.blit(kill_text, (WIDTH // 2 - 60, HEIGHT - 42))

    def render_minimap(self, player, walls, sprites):
        """Render a top-down minimap."""
        map_size = 220
        map_surf = pygame.Surface((map_size, map_size), pygame.SRCALPHA)
        map_surf.fill((0, 0, 0, 150))

        # Scale and offset to fit map
        scale = map_size / 2000.0
        ox, oy = 0, 0

        # Draw walls
        for w in walls:
            x1 = int((w.x1 - ox) * scale)
            y1 = int((w.y1 - oy) * scale)
            x2 = int((w.x2 - ox) * scale)
            y2 = int((w.y2 - oy) * scale)
            color = (0, 150, 0) if w.back_sector >= 0 else (0, 255, 0)
            pygame.draw.line(map_surf, color, (x1, y1), (x2, y2), 1)

        # Draw sprites
        for sp in sprites:
            if sp.alive:
                sx = int((sp.x - ox) * scale)
                sy = int((sp.y - oy) * scale)
                c = (255, 0, 0) if sp.kind == 'demon' else (255, 255, 0)
                pygame.draw.circle(map_surf, c, (sx, sy), 3)

        # Draw player
        px = int((player.x - ox) * scale)
        py = int((player.y - oy) * scale)
        pygame.draw.circle(map_surf, (255, 255, 255), (px, py), 4)
        # Direction indicator
        dx = int(math.cos(player.angle) * 12)
        dy = int(math.sin(player.angle) * 12)
        pygame.draw.line(map_surf, (255, 255, 0), (px, py), (px + dx, py + dy), 2)

        self.screen.blit(map_surf, (WIDTH - map_size - 10, 10))
