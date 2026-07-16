from __future__ import annotations

from dataclasses import dataclass, field

import pygame


@dataclass
class Robot:
    name: str
    color: tuple[int, int, int]
    position: pygame.Vector2
    size: tuple[int, int]
    team: int
    speed: float
    max_health: float = 100.0
    velocity: pygame.Vector2 = field(default_factory=pygame.Vector2)
    health: float = 100.0
    weapon_kind: str = "knife"
    weapon_uses_remaining: int | None = None
    aim_direction: pygame.Vector2 = field(default_factory=lambda: pygame.Vector2(1, 0))
    weapon_angle: float = 0.0
    shoot_timer: float = 0.0
    hit_timer: float = 0.0
    swing_timer: float = 0.0
    melee_hits: set[str] = field(default_factory=set)
    shield: float = 0.0
    shield_timer: float = 0.0
    speed_boost_timer: float = 0.0
    speed_boost_factor: float = 1.0
    burst_bullets_left: int = 0
    burst_timer: float = 0.0
    burst_direction: pygame.Vector2 = field(default_factory=pygame.Vector2)
    face_image_path: str | None = None

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position.x), int(self.position.y), self.size[0], self.size[1])

    @property
    def center(self) -> pygame.Vector2:
        return pygame.Vector2(self.position.x + self.size[0] / 2, self.position.y + self.size[1] / 2)

    @property
    def alive(self) -> bool:
        return self.health > 0

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.shoot_timer = max(0.0, self.shoot_timer - dt)
        self.hit_timer = max(0.0, self.hit_timer - dt)
        self.swing_timer = max(0.0, self.swing_timer - dt)
        if self.shield_timer > 0.0:
            self.shield_timer = max(0.0, self.shield_timer - dt)
            if self.shield_timer == 0.0:
                self.shield = 0.0
        if self.speed_boost_timer > 0.0:
            self.speed_boost_timer = max(0.0, self.speed_boost_timer - dt)
            if self.speed_boost_timer == 0.0 and self.speed_boost_factor != 1.0:
                self.velocity /= self.speed_boost_factor
                self.speed_boost_factor = 1.0

    def clamp_to(self, bounds: pygame.Rect) -> None:
        self.position.x = max(bounds.left, min(self.position.x, bounds.right - self.size[0]))
        self.position.y = max(bounds.top, min(self.position.y, bounds.bottom - self.size[1]))

    def ready_to_shoot(self) -> bool:
        return self.shoot_timer <= 0.0 and self.alive

    def mark_shot(self, cooldown: float) -> None:
        self.shoot_timer = cooldown

    def set_weapon_angle(self, angle: float) -> None:
        self.weapon_angle = angle

    def take_damage(self, amount: float) -> bool:
        if amount <= 0.0:
            return False
        remaining = amount
        if self.shield > 0.0:
            absorbed = min(self.shield, remaining)
            self.shield -= absorbed
            remaining -= absorbed
        if remaining > 0.0:
            self.health = max(0.0, self.health - remaining)
        self.hit_timer = 0.55
        return True

    def heal(self, amount: float) -> None:
        self.health = min(self.max_health, self.health + amount)

    def add_shield(self, amount: float, duration: float) -> None:
        self.shield = max(self.shield, amount)
        self.shield_timer = max(self.shield_timer, duration)

    def add_speed_boost(self, multiplier: float, duration: float) -> None:
        if self.speed_boost_factor != 1.0:
            self.velocity /= self.speed_boost_factor
        self.speed_boost_factor = multiplier
        self.velocity *= multiplier
        self.speed_boost_timer = max(self.speed_boost_timer, duration)

    def set_weapon(self, kind: str) -> None:
        self.weapon_kind = kind
        self.melee_hits.clear()
        if kind == "knife":
            self.weapon_uses_remaining = None
        elif kind == "ak47":
            self.weapon_uses_remaining = 6
        elif kind == "shotgun":
            self.weapon_uses_remaining = 5
        elif kind == "pistol":
            self.weapon_uses_remaining = 8
        else:
            self.weapon_uses_remaining = 3

    def set_aim(self, direction: pygame.Vector2) -> None:
        if direction.length_squared() > 0.0:
            self.aim_direction = direction.normalize()
