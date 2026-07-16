from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import random

import pygame

from .config import (
    ARENA_BORDER,
    ARENA_FILL,
    ARENA_RECT,
    BACKGROUND_BOTTOM,
    BACKGROUND_TOP,
    FPS,
    GRID_COLOR,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from .robot import Robot


TEXTURE_ROOT = Path(__file__).resolve().parents[1] / "textures"
SOUND_ROOT = Path(__file__).resolve().parents[1] / "sounds"
WEAPON_SMOOTHING = 8.0
MELEE_SWING_TIME = 0.24
WEAPON_PICKUP_RENDER_SCALE = 2.4
MELEE_REACH = 140.0
MELEE_ANGLE = 95.0


WEAPON_CONFIG = {
    "pistol": {"cooldown": 1.0, "damage": 12.0, "speed": 240.0, "burst": 1, "spread": 0.0},
    "ak47": {"cooldown": 1.2, "damage": 8.0, "speed": 280.0, "burst": 3, "spread": 0.0},
    "shotgun": {"cooldown": 1.4, "damage": 9.0, "speed": 260.0},
    "knife": {"cooldown": 0.7, "damage": 18.0, "radius": 132.0},
}

POWERUP_CONFIG = {
    "shield": {"texture": "shield.png"},
    "health": {"texture": "health.png"},
    "speed": {"texture": "speedboost.png"},
}

WEAPON_PICKUP_CONFIG = {
    "pistol": {"texture": "handgun.png"},
    "ak47": {"texture": "ak47.png"},
    "shotgun": {"texture": "shotgun.png"},
    "knife": {"texture": "knife.png"},
}

WEAPON_DRAW_SIZES = {
    "pistol": (92, 58),
    "ak47": (112, 52),
    "shotgun": (112, 52),
    "knife": (72, 72),
}

PICKUP_DRAW_SIZES = {
    "pistol": (252, 168),
    "ak47": (276, 132),
    "shotgun": (276, 132),
    "knife": (198, 198),
    "shield": (156, 156),
    "health": (156, 156),
    "speed": (156, 156),
}


def load_texture(filename: str, size: tuple[int, int]) -> pygame.Surface:
    path = TEXTURE_ROOT / filename
    if path.exists():
        image = pygame.image.load(str(path))
    else:
        image = pygame.Surface(size, pygame.SRCALPHA)
        image.fill((240, 240, 240, 255))
    if pygame.display.get_surface() is not None:
        image = image.convert_alpha()
    
    bbox = image.get_bounding_rect()
    if bbox.width > 0 and bbox.height > 0:
        image = image.subsurface(bbox)

    orig_w, orig_h = image.get_size()
    target_w, target_h = size
    
    scale = min(target_w / orig_w, target_h / orig_h)
    new_w = max(1, int(orig_w * scale))
    new_h = max(1, int(orig_h * scale))
    
    scaled_image = pygame.transform.smoothscale(image, (new_w, new_h))
    
    final_image = pygame.Surface(size, pygame.SRCALPHA)
    x = (target_w - new_w) // 2
    y = (target_h - new_h) // 2
    final_image.blit(scaled_image, (x, y))
    
    return final_image


@dataclass
class Projectile:
    position: pygame.Vector2
    velocity: pygame.Vector2
    team: int
    owner_name: str
    radius: int = 7
    damage: float = 12.0
    ttl: float = 2.0

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.ttl -= dt

    @property
    def alive(self) -> bool:
        return self.ttl > 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(
            int(self.position.x - self.radius),
            int(self.position.y - self.radius),
            self.radius * 2,
            self.radius * 2,
        )


@dataclass
class Pickup:
    kind: str
    position: pygame.Vector2
    ttl: float = 16.0
    size: int = 24

    def update(self, dt: float) -> None:
        self.ttl -= dt

    @property
    def alive(self) -> bool:
        return self.ttl > 0.0

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.position.x), int(self.position.y), self.size, self.size)


class BattleState:
    def __init__(self) -> None:
        self.arena = pygame.Rect(*ARENA_RECT)
        self.robots = self._create_robots()
        self.projectiles: list[Projectile] = []
        self.pickups: list[Pickup] = []
        self.weapon_textures = self._load_weapon_textures()
        self.pickup_textures = self._load_pickup_textures()
        self.shot_sound = self._load_sound("warfare_gunshot_exterior_001.mp3", 0.35)
        self.slash_sound = self._load_sound("zapsplat_warfare_knife_blade_draw_006_23991.mp3", 0.5)
        self.damage_sound = self._load_sound(
            "zapsplat_multimedia_game_sound_arcade_explosion_bomb_small_light_minimal_damage_114953.mp3",
            0.45,
        )
        self.pickup_sound = self._load_sound("pickedupitem", 0.5)
        self.bounce_sound = self._load_sound("wallbounce", 0.4)
        self.game_over_timer = 0.0
        self.victory_particles: list[dict] = []
        self.victory_spawned = False
        self.finished = False
        self.winner: str | None = None
        self.pickup_spawn_timer = 1.2
        self.face_textures: dict[str, pygame.Surface | None] = {}

    def _create_robots(self) -> list[Robot]:
        return [
            Robot(
                name="Aegis",
                color=(255, 120, 130),
                position=pygame.Vector2(220, 220),
                size=(112, 112),
                team=1,
                speed=400,
                max_health=100,
                health=100,
                velocity=self._random_velocity(),
            ),
            Robot(
                name="Nova",
                color=(255, 165, 105),
                position=pygame.Vector2(220, 980),
                size=(112, 112),
                team=2,
                speed=400,
                max_health=100,
                health=100,
                velocity=self._random_velocity(),
            ),
        ]

    def _random_velocity(self) -> pygame.Vector2:
        direction = pygame.Vector2(random.choice((-1, 1)), random.choice((-1, 1)))
        direction.normalize_ip()
        return direction * random.uniform(190, 280)

    def _load_weapon_textures(self) -> dict[str, pygame.Surface]:
        return {
            kind: load_texture(config["texture"], WEAPON_DRAW_SIZES[kind])
            for kind, config in WEAPON_PICKUP_CONFIG.items()
        }

    def _load_pickup_textures(self) -> dict[str, pygame.Surface]:
        textures: dict[str, pygame.Surface] = {}
        for kind, config in POWERUP_CONFIG.items():
            textures[kind] = load_texture(config["texture"], PICKUP_DRAW_SIZES[kind])
        return textures

    def _load_sound(self, filename: str, volume: float) -> pygame.mixer.Sound | None:
        path = SOUND_ROOT / filename
        if not path.exists() or pygame.mixer.get_init() is None:
            return None
        try:
            sound = pygame.mixer.Sound(str(path))
            sound.set_volume(volume)
            return sound
        except pygame.error:
            return None

    def _play_sound(self, sound: pygame.mixer.Sound | None) -> None:
        if sound is None:
            return
        try:
            sound.play()
        except pygame.error:
            pass

    def restart(self) -> None:
        self.__init__()

    def update(self, dt: float) -> None:
        if self.finished:
            self.game_over_timer += dt
            if not self.victory_spawned:
                self.victory_spawned = True
                for _ in range(120):
                    angle = random.uniform(0, 2 * math.pi)
                    speed = random.uniform(120, 500)
                    self.victory_particles.append({
                        "pos": pygame.Vector2(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20),
                        "vel": pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed - 120),
                        "color": random.choice([(255, 215, 0), (255, 69, 0), (0, 191, 255), (50, 205, 50), (238, 130, 238), (255, 105, 180)]),
                        "size": random.uniform(4, 9),
                        "life": random.uniform(1.2, 2.2)
                    })
            
            for p in self.victory_particles:
                p["pos"] += p["vel"] * dt
                p["vel"].y += 180.0 * dt
                p["vel"].x *= 0.98
                p["life"] -= dt * 0.55
            self.victory_particles = [p for p in self.victory_particles if p["life"] > 0]
            
            if len(self.victory_particles) < 140:
                for _ in range(2):
                    self.victory_particles.append({
                        "pos": pygame.Vector2(random.uniform(0, SCREEN_WIDTH), -10),
                        "vel": pygame.Vector2(random.uniform(-40, 40), random.uniform(90, 190)),
                        "color": random.choice([(255, 215, 0), (255, 69, 0), (0, 191, 255), (50, 205, 50), (238, 130, 238), (255, 105, 180)]),
                        "size": random.uniform(5, 10),
                        "life": 1.5
                    })
            return

        self._spawn_pickups(dt)

        for pickup in self.pickups:
            pickup.update(dt)
        self.pickups = [pickup for pickup in self.pickups if pickup.alive]

        for robot in self.robots:
            robot.update(dt)
            
            # Update burst fire if active
            if robot.alive and robot.burst_bullets_left > 0:
                if robot.weapon_kind != "ak47":
                    robot.burst_bullets_left = 0
                    robot.burst_timer = 0.0
                else:
                    robot.burst_timer -= dt
                    if robot.burst_timer <= 0.0:
                        weapon = WEAPON_CONFIG["ak47"]
                        spread_angle = random.uniform(-4.0, 4.0)
                        shot_direction = robot.burst_direction.rotate(spread_angle)
                        
                        self.projectiles.append(
                            Projectile(
                                position=pygame.Vector2(robot.center + self._weapon_muzzle_offset(robot) + shot_direction * 10.0),
                                velocity=shot_direction * float(weapon["speed"]),
                                team=robot.team,
                                owner_name=robot.name,
                                radius=4,
                                damage=float(weapon["damage"]),
                            )
                        )
                        robot.burst_bullets_left -= 1
                        if robot.burst_bullets_left > 0:
                            robot.burst_timer = 0.1  # 0.1s delay between bullets
                        else:
                            robot.burst_timer = 0.0

            self._bounce_walls(robot)
            self._track_closest_enemy(robot)
            self._smooth_weapon_angle(robot, dt)

        self._collect_pickups()
        self._update_melee_attacks()
        self._shoot()
        self._update_projectiles(dt)
        self._bounce_robots()
        self._check_match_end()

    def _smooth_weapon_angle(self, robot: Robot, dt: float) -> None:
        target_angle = -math.degrees(math.atan2(robot.aim_direction.y, robot.aim_direction.x))
        delta = (target_angle - robot.weapon_angle + 180.0) % 360.0 - 180.0
        robot.set_weapon_angle(robot.weapon_angle + delta * min(1.0, dt * WEAPON_SMOOTHING))

    def _track_closest_enemy(self, robot: Robot) -> None:
        target = self._closest_enemy(robot)
        if target is None:
            return
        robot.set_aim(target.center - robot.center)

    def _spawn_pickups(self, dt: float) -> None:
        self.pickup_spawn_timer -= dt
        while self.pickup_spawn_timer <= 0.0 and len(self.pickups) < 8:
            self.pickups.append(self._random_pickup())
            self.pickup_spawn_timer += random.uniform(1.6, 3.2)

    def _random_pickup(self) -> Pickup:
        kind = random.choices(
            ["ak47", "shotgun", "pistol", "shield", "health", "speed"],
            weights=[1, 1, 1, 1, 1, 1],
            k=1,
        )[0]

        padding = 26
        size = 192
        for _ in range(20):
            x = random.randint(self.arena.left + padding, self.arena.right - padding - size)
            y = random.randint(self.arena.top + padding, self.arena.bottom - padding - size)
            pickup = Pickup(kind=kind, position=pygame.Vector2(x, y), size=size)
            if not any(pickup.rect.colliderect(robot.rect) for robot in self.robots):
                return pickup
        return Pickup(kind=kind, position=pygame.Vector2(self.arena.centerx - size / 2, self.arena.centery - size / 2), size=size)

    def _collect_pickups(self) -> None:
        remaining: list[Pickup] = []
        for pickup in self.pickups:
            collected = False
            for robot in self.robots:
                if not robot.alive:
                    continue
                if robot.rect.colliderect(pickup.rect):
                    self._apply_pickup(robot, pickup)
                    collected = True
                    break
            if not collected:
                remaining.append(pickup)
        self.pickups = remaining

    def _apply_pickup(self, robot: Robot, pickup: Pickup) -> None:
        self._play_sound(self.pickup_sound)
        if pickup.kind in WEAPON_PICKUP_CONFIG:
            robot.set_weapon(pickup.kind)
            robot.shoot_timer = 0.0
            return

        if pickup.kind == "shield":
            robot.add_shield(30.0, 5.0)
        elif pickup.kind == "health":
            robot.heal(28.0)
        elif pickup.kind == "speed":
            robot.add_speed_boost(1.45, 4.0)

    def _shoot(self) -> None:
        for robot in self.robots:
            if not robot.ready_to_shoot():
                continue

            target = self._closest_enemy(robot)
            if target is None:
                continue

            weapon = WEAPON_CONFIG.get(robot.weapon_kind, WEAPON_CONFIG["pistol"])
            if robot.weapon_kind == "knife":
                self._play_sound(self.slash_sound)
                robot.swing_timer = MELEE_SWING_TIME
                robot.melee_hits.clear()
                robot.mark_shot(weapon["cooldown"])
                self._consume_weapon_use(robot)
                continue

            self._play_sound(self.shot_sound)
            direction = target.center - robot.center
            if direction.length_squared() == 0.0:
                direction = pygame.Vector2(1, 0)
            direction = direction.normalize()
            robot.set_aim(direction)

            speed = float(weapon["speed"])
            damage = float(weapon["damage"])
            muzzle_position = robot.center + self._weapon_muzzle_offset(robot) + direction * 10.0

            if robot.weapon_kind == "ak47":
                # Start sequential burst fire
                robot.burst_bullets_left = int(weapon.get("burst", 3))
                robot.burst_timer = 0.0
                robot.burst_direction = pygame.Vector2(direction)
            elif robot.weapon_kind == "shotgun":
                # Simultaneous spread fire
                spread = 20.0  # degrees total spread
                bullets = 5
                step = spread / (bullets - 1)
                for i in range(bullets):
                    offset = -spread / 2 + step * i
                    shot_direction = direction.rotate(offset)
                    self.projectiles.append(
                        Projectile(
                            position=pygame.Vector2(robot.center + self._weapon_muzzle_offset(robot) + shot_direction * 10.0),
                            velocity=shot_direction * speed,
                            team=robot.team,
                            owner_name=robot.name,
                            radius=4,
                            damage=damage,
                        )
                    )
            else:
                # Default single shot (pistol, etc.)
                self.projectiles.append(
                    Projectile(
                        position=pygame.Vector2(muzzle_position),
                        velocity=direction * speed,
                        team=robot.team,
                        owner_name=robot.name,
                        damage=damage,
                    )
                )

            robot.mark_shot(float(weapon["cooldown"]))
            self._consume_weapon_use(robot)

    def _consume_weapon_use(self, robot: Robot) -> None:
        if robot.weapon_kind == "knife" or robot.weapon_uses_remaining is None:
            return

        robot.weapon_uses_remaining -= 1
        if robot.weapon_uses_remaining <= 0:
            robot.set_weapon("knife")

    def _update_melee_attacks(self) -> None:
        weapon = WEAPON_CONFIG["knife"]
        for robot in self.robots:
            if not robot.alive or robot.weapon_kind != "knife" or robot.swing_timer <= 0.0:
                continue

            direction = robot.aim_direction
            max_distance = max(weapon["radius"], MELEE_REACH)
            max_sideways = robot.size[0] * 0.62
            for enemy in self.robots:
                if not enemy.alive or enemy.team == robot.team or enemy.name in robot.melee_hits:
                    continue

                vector = enemy.center - robot.center
                if vector.length_squared() == 0.0:
                    continue

                forward = vector.dot(direction)
                if forward <= 0.0 or forward > max_distance:
                    continue

                sideways = abs(direction.x * vector.y - direction.y * vector.x)
                if sideways <= max_sideways and enemy.take_damage(weapon["damage"]):
                    robot.melee_hits.add(enemy.name)
                    self._play_sound(self.damage_sound)

    def _melee_attack(self, robot: Robot, radius: float, damage: float) -> None:
        direction = robot.aim_direction
        max_distance = max(radius, MELEE_REACH)
        max_sideways = robot.size[0] * 0.62
        for enemy in self.robots:
            if not enemy.alive or enemy.team == robot.team:
                continue
            vector = enemy.center - robot.center
            if vector.length_squared() == 0.0:
                continue
            forward = vector.dot(direction)
            if forward <= 0.0 or forward > max_distance:
                continue
            sideways = abs(direction.x * vector.y - direction.y * vector.x)
            if sideways <= max_sideways and enemy.take_damage(damage):
                self._play_sound(self.damage_sound)

    def _closest_enemy(self, robot: Robot) -> Robot | None:
        enemies = [candidate for candidate in self.robots if candidate.alive and candidate.team != robot.team]
        if not enemies:
            return None
        return min(enemies, key=lambda candidate: robot.center.distance_to(candidate.center))

    def _update_projectiles(self, dt: float) -> None:
        alive_projectiles: list[Projectile] = []
        for projectile in self.projectiles:
            projectile.update(dt)
            if not projectile.alive:
                continue
            if not self.arena.colliderect(projectile.rect):
                continue

            hit = False
            for robot in self.robots:
                if not robot.alive or robot.team == projectile.team:
                    continue
                if projectile.rect.colliderect(robot.rect):
                    if robot.take_damage(projectile.damage):
                        self._play_sound(self.damage_sound)
                    hit = True
                    break
            if not hit:
                alive_projectiles.append(projectile)

        self.projectiles = alive_projectiles

    def _bounce_walls(self, robot: Robot) -> None:
        bounced = False
        if robot.position.x <= self.arena.left:
            robot.position.x = self.arena.left
            robot.velocity.x = abs(robot.velocity.x)
            bounced = True
        elif robot.position.x + robot.size[0] >= self.arena.right:
            robot.position.x = self.arena.right - robot.size[0]
            robot.velocity.x = -abs(robot.velocity.x)
            bounced = True

        if robot.position.y <= self.arena.top:
            robot.position.y = self.arena.top
            robot.velocity.y = abs(robot.velocity.y)
            bounced = True
        elif robot.position.y + robot.size[1] >= self.arena.bottom:
            robot.position.y = self.arena.bottom - robot.size[1]
            robot.velocity.y = -abs(robot.velocity.y)
            bounced = True

        if bounced:
            self._play_sound(self.bounce_sound)

    def _bounce_robots(self) -> None:
        for index, first in enumerate(self.robots):
            for second in self.robots[index + 1 :]:
                if not first.alive or not second.alive:
                    continue
                if not first.rect.colliderect(second.rect):
                    continue
                self._resolve_collision(first, second)

    def _resolve_collision(self, first: Robot, second: Robot) -> None:
        overlap_x = min(first.rect.right, second.rect.right) - max(first.rect.left, second.rect.left)
        overlap_y = min(first.rect.bottom, second.rect.bottom) - max(first.rect.top, second.rect.top)
        if overlap_x <= 0 or overlap_y <= 0:
            return

        if overlap_x < overlap_y:
            push = overlap_x / 2
            if first.center.x < second.center.x:
                first.position.x -= push
                second.position.x += push
            else:
                first.position.x += push
                second.position.x -= push
            first.velocity.x, second.velocity.x = -first.velocity.x, -second.velocity.x
        else:
            push = overlap_y / 2
            if first.center.y < second.center.y:
                first.position.y -= push
                second.position.y += push
            else:
                first.position.y += push
                second.position.y -= push
            first.velocity.y, second.velocity.y = -first.velocity.y, -second.velocity.y

        first.clamp_to(self.arena)
        second.clamp_to(self.arena)
        self._play_sound(self.bounce_sound)

    def _check_match_end(self) -> None:
        alive = [robot for robot in self.robots if robot.alive]
        if len(alive) <= 1:
            self.finished = True
            self.winner = alive[0].name if alive else None
            return

        teams_alive = {robot.team for robot in alive}
        if len(teams_alive) <= 1:
            team = alive[0].team
            self.finished = True
            self.winner = f"Team {team + 1}"

    def draw(self, surface: pygame.Surface, font: pygame.font.Font, small_font: pygame.font.Font) -> None:
        self._draw_background(surface)
        self._draw_arena(surface)
        self._draw_pickups(surface)
        for projectile in self.projectiles:
            pygame.draw.circle(surface, (245, 245, 245), (int(projectile.position.x), int(projectile.position.y)), projectile.radius)
        for robot in self.robots:
            self._draw_robot(surface, robot, small_font)
        self._draw_health_bars(surface, small_font)
        if self.finished:
            self._draw_game_over(surface, font, small_font)

    def _draw_background(self, surface: pygame.Surface) -> None:
        for y in range(SCREEN_HEIGHT):
            ratio = y / max(1, SCREEN_HEIGHT - 1)
            r = int(BACKGROUND_TOP[0] * (1 - ratio) + BACKGROUND_BOTTOM[0] * ratio)
            g = int(BACKGROUND_TOP[1] * (1 - ratio) + BACKGROUND_BOTTOM[1] * ratio)
            b = int(BACKGROUND_TOP[2] * (1 - ratio) + BACKGROUND_BOTTOM[2] * ratio)
            pygame.draw.line(surface, (r, g, b), (0, y), (SCREEN_WIDTH, y))

    def _draw_arena(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, ARENA_FILL, self.arena)
        pygame.draw.rect(surface, ARENA_BORDER, self.arena, width=2)

    def _draw_pickups(self, surface: pygame.Surface) -> None:
        for pickup in self.pickups:
            if pickup.kind in WEAPON_PICKUP_CONFIG:
                texture = self.weapon_textures.get(pickup.kind, self.weapon_textures["pistol"])
                rendered = pygame.transform.rotozoom(texture, 0.0, WEAPON_PICKUP_RENDER_SCALE)
            else:
                texture = self.pickup_textures[pickup.kind]
                rendered = texture
            surface.blit(rendered, rendered.get_rect(center=pickup.rect.center))

    def _draw_robot(self, surface: pygame.Surface, robot: Robot, small_font: pygame.font.Font) -> None:
        face_img = None
        if robot.face_image_path:
            if robot.face_image_path not in self.face_textures:
                path = Path(robot.face_image_path)
                if path.exists() and path.is_file():
                    try:
                        img = pygame.image.load(str(path))
                        if pygame.display.get_surface() is not None:
                            img = img.convert_alpha()
                        img = pygame.transform.smoothscale(img, robot.size)
                        self.face_textures[robot.face_image_path] = img
                    except pygame.error:
                        self.face_textures[robot.face_image_path] = None
                else:
                    self.face_textures[robot.face_image_path] = None
            face_img = self.face_textures[robot.face_image_path]

        if face_img is not None:
            surface.blit(face_img, robot.rect)
        else:
            pygame.draw.rect(surface, robot.color, robot.rect)

        pygame.draw.rect(surface, (245, 248, 255), robot.rect, width=2)
        self._draw_held_weapon(surface, robot)

        eye_color = (30, 30, 30)
        eye_radius = max(4, robot.size[0] // 22)
        eye_offset_x = robot.size[0] // 6
        eye_offset_y = robot.size[1] // 8
        if robot.hit_timer > 0.0:
            pygame.draw.line(
                surface,
                eye_color,
                (robot.rect.centerx - eye_offset_x - 6, robot.rect.centery - eye_offset_y - 6),
                (robot.rect.centerx - eye_offset_x + 2, robot.rect.centery - eye_offset_y + 2),
                3,
            )
            pygame.draw.line(
                surface,
                eye_color,
                (robot.rect.centerx + eye_offset_x - 2, robot.rect.centery - eye_offset_y - 6),
                (robot.rect.centerx + eye_offset_x + 6, robot.rect.centery - eye_offset_y + 2),
                3,
            )
            pygame.draw.arc(
                surface,
                eye_color,
                pygame.Rect(robot.rect.centerx - 18, robot.rect.centery + robot.size[1] // 10, 36, 16),
                0.0,
                3.14,
                3,
            )
        else:
            pygame.draw.circle(surface, eye_color, (robot.rect.centerx - eye_offset_x, robot.rect.centery - eye_offset_y), eye_radius)
            pygame.draw.circle(surface, eye_color, (robot.rect.centerx + eye_offset_x, robot.rect.centery - eye_offset_y), eye_radius)
            pygame.draw.arc(
                surface,
                eye_color,
                pygame.Rect(robot.rect.centerx - 20, robot.rect.centery + robot.size[1] // 12, 40, 16),
                3.35,
                6.1,
                3,
            )

    def _draw_held_weapon(self, surface: pygame.Surface, robot: Robot) -> None:
        texture = self.weapon_textures.get(robot.weapon_kind, self.weapon_textures["pistol"])
        rotated = pygame.transform.rotozoom(texture, robot.weapon_angle, 2.0)
        offset = self._weapon_muzzle_offset(robot)
        if robot.weapon_kind == "knife":
            offset = robot.aim_direction * (robot.size[0] * 0.48)
        weapon_center = robot.center + offset
        surface.blit(rotated, rotated.get_rect(center=(int(weapon_center.x), int(weapon_center.y))))
        if robot.weapon_kind == "knife" and robot.swing_timer > 0.0:
            swing_progress = 1.0 - (robot.swing_timer / MELEE_SWING_TIME)
            swing_radius = robot.size[0] * (1.1 + swing_progress * 0.5)
            swing_rect = pygame.Rect(0, 0, swing_radius * 2, swing_radius * 2)
            swing_rect.center = robot.center
            start = math.radians(robot.weapon_angle - 75.0 + swing_progress * 100.0)
            end = math.radians(robot.weapon_angle + 30.0 + swing_progress * 100.0)
            pygame.draw.arc(surface, (255, 220, 120), swing_rect, start, end, 8)

    def _weapon_muzzle_offset(self, robot: Robot) -> pygame.Vector2:
        if robot.weapon_kind in ("ak47", "shotgun"):
            return robot.aim_direction * (robot.size[0] * 0.92)
        return robot.aim_direction * (robot.size[0] * 0.82)

    def _draw_health_bars(self, surface: pygame.Surface, small_font: pygame.font.Font) -> None:
        if len(self.robots) < 2:
            return

        aegis = self.robots[0]
        nova = self.robots[1]

        hud_bg = pygame.Surface((SCREEN_WIDTH, 96), pygame.SRCALPHA)
        hud_bg.fill((12, 14, 20, 180))
        pygame.draw.line(hud_bg, (40, 48, 64), (0, 95), (SCREEN_WIDTH, 95), 1)
        surface.blit(hud_bg, (0, 0))

        aegis_health_ratio = max(0.0, aegis.health / aegis.max_health) if aegis.alive else 0.0
        aegis_weapon_text = aegis.weapon_kind.upper()
        if aegis.weapon_uses_remaining is not None:
            aegis_weapon_text += f" ({aegis.weapon_uses_remaining})"
        else:
            aegis_weapon_text += " (INF)"
        
        aegis_info = small_font.render(f"AEGIS  |  {aegis_weapon_text}", True, (240, 244, 250))
        surface.blit(aegis_info, (48, 16))

        pygame.draw.rect(surface, (30, 34, 46), (48, 46, 400, 22), border_radius=6)
        if aegis_health_ratio > 0.0:
            aegis_color = (76, 216, 120) if aegis_health_ratio > 0.35 else (229, 86, 86)
            pygame.draw.rect(surface, aegis_color, (48, 46, int(400 * aegis_health_ratio), 22), border_radius=6)
        if aegis.shield > 0.0:
            pygame.draw.rect(surface, (81, 169, 255), (45, 43, 406, 28), width=3, border_radius=8)

        nova_health_ratio = max(0.0, nova.health / nova.max_health) if nova.alive else 0.0
        nova_weapon_text = nova.weapon_kind.upper()
        if nova.weapon_uses_remaining is not None:
            nova_weapon_text += f" ({nova.weapon_uses_remaining})"
        else:
            nova_weapon_text += " (INF)"
        
        nova_info = small_font.render(f"{nova_weapon_text}  |  NOVA", True, (240, 244, 250))
        nova_info_rect = nova_info.get_rect(right=SCREEN_WIDTH - 48, top=16)
        surface.blit(nova_info, nova_info_rect)

        pygame.draw.rect(surface, (30, 34, 46), (SCREEN_WIDTH - 48 - 400, 46, 400, 22), border_radius=6)
        if nova_health_ratio > 0.0:
            nova_color = (76, 216, 120) if nova_health_ratio > 0.35 else (229, 86, 86)
            pygame.draw.rect(surface, nova_color, (SCREEN_WIDTH - 48 - 400, 46, int(400 * nova_health_ratio), 22), border_radius=6)
        if nova.shield > 0.0:
            pygame.draw.rect(surface, (81, 169, 255), (SCREEN_WIDTH - 48 - 400 - 3, 43, 406, 28), width=3, border_radius=8)

    def _draw_game_over(self, surface: pygame.Surface, font: pygame.font.Font, small_font: pygame.font.Font) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((8, 10, 16, 200))
        surface.blit(overlay, (0, 0))

        for p in self.victory_particles:
            pygame.draw.circle(surface, p["color"], (int(p["pos"].x), int(p["pos"].y)), int(p["size"]))

        banner_y = SCREEN_HEIGHT // 2 - 80
        banner_h = 160
        banner_surf = pygame.Surface((SCREEN_WIDTH, banner_h), pygame.SRCALPHA)
        banner_surf.fill((16, 20, 30, 230))
        pygame.draw.line(banner_surf, (255, 215, 0), (0, 0), (SCREEN_WIDTH, 0), 3)
        pygame.draw.line(banner_surf, (255, 215, 0), (0, banner_h - 1), (SCREEN_WIDTH, banner_h - 1), 3)
        surface.blit(banner_surf, (0, banner_y))

        scale = 1.0 + 0.05 * math.sin(self.game_over_timer * 4.5)
        angle = 1.2 * math.sin(self.game_over_timer * 2.0)
        
        message = "MATCH DRAW" if self.winner is None else f"🏆 {self.winner.upper()} VICTORY 🏆"
        text = font.render(message, True, (255, 215, 0))
        
        rotated_text = pygame.transform.rotozoom(text, angle, scale)
        text_rect = rotated_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 15))
        surface.blit(rotated_text, text_rect)

        sub_alpha = int(127 + 128 * math.sin(self.game_over_timer * 3.5))
        sub = small_font.render("PRESS 'R' TO RESTART   |   'ESC' TO QUIT", True, (220, 226, 240))
        sub.set_alpha(max(10, sub_alpha))
        sub_box = sub.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 45))
        surface.blit(sub, sub_box)


class BattleApp:
    def __init__(self) -> None:
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            pass
        pygame.display.set_caption("Fighting Robots")
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial", 30, bold=True)
        self.small_font = pygame.font.SysFont("arial", 18)
        self.state = BattleState()

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                    self.state.restart()

            self.state.update(dt)
            self.state.draw(self.screen, self.font, self.small_font)
            pygame.display.flip()

        pygame.quit()
