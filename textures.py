"""Procedural texture and sprite generation."""
import pygame
import random
import math

TEX_SIZE = 64


def generate_wall_textures():
    """Generate all wall textures as pygame Surfaces."""
    random.seed(42)
    return {
        'brick': _brick(),
        'stone': _stone(),
        'metal': _metal(),
        'tech': _tech(),
        'wood': _wood(),
        'door': _door(),
    }


def _brick():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((55, 42, 38))
    bh, bw = 8, 16
    for row in range(TEX_SIZE // bh):
        off = (row % 2) * (bw // 2)
        for col in range(-1, TEX_SIZE // bw + 2):
            x = col * bw + off
            r = 130 + random.randint(-20, 20)
            g = 60 + random.randint(-15, 15)
            b = 45 + random.randint(-10, 10)
            pygame.draw.rect(s, (max(0,r), max(0,g), max(0,b)),
                             (x + 1, row * bh + 1, bw - 2, bh - 2))
    return s


def _stone():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            v = 100 + random.randint(-20, 20)
            if (x * 7 + y * 13) % 37 < 2:
                v -= 35
            s.set_at((x, y), (max(0, v), max(0, v - 5), max(0, v - 10)))
    return s


def _metal():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            v = 140 + random.randint(-8, 8) + int(8 * math.sin(y * 0.5))
            s.set_at((x, y), (v - 10, v - 5, v))
    for ry in [8, 24, 40, 56]:
        for rx in [8, 56]:
            pygame.draw.circle(s, (180, 175, 170), (rx, ry), 3)
            pygame.draw.circle(s, (110, 105, 100), (rx, ry), 3, 1)
    return s


def _tech():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((50, 55, 70))
    pygame.draw.rect(s, (70, 75, 90), (2, 2, 60, 60), 2)
    pygame.draw.rect(s, (15, 50, 25), (6, 6, 52, 30))
    for i in range(6):
        cx = 10 + i * 9
        pygame.draw.line(s, (30, 120, 40), (cx, 10), (cx, 30), 1)
    for i in range(4):
        c = (200, 50, 50) if i % 2 == 0 else (50, 200, 50)
        pygame.draw.rect(s, c, (8 + i * 13, 42, 8, 4))
    for i in range(6):
        cy = 50 + i * 2
        c = (35, 40, 55) if i % 2 == 0 else (65, 70, 85)
        pygame.draw.line(s, c, (6, cy), (58, cy))
    return s


def _wood():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for y in range(TEX_SIZE):
        for x in range(TEX_SIZE):
            v = 85 + int(18 * math.sin(x * 0.3 + random.random() * 0.4))
            s.set_at((x, y), (v + 25, v + 5, max(0, v - 25)))
    for y in [0, 16, 32, 48]:
        pygame.draw.line(s, (50, 35, 15), (0, y), (63, y))
    return s


def _door():
    s = pygame.Surface((TEX_SIZE, TEX_SIZE))
    s.fill((75, 70, 65))
    pygame.draw.rect(s, (95, 85, 75), (3, 2, 58, 60))
    pygame.draw.rect(s, (55, 50, 45), (3, 2, 58, 60), 2)
    pygame.draw.circle(s, (160, 150, 100), (50, 32), 4)
    pygame.draw.circle(s, (110, 100, 60), (50, 32), 4, 1)
    pygame.draw.rect(s, (65, 60, 50), (8, 6, 22, 22), 1)
    pygame.draw.rect(s, (65, 60, 50), (8, 34, 22, 22), 1)
    return s


def generate_sprite_textures():
    """Generate sprite textures for game entities."""
    return {
        'demon': _demon_sprite(),
        'demon_dead': _demon_dead_sprite(),
        'health': _health_sprite(),
        'ammo': _ammo_sprite(),
        'barrel': _barrel_sprite(),
    }


def _demon_sprite():
    w, h = 64, 64
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    # Body
    pygame.draw.ellipse(s, (160, 40, 40), (w // 4, h // 3, w // 2, h * 2 // 3))
    # Head
    pygame.draw.circle(s, (180, 50, 50), (w // 2, h // 3), w // 5)
    # Eyes
    pygame.draw.circle(s, (255, 255, 0), (w // 2 - 7, h // 3 - 2), 4)
    pygame.draw.circle(s, (255, 255, 0), (w // 2 + 7, h // 3 - 2), 4)
    pygame.draw.circle(s, (200, 0, 0), (w // 2 - 7, h // 3 - 2), 2)
    pygame.draw.circle(s, (200, 0, 0), (w // 2 + 7, h // 3 - 2), 2)
    # Horns
    pygame.draw.polygon(s, (120, 30, 30),
                        [(w//2-14, h//4+2), (w//2-9, h//8-2), (w//2-4, h//4+2)])
    pygame.draw.polygon(s, (120, 30, 30),
                        [(w//2+14, h//4+2), (w//2+9, h//8-2), (w//2+4, h//4+2)])
    # Arms
    pygame.draw.line(s, (140, 35, 35), (w//4+2, h//2), (w//8, h*2//3), 4)
    pygame.draw.line(s, (140, 35, 35), (w*3//4-2, h//2), (w*7//8, h*2//3), 4)
    return s


def _demon_dead_sprite():
    w, h = 64, 32
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (100, 25, 25), (4, 8, w - 8, h - 12))
    pygame.draw.ellipse(s, (80, 15, 15), (8, 10, w - 16, h - 16))
    # Blood pool
    pygame.draw.ellipse(s, (120, 10, 10), (12, h - 12, w - 24, 8))
    return s


def _health_sprite():
    w, h = 32, 32
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, (220, 220, 220), (4, 4, w - 8, h - 8))
    pygame.draw.rect(s, (180, 180, 180), (4, 4, w - 8, h - 8), 2)
    pygame.draw.rect(s, (200, 30, 30), (w // 2 - 3, 7, 6, h - 14))
    pygame.draw.rect(s, (200, 30, 30), (7, h // 2 - 3, w - 14, 6))
    return s


def _ammo_sprite():
    w, h = 32, 32
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, (100, 80, 40), (4, 6, w - 8, h - 10))
    pygame.draw.rect(s, (70, 55, 25), (4, 6, w - 8, h - 10), 2)
    for i in range(3):
        pygame.draw.circle(s, (200, 180, 50), (9 + i * 7, h // 2), 2)
    return s


def _barrel_sprite():
    w, h = 48, 64
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, (50, 120, 50), (8, 10, w - 16, h - 14))
    pygame.draw.ellipse(s, (60, 140, 60), (6, 6, w - 12, 12))
    pygame.draw.ellipse(s, (45, 110, 45), (6, h - 14, w - 12, 10))
    pygame.draw.circle(s, (200, 180, 30), (w // 2, h // 2), 8)
    pygame.draw.circle(s, (50, 120, 50), (w // 2, h // 2), 5)
    pygame.draw.line(s, (40, 100, 40), (8, h // 3), (w - 8, h // 3), 2)
    pygame.draw.line(s, (40, 100, 40), (8, h * 2 // 3), (w - 8, h * 2 // 3), 2)
    return s


def generate_weapon_frames():
    """Generate shotgun weapon frames: idle, fire, recover."""
    frames = []
    for state in ['idle', 'fire', 'recover']:
        f = pygame.Surface((200, 200), pygame.SRCALPHA)
        y_off = 12 if state == 'recover' else 0
        # Barrel
        pygame.draw.rect(f, (95, 95, 105), (85, 40 + y_off, 30, 80))
        pygame.draw.rect(f, (75, 75, 85), (85, 40 + y_off, 30, 80), 2)
        # Stock
        pygame.draw.rect(f, (80, 60, 35), (82, 110 + y_off, 36, 55))
        pygame.draw.rect(f, (60, 45, 25), (82, 110 + y_off, 36, 55), 2)
        # Pump grip
        pygame.draw.rect(f, (90, 82, 65), (83, 75 + y_off, 34, 18))
        pygame.draw.rect(f, (70, 62, 45), (83, 75 + y_off, 34, 18), 2)
        # Trigger guard
        pygame.draw.arc(f, (80, 80, 90),
                        pygame.Rect(90, 105 + y_off, 20, 16), 3.14, 0, 2)
        if state == 'fire':
            # Muzzle flash
            pygame.draw.circle(f, (255, 255, 200), (100, 30), 25)
            pygame.draw.circle(f, (255, 200, 80), (100, 30), 18)
            pygame.draw.circle(f, (255, 255, 255), (100, 30), 9)
        frames.append(f)
    return frames
