"""PYDOOM - 2.5D First Person Shooter
A DOOM-inspired engine featuring BSP rendering, sector-based maps,
distance-based lighting, and billboarded sprites.

Controls:
    WASD / Arrow Keys - Move
    Mouse - Look
    Left Click - Shoot
    TAB - Toggle minimap
    ESC - Quit
"""
import sys
import math
import pygame
from settings import (WIDTH, HEIGHT, FPS, TITLE, MAX_HP, START_AMMO)
from textures import generate_wall_textures, generate_sprite_textures, generate_weapon_frames
from map_data import create_level
from bsp import build_bsp
from renderer import Renderer
from player import Player
from sprite_objects import create_sprites
from weapon import Weapon


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    # Generate textures
    print("Generating textures...")
    wall_textures = generate_wall_textures()
    sprite_textures = generate_sprite_textures()
    weapon_frames = generate_weapon_frames()

    # Load level
    print("Building level...")
    sectors, walls, things = create_level()

    # Build BSP tree
    print("Constructing BSP tree...")
    bsp_tree = build_bsp(walls)

    # Create player
    player_thing = None
    for t in things:
        if t.kind == 'player':
            player_thing = t
            break
    player = Player(player_thing.x, player_thing.y, player_thing.angle)

    # Create sprites
    sprites = create_sprites(things)

    # Create weapon
    weapon = Weapon(weapon_frames)

    # Create renderer
    renderer = Renderer(screen, sectors, walls, bsp_tree, wall_textures, sprite_textures)

    # Game state
    show_minimap = False
    game_state = 'title'

    # Lock mouse
    pygame.mouse.set_visible(False)
    pygame.event.set_grab(True)

    # Font for title/death screens
    title_font = pygame.font.SysFont('consolas', 64, bold=True)
    sub_font = pygame.font.SysFont('consolas', 28)
    fps_font = pygame.font.SysFont('consolas', 18)

    print("Game ready! Press any key to start.")

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)  # Cap delta time
        mouse_dx = 0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_TAB:
                    show_minimap = not show_minimap
                elif game_state == 'title':
                    game_state = 'play'
                elif game_state == 'dead':
                    # Restart
                    player = Player(player_thing.x, player_thing.y, player_thing.angle)
                    sprites = create_sprites(things)
                    weapon = Weapon(weapon_frames)
                    game_state = 'play'
            elif event.type == pygame.MOUSEMOTION and game_state == 'play':
                mouse_dx = event.rel[0]
            elif event.type == pygame.MOUSEBUTTONDOWN and game_state == 'play':
                if event.button == 1:  # Left click
                    if weapon.fire():
                        player.shoot(sprites, sectors)

        if game_state == 'title':
            _render_title(screen, title_font, sub_font)
        elif game_state == 'play':
            # Update
            keys = pygame.key.get_pressed()
            player.update(dt, keys, mouse_dx, walls, sectors)

            player_moving = any([
                keys[pygame.K_w], keys[pygame.K_s],
                keys[pygame.K_a], keys[pygame.K_d],
                keys[pygame.K_UP], keys[pygame.K_DOWN]
            ])
            weapon.update(dt, player_moving)

            for sp in sprites:
                sp.update(dt, player, walls, sectors)

            # Render
            renderer.render_frame(player, sprites)
            renderer.render_weapon(weapon)
            renderer.render_hud(player)

            # Damage flash
            if player.damage_flash > 0:
                flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                alpha = int(player.damage_flash * 120)
                flash.fill((180, 20, 20, alpha))
                screen.blit(flash, (0, 0))

            # Crosshair
            cx, cy = WIDTH // 2, HEIGHT // 2
            pygame.draw.line(screen, (255, 255, 255), (cx - 10, cy), (cx + 10, cy), 1)
            pygame.draw.line(screen, (255, 255, 255), (cx, cy - 10), (cx, cy + 10), 1)

            if show_minimap:
                renderer.render_minimap(player, walls, sprites)

            # FPS counter
            fps_text = fps_font.render(f"FPS: {int(clock.get_fps())}", True, (200, 200, 200))
            screen.blit(fps_text, (10, 10))

            # Check death
            if not player.alive:
                game_state = 'dead'

        elif game_state == 'dead':
            _render_death(screen, title_font, sub_font, player)

        pygame.display.flip()

    pygame.mouse.set_visible(True)
    pygame.event.set_grab(False)
    pygame.quit()
    sys.exit()


def _render_title(screen, title_font, sub_font):
    """Render the title screen."""
    screen.fill((0, 0, 0))

    # Gradient background
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(15 * (1 - t))
        g = int(5 * (1 - t))
        b = int(30 * (1 - t) + 10 * t)
        pygame.draw.line(screen, (r, g, b), (0, y), (WIDTH, y))

    # Title
    title = title_font.render("P Y D O O M", True, (200, 30, 30))
    title_shadow = title_font.render("P Y D O O M", True, (80, 10, 10))
    tx = (WIDTH - title.get_width()) // 2
    screen.blit(title_shadow, (tx + 3, 203))
    screen.blit(title, (tx, 200))

    # Subtitle
    sub = sub_font.render("A DOOM-Inspired 2.5D Engine", True, (150, 150, 160))
    screen.blit(sub, ((WIDTH - sub.get_width()) // 2, 290))

    # Controls
    controls = [
        "WASD / Arrows - Move",
        "Mouse - Look",
        "Left Click - Shoot",
        "TAB - Minimap",
        "ESC - Quit"
    ]
    for i, line in enumerate(controls):
        txt = sub_font.render(line, True, (120, 120, 130))
        screen.blit(txt, ((WIDTH - txt.get_width()) // 2, 380 + i * 35))

    # Prompt
    import time
    if int(time.time() * 2) % 2 == 0:
        prompt = sub_font.render("Press any key to start", True, (200, 200, 50))
        screen.blit(prompt, ((WIDTH - prompt.get_width()) // 2, 580))


def _render_death(screen, title_font, sub_font, player):
    """Render the death screen."""
    # Red tint overlay
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((100, 0, 0, 100))
    screen.blit(overlay, (0, 0))

    # Death message
    death = title_font.render("YOU DIED", True, (220, 30, 30))
    screen.blit(death, ((WIDTH - death.get_width()) // 2, HEIGHT // 2 - 80))

    # Stats
    stats = sub_font.render(f"Kills: {player.kills}", True, (200, 200, 200))
    screen.blit(stats, ((WIDTH - stats.get_width()) // 2, HEIGHT // 2 + 20))

    import time
    if int(time.time() * 2) % 2 == 0:
        prompt = sub_font.render("Press any key to restart", True, (200, 200, 50))
        screen.blit(prompt, ((WIDTH - prompt.get_width()) // 2, HEIGHT // 2 + 80))


if __name__ == '__main__':
    main()
