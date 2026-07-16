from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

import pygame

from .robot import Robot


class AIState(Enum):
    ASSESS = auto()
    APPROACH = auto()
    ATTACK = auto()
    EVADE = auto()
    RETREAT = auto()
    USE_ABILITY = auto()


@dataclass
class RobotCommand:
    move: pygame.Vector2
    ability_name: str | None = None
    basic_attack: bool = False
    state: AIState = AIState.ASSESS


class AIController:
    def __init__(self) -> None:
        self.state = AIState.ASSESS

    def decide(self, robot: Robot, enemy: Robot, now: float) -> RobotCommand:
        distance = robot.distance_to(enemy)
        health_ratio = robot.health / robot.max_health if robot.health else 0.0
        low_health = health_ratio < 0.35
        desperate = health_ratio < 0.18

        pulse = robot.ability("Pulse Shot")
        dash = robot.ability("Dash")
        shield = robot.ability("Shield Burst")
        repair = robot.ability("Repair Nanites")

        if desperate and repair and repair.ready(now):
            self.state = AIState.USE_ABILITY
            return RobotCommand(move=pygame.Vector2(), ability_name=repair.name, state=self.state)

        if low_health and shield and shield.ready(now):
            self.state = AIState.USE_ABILITY
            return RobotCommand(move=pygame.Vector2(), ability_name=shield.name, state=self.state)

        if low_health and dash and dash.ready(now):
            self.state = AIState.EVADE
            away = robot.center - enemy.center
            if away.length_squared() == 0:
                away = pygame.Vector2(1, 0)
            return RobotCommand(move=away.normalize(), ability_name=dash.name, state=self.state)

        if pulse and pulse.ready(now) and distance <= pulse.range:
            self.state = AIState.ATTACK
            return RobotCommand(move=pygame.Vector2(), ability_name=pulse.name, state=self.state)

        if distance <= robot.attack_range:
            self.state = AIState.ATTACK
            return RobotCommand(move=pygame.Vector2(), basic_attack=True, state=self.state)

        if dash and dash.ready(now) and distance > 280:
            self.state = AIState.USE_ABILITY
            return RobotCommand(move=pygame.Vector2(), ability_name=dash.name, state=self.state)

        self.state = AIState.APPROACH
        move = enemy.center - robot.center
        if move.length_squared() == 0:
            move = pygame.Vector2(1, 0)
        return RobotCommand(move=move.normalize(), state=self.state)
