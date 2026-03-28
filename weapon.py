"""Weapon system with fire animation and ammo tracking."""
import math


class Weapon:
    """Shotgun weapon with animation frames."""

    def __init__(self, frames):
        self.frames = frames   # [idle, fire, recover]
        self.state = 'idle'
        self.frame_idx = 0
        self.timer = 0.0
        self.bob_offset = 0
        self.bob_timer = 0.0
        self.fire_duration = 0.08
        self.recover_duration = 0.25
        self.cooldown = 0.0

    def fire(self):
        """Start fire animation."""
        if self.state != 'idle' or self.cooldown > 0:
            return False
        self.state = 'fire'
        self.timer = 0.0
        self.cooldown = 0.4
        return True

    def update(self, dt, player_moving):
        """Update weapon animation state."""
        self.cooldown = max(0, self.cooldown - dt)

        if self.state == 'fire':
            self.timer += dt
            if self.timer >= self.fire_duration:
                self.state = 'recover'
                self.timer = 0.0
        elif self.state == 'recover':
            self.timer += dt
            if self.timer >= self.recover_duration:
                self.state = 'idle'
                self.timer = 0.0

        # Weapon bob when moving
        if player_moving and self.state == 'idle':
            self.bob_timer += dt * 8
            self.bob_offset = int(math.sin(self.bob_timer) * 6)
        else:
            self.bob_offset = int(self.bob_offset * 0.8)

    def get_current_frame(self):
        """Get the current weapon frame surface."""
        if self.state == 'fire':
            return self.frames[1]
        elif self.state == 'recover':
            return self.frames[2]
        return self.frames[0]
