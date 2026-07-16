from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

import pygame

if TYPE_CHECKING:
    from .robot import Robot


@dataclass
class Projectile:
    position: pygame.Vector2
    velocity: pygame.Vector2
    damage: float
    radius: int
    color: tuple[int, int, int]
    owner_name: str
    ttl: float = 2.0
    knockback: float = 120.0

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.ttl -= dt

    @property
    def alive(self) -> bool:
        return self.ttl > 0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position.x - self.radius), int(self.position.y - self.radius), self.radius * 2, self.radius * 2)

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.circle(surface, self.color, (int(self.position.x), int(self.position.y)), self.radius)
        pygame.draw.circle(surface, (255, 245, 210), (int(self.position.x), int(self.position.y)), max(1, self.radius // 2))


class Ability:
    def __init__(self, name: str, cooldown: float) -> None:
        self.name = name
        self.cooldown = cooldown
        self.last_used = -cooldown

    def ready(self, now: float) -> bool:
        return now - self.last_used >= self.cooldown

    def cooldown_remaining(self, now: float) -> float:
        return max(0.0, self.cooldown - (now - self.last_used))

    def activate(self, user: Robot, target: Robot, projectiles: list[Projectile], now: float) -> str:
        raise NotImplementedError

    def mark_used(self, now: float) -> None:
        self.last_used = now


class PulseShot(Ability):
    def __init__(self) -> None:
        super().__init__("Pulse Shot", 1.0)
        self.speed = 520.0
        self.damage = 12.0
        self.range = 520.0

    def activate(self, user: Robot, target: Robot, projectiles: list[Projectile], now: float) -> str:
        direction = target.center - user.center
        if direction.length_squared() == 0:
            direction = pygame.Vector2(1, 0)
        direction = direction.normalize()
        projectile = Projectile(
            position=pygame.Vector2(user.center),
            velocity=direction * self.speed,
            damage=self.damage,
            radius=6,
            color=(255, 208, 92),
            owner_name=user.name,
        )
        projectiles.append(projectile)
        self.mark_used(now)
        return f"{user.name} fires {self.name}."


class Dash(Ability):
    def __init__(self) -> None:
        super().__init__("Dash", 2.3)
        self.duration = 0.22
        self.multiplier = 3.1
        self.distance = 180.0

    def activate(self, user: Robot, target: Robot, projectiles: list[Projectile], now: float) -> str:
        direction = target.center - user.center
        if direction.length_squared() == 0:
            direction = pygame.Vector2(1, 0)
        user.start_dash(direction.normalize(), self.duration, self.multiplier)
        self.mark_used(now)
        return f"{user.name} dashes forward."


class ShieldBurst(Ability):
    def __init__(self) -> None:
        super().__init__("Shield Burst", 4.0)
        self.shield_amount = 22.0
        self.duration = 3.0

    def activate(self, user: Robot, target: Robot, projectiles: list[Projectile], now: float) -> str:
        user.add_shield(self.shield_amount, self.duration)
        self.mark_used(now)
        return f"{user.name} activates {self.name}."


class RepairNanites(Ability):
    def __init__(self) -> None:
        super().__init__("Repair Nanites", 5.0)
        self.heal_amount = 18.0

    def activate(self, user: Robot, target: Robot, projectiles: list[Projectile], now: float) -> str:
        user.heal(self.heal_amount)
        self.mark_used(now)
        return f"{user.name} triggers {self.name}."
