"""
玩家角色 + 场上实体

实体层级：
  Entity          x, y, radius, alive, owner_id
  ├─ Damageable   take_damage(amount, dmg_type, source)
  │   ├─ Player
  │   ├─ Minion
  │   └─ Companion（后续扩展）
  ├─ Projectile   弹丸（不可受伤，只碰撞）
  ├─ Trap         陷阱（不可受伤，触碰触发）
  └─ Beacon       信标（不可受伤，计时消亡）

伤害类型常量（dmg_type）：
  DMG_NORMAL  普通伤害
  DMG_HEART   红桃咒语伤害（触发灼印）
  DMG_MINION  生物攻击伤害
  DMG_TRAP    陷阱伤害
  DMG_DOOM    终局压迫伤害
"""
import pygame
import math
from typing import Optional, Callable
from cards import DEFAULT_DECK, CARD_DEFS

# ── 伤害类型 ──────────────────────────────────────────────────────────────────
DMG_NORMAL = "normal"
DMG_HEART  = "heart"
DMG_MINION = "minion"
DMG_TRAP   = "trap"
DMG_DOOM   = "doom"

# ── 颜色 ──────────────────────────────────────────────────────────────────────
COLOR_P1         = (220, 80,  80)
COLOR_P2         = (80,  120, 220)
COLOR_MINION     = (180, 180, 60)
COLOR_TRAP       = (255, 200, 40)   # 黄色警示
COLOR_PROJECTILE = (255, 200, 50)
COLOR_FROZEN     = (150, 220, 255)

# ── 尺寸常量 ──────────────────────────────────────────────────────────────────
PLAYER_RADIUS = 22
MINION_RADIUS = 16
TRAP_RADIUS   = 12
PROJ_RADIUS   = 6

MOVE_STEP_COST = 1
MOVE_SPEED     = 180   # px/s


# ══════════════════════════════════════════════════════════════════════════════
# 战斗反馈数据结构
# ══════════════════════════════════════════════════════════════════════════════

class FloatingText:
    """浮动文字：伤害数字、护盾吸收、提示等"""
    def __init__(self, x: float, y: float, text: str, color: tuple,
                 duration: float = 1.0, speed: float = 60):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.duration = duration
        self.timer = duration
        self.speed = speed
        self.alive = True

    def update(self, dt: float):
        self.timer -= dt
        self.y -= self.speed * dt
        if self.timer <= 0:
            self.alive = False

    @property
    def alpha(self) -> float:
        return max(0.0, min(1.0, self.timer / self.duration))


class StatusEffect:
    """状态效果定义：用于渲染图标"""
    SHIELD = "shield"
    SLOW = "slow"
    BURN_MARK = "burn_mark"
    HUNT_MARK = "hunt_mark"
    FROZEN = "frozen"
    CAST_HASTE = "cast_haste"
    COUNTER = "counter"
    ECHO = "echo"
    IRON_BADGE = "iron_badge"
    CROWN = "crown"
    SMOKE = "smoke"
    AMPLIFIER = "amplifier"

    STATUS_INFO = {
        SHIELD:      {"icon": "🛡", "color": (0, 220, 220), "name": "护盾"},
        SLOW:        {"icon": "❄", "color": (100, 180, 255), "name": "减速"},
        BURN_MARK:   {"icon": "🔥", "color": (255, 100, 50), "name": "灼印"},
        HUNT_MARK:   {"icon": "🎯", "color": (255, 80, 80), "name": "猎印"},
        FROZEN:      {"icon": "🧊", "color": (150, 220, 255), "name": "冻结"},
        CAST_HASTE:  {"icon": "⚡", "color": (255, 220, 80), "name": "轻刃"},
        COUNTER:     {"icon": "🔄", "color": (200, 100, 255), "name": "反伤"},
        ECHO:        {"icon": "📢", "color": (255, 150, 100), "name": "回响"},
        IRON_BADGE:  {"icon": "🛡", "color": (180, 160, 100), "name": "铁阵"},
        CROWN:       {"icon": "👑", "color": (255, 200, 50), "name": "王冠"},
        SMOKE:       {"icon": "💨", "color": (150, 150, 150), "name": "烟幕"},
        AMPLIFIER:   {"icon": "🔌", "color": (100, 200, 150), "name": "增幅"},
    }


# ══════════════════════════════════════════════════════════════════════════════
# PassiveDevice — 被动装置
# ══════════════════════════════════════════════════════════════════════════════

class PassiveDevice:
    """被动装置：一次性触发效果"""
    def __init__(self, device_id: str, name: str,
                 trigger_fn: Callable,
                 effect_fn: Callable):
        self.id = device_id
        self.name = name
        self.triggered = False
        self.trigger_fn = trigger_fn   # (player, game) -> bool
        self.effect_fn = effect_fn     # (player, game, *args) -> None


def make_emergency_shield() -> PassiveDevice:
    """紧急护幕：生命首次低于35%时获得250护盾"""
    return PassiveDevice(
        "emergency_shield", "紧急护幕",
        trigger_fn=lambda p, g: p.hp < p.max_hp * 0.35,
        effect_fn=lambda p, g, *a: p.apply_shield(250, 8.0),
    )


def make_first_strike() -> PassiveDevice:
    """先手供能：首次打出普通卡时该卡费用-1（在effective_cost中处理）"""
    return PassiveDevice(
        "first_strike", "先手供能",
        trigger_fn=lambda p, g: p.combo_count >= 1,
        effect_fn=lambda p, g, *a: None,   # 效果在effective_cost中处理
    )


def make_hatchery() -> PassiveDevice:
    """孵化槽：首次召唤黑桃单位时该单位+180生命"""
    return PassiveDevice(
        "hatchery", "孵化槽",
        trigger_fn=lambda p, g: True,   # 触发时机由_apply_passive_summon_bonus控制
        effect_fn=lambda p, g, minion=None: (
            setattr(minion, 'hp', minion.hp + 180) or
            setattr(minion, 'max_hp', minion.max_hp + 180)
        ) if minion else None,
    )


def make_gyro() -> PassiveDevice:
    """预判陀螺：首次使用梅花牌时立刻回复2步"""
    return PassiveDevice(
        "gyro", "预判陀螺",
        trigger_fn=lambda p, g: True,   # 触发时机由_trigger_club_passive控制
        effect_fn=lambda p, g, *a: setattr(p, 'steps', min(p.MAX_STEPS, p.steps + 2)),
    )


# ══════════════════════════════════════════════════════════════════════════════
# 基类
# ══════════════════════════════════════════════════════════════════════════════

class Entity:
    """所有场上对象的最小公共接口：位置、碰撞半径、存活标记、归属"""
    def __init__(self, x: float, y: float, radius: int, owner_id: int):
        self.x = float(x)
        self.y = float(y)
        self.radius = radius
        self.alive = True
        self.owner_id = owner_id


class Damageable(Entity):
    """可受伤实体：统一伤害入口，护盾先扣，hp 归零则死亡"""
    def __init__(self, x, y, radius, owner_id, hp: int):
        super().__init__(x, y, radius, owner_id)
        self.hp = float(hp)
        self.max_hp = float(hp)
        self.hit_flash_timer = 0.0   # 受伤闪白

    def take_damage(self, amount: float,
                    dmg_type: str = DMG_NORMAL,
                    source=None) -> float:
        """
        统一伤害入口。
        子类可 override 以插入护盾、灼印等逻辑。
        返回实际扣除的 hp 量（护盾吸收后）。
        """
        actual = max(0.0, float(amount))
        self.hp -= actual
        if self.hp <= 0:
            self.hp = 0.0
            self.alive = False
        if actual > 0:
            self.hit_flash_timer = 0.15
        return actual


# ══════════════════════════════════════════════════════════════════════════════
# 工具函数
# ══════════════════════════════════════════════════════════════════════════════

def _push_apart(entity: Entity, all_entities):
    """防止实体重叠"""
    for other in all_entities:
        if other is entity or not other.alive:
            continue
        dx = entity.x - other.x
        dy = entity.y - other.y
        dist = math.hypot(dx, dy)
        min_dist = entity.radius + other.radius
        if 0 < dist < min_dist:
            overlap = (min_dist - dist) / 2
            entity.x += (dx / dist) * overlap
            entity.y += (dy / dist) * overlap


# ══════════════════════════════════════════════════════════════════════════════
# 弹丸 / 陷阱 / 信标（不可受伤，继承 Entity）
# ══════════════════════════════════════════════════════════════════════════════

class Projectile(Entity):
    """弹丸：方向飞行，出界消亡"""
    def __init__(self, x, y, dx, dy, damage: float, owner_id: int,
                 dmg_type: str = DMG_HEART, speed: float = 420):
        super().__init__(x, y, PROJ_RADIUS, owner_id)
        self.dx, self.dy = dx, dy
        self.speed = speed
        self.damage = damage
        self.dmg_type = dmg_type

    def update(self, dt: float, bounds):
        self.x += self.dx * self.speed * dt
        self.y += self.dy * self.speed * dt
        w, h = bounds
        if self.x < 0 or self.x > w or self.y < 0 or self.y > h:
            self.alive = False

    def draw(self, surface):
        pygame.draw.circle(surface, COLOR_PROJECTILE,
                           (int(self.x), int(self.y)), self.radius)


class Trap(Entity):
    """陷阱：触碰触发，造成伤害+定身"""
    def __init__(self, x, y, owner_id: int,
                 damage: float = 90, freeze_duration: float = 1.2):
        super().__init__(x, y, TRAP_RADIUS, owner_id)
        self.damage = damage
        self.freeze_duration = freeze_duration

    def draw(self, surface):
        cx, cy = int(self.x), int(self.y)
        r = 15  # half-size of diamond (~30x30)
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        # 填充黄色菱形
        pygame.draw.polygon(surface, COLOR_TRAP, pts)
        # 深色边框
        pygame.draw.polygon(surface, (160, 100, 0), pts, 2)
        # 感叹号（深色，居中）
        pygame.draw.line(surface, (80, 50, 0), (cx, cy - 7), (cx, cy + 2), 3)
        pygame.draw.circle(surface, (80, 50, 0), (cx, cy + 6), 2)


class Beacon(Entity):
    """信标：计时消亡，换位锚点"""
    LIFETIME = 8.0

    def __init__(self, x, y, owner_id: int):
        super().__init__(x, y, 14, owner_id)
        self.timer = self.LIFETIME

    def update(self, dt: float):
        self.timer -= dt
        if self.timer <= 0:
            self.alive = False

    def draw(self, surface, font_small):
        cx, cy = int(self.x), int(self.y)
        color = (255, 220, 50) if self.owner_id == 1 else (100, 180, 255)
        pts = [(cx, cy - 18), (cx + 14, cy), (cx, cy + 18), (cx - 14, cy)]
        pygame.draw.polygon(surface, color, pts, 2)
        pygame.draw.circle(surface, color, (cx, cy), 4)
        t = font_small.render(f"{self.timer:.1f}", True, color)
        surface.blit(t, (cx - t.get_width() // 2, cy - 28))


# ══════════════════════════════════════════════════════════════════════════════
# Minion — 召唤生物
# ══════════════════════════════════════════════════════════════════════════════

class Minion(Damageable):
    def __init__(self, x, y, owner_id: int,
                 hp: int = 320, attack: int = 20,
                 speed: float = 60, radius: int = MINION_RADIUS,
                 attack_range: int = 50, attack_cooldown: float = 1.5,
                 stationary: bool = False):
        super().__init__(x, y, radius, owner_id, hp)
        self.attack = attack
        self.speed = speed
        self.attack_range = attack_range
        self.attack_cooldown = attack_cooldown
        self.attack_timer = 0.0
        self.stationary = stationary  # 炮口傀儡等定点单位
        # 消散效果
        self.death_timer = 0.0
        self.dying = False

    def update(self, dt: float, target, all_entities, projectile_list=None):
        if self.dying:
            self.death_timer -= dt
            if self.death_timer <= 0:
                self.alive = False
            return
        if not self.alive:
            return
        self.attack_timer = max(0.0, self.attack_timer - dt)
        if self.hit_flash_timer > 0:
            self.hit_flash_timer -= dt

        if not self.stationary:
            dx = target.x - self.x
            dy = target.y - self.y
            dist = math.hypot(dx, dy)
            if dist == 0:
                return
            if dist > self.attack_range + 5:
                self.x += (dx / dist) * self.speed * dt
                self.y += (dy / dist) * self.speed * dt
                _push_apart(self, all_entities)
            elif self.attack_timer <= 0:
                target.take_damage(self.attack, dmg_type=DMG_MINION, source=self)
                self.attack_timer = self.attack_cooldown
        else:
            # 定点炮台：发射弹丸
            if self.attack_timer <= 0 and projectile_list is not None:
                dx = target.x - self.x
                dy = target.y - self.y
                dist = math.hypot(dx, dy)
                if dist > 0:
                    proj = Projectile(self.x, self.y,
                                      dx / dist, dy / dist,
                                      damage=self.attack,
                                      owner_id=self.owner_id,
                                      dmg_type=DMG_MINION,
                                      speed=350)
                    projectile_list.append(proj)
                self.attack_timer = self.attack_cooldown

    def take_damage(self, amount: float, dmg_type: str = DMG_NORMAL, source=None) -> float:
        result = super().take_damage(amount, dmg_type, source)
        if not self.alive and not self.dying:
            # 触发消散效果
            self.dying = True
            self.alive = True   # 保持alive直到消散完成
            self.death_timer = 0.3
        return result

    def draw(self, surface):
        if self.dying:
            alpha = int(255 * (self.death_timer / 0.3))
            color = (min(255, COLOR_MINION[0] + 80),
                     min(255, COLOR_MINION[1] + 80),
                     min(255, COLOR_MINION[2] + 80))
        elif self.hit_flash_timer > 0:
            color = (255, 255, 255)
        else:
            color = COLOR_MINION
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)), self.radius)
        bar_w = self.radius * 2
        ratio = max(0.0, self.hp / self.max_hp)
        pygame.draw.rect(surface, (80, 80, 80),
                         (int(self.x) - self.radius, int(self.y) - self.radius - 8, bar_w, 5))
        pygame.draw.rect(surface, (100, 220, 100),
                         (int(self.x) - self.radius, int(self.y) - self.radius - 8,
                          int(bar_w * ratio), 5))


# ══════════════════════════════════════════════════════════════════════════════
# Companion — 伙伴单位（继承 Minion）
# ══════════════════════════════════════════════════════════════════════════════

COLOR_COMPANION_HEART = (255, 100, 160)   # 绯焰术士
COLOR_COMPANION_SPADE = (100, 200, 255)   # 钢鬃角王


class Companion(Minion):
    """伙伴单位：继承 Minion，有独特颜色和行为"""
    def __init__(self, x, y, owner_id: int, companion_id: str,
                 hp: int, attack: int, speed: float, radius: int,
                 attack_cooldown: float = 1.5, stationary: bool = False):
        super().__init__(x, y, owner_id, hp=hp, attack=attack, speed=speed,
                         radius=radius, attack_cooldown=attack_cooldown,
                         stationary=stationary)
        self.companion_id = companion_id
        # 按花色分配颜色
        from cards import COMPANION_DEFS, SUIT_HEART, SUIT_SPADE, SUIT_DIAMOND, SUIT_CLUB
        suit = COMPANION_DEFS[companion_id].suit if companion_id in COMPANION_DEFS else None
        if suit == SUIT_HEART:
            self.color = COLOR_COMPANION_HEART
        elif suit == SUIT_SPADE:
            self.color = COLOR_COMPANION_SPADE
        elif suit == SUIT_DIAMOND:
            self.color = (220, 200, 80)
        elif suit == SUIT_CLUB:
            self.color = (80, 200, 120)
        else:
            self.color = COLOR_COMPANION_SPADE

    def draw(self, surface):
        if self.dying:
            color = (min(255, self.color[0] + 60),
                     min(255, self.color[1] + 60),
                     min(255, self.color[2] + 60))
        elif self.hit_flash_timer > 0:
            color = (255, 255, 255)
        else:
            color = self.color
        # 伙伴用六边形区分
        cx, cy = int(self.x), int(self.y)
        r = self.radius
        pts = [(cx + int(r * math.cos(math.radians(60 * i - 30))),
                cy + int(r * math.sin(math.radians(60 * i - 30))))
               for i in range(6)]
        pygame.draw.polygon(surface, color, pts)
        pygame.draw.polygon(surface, (255, 255, 255), pts, 2)
        bar_w = self.radius * 2
        ratio = max(0.0, self.hp / self.max_hp)
        pygame.draw.rect(surface, (80, 80, 80),
                         (cx - self.radius, cy - self.radius - 8, bar_w, 5))
        pygame.draw.rect(surface, (220, 180, 60),
                         (cx - self.radius, cy - self.radius - 8,
                          int(bar_w * ratio), 5))


# ══════════════════════════════════════════════════════════════════════════════
# Player — 玩家角色
# ══════════════════════════════════════════════════════════════════════════════

class Player(Damageable):
    MAX_HP    = 3000
    MAX_MANA  = 10
    MAX_STEPS = 25
    INIT_MANA = 3
    INIT_STEPS = 20
    MANA_REGEN_INTERVAL  = 3.0
    STEPS_REGEN_INTERVAL = 1.5

    def __init__(self, player_id: int, x: float, y: float, color,
                 controls: dict, facing_right: bool = True,
                 deck: list[str] | None = None):
        super().__init__(x, y, PLAYER_RADIUS, player_id, self.MAX_HP)
        # owner_id 与 id 保持一致
        self.id = player_id
        self.color = color
        self.controls = controls
        self.facing_right = facing_right

        self.mana  = float(self.INIT_MANA)
        self.steps = float(self.INIT_STEPS)
        self._mana_timer  = 0.0
        self._steps_timer = 0.0

        # ── 状态系统 ──────────────────────────────────────
        self.frozen_timer    = 0.0

        self.shield          = 0.0
        self.shield_timer    = 0.0

        self.slow_ratio      = 0.0   # 0.0~1.0
        self.slow_timer      = 0.0

        self.burn_mark_timer = 0.0   # >0 = 有灼印

        # 减费 buff（回路增幅器等）
        self.discount_next_heart_spade = False
        self.discount_timer = 0.0
        self.amplifier_timer = 0.0   # 回路增幅器激活窗口

        # ── 各种 buff 状态 ────────────────────────────────
        self.hunt_mark_timer  = 0.0   # 追猎火印：>0时每次命中+25
        self.cast_haste_timer = 0.0   # 轻刃模组：下一张牌前摇-30%
        self.boot_charges     = 0     # 充能长靴：剩余返步次数
        self.saddle_buff      = False # 召唤鞍座：下一张黑桃+150hp+15atk
        self.counter_timer    = 0.0   # 反击棱镜：>0时首次受伤反射
        self.echo_timer       = 0.0   # 连发握把：下一张红桃追加60%复制
        self.iron_badge_timer = 0.0   # 铁阵徽章：生物+20%生命
        self.crown_timer      = 0.0   # 王冠机匣：资源回复
        self.crown_pulse      = 0.0   # 王冠机匣：脉冲计时
        self.smoke_timer      = 0.0   # 后撤烟幕：>0时有烟幕
        self.lure_buff        = False # 诱导布阵：下一张黑桃放置更远
        self.arc_buff         = False # 曲射站位：下一张红桃穿透
        self.shadow_dmg_bonus = 0.0   # 影步追身：下一次伤害+80
        self.next_dmg_bonus   = 0.0   # 通用：下一次伤害加成（影步用）

        # ── 手牌 / 施法 ───────────────────────────────────
        self.deck: list[str] = list(deck) if deck else list(DEFAULT_DECK)
        self._discard: list[str] = []   # 已打出的牌，用于循环洗牌
        self.hand: list[str] = []
        self._draw_to_full()

        self.casting: Optional[str] = None
        self.cast_timer = 0.0

        # 连携计数（本连段已出牌数，用于连携减费）
        self.combo_count = 0
        self._combo_reset_timer = 0.0   # 超过2秒无出牌则重置

        self.minions: list[Minion] = []

        # 普攻冷却
        self.atk_cooldown_timer = 0.0

        # 被动装置
        self.passive_devices: list = []   # PassiveDevice 列表，最多5个

        # 伙伴系统
        UNLOCK_TIMES = [20.0, 50.0, 90.0]
        self.companion_slots: list[dict] = [
            {"card_id": None, "unlocked": False, "used": False,
             "unlock_time": UNLOCK_TIMES[i]}
            for i in range(3)
        ]
        self.active_companion = None
        self.companion_cooldown = 0.0
        self._elapsed_ref = 0.0   # 由 Game 每帧更新，供 HUD 显示倒计时

        # 战斗反馈回调：用于记录伤害、护盾吸收等事件
        # 回调签名: callback(event_type: str, **kwargs)
        # event_type: "damage", "shield_absorb", "heal", "status_add", "status_remove"
        self.combat_callback = None

    # ── 资源回复 ──────────────────────────────────────────
    def update_resources(self, dt: float):
        # 费用
        self._mana_timer += dt
        if self._mana_timer >= self.MANA_REGEN_INTERVAL:
            self._mana_timer -= self.MANA_REGEN_INTERVAL
            self.mana = min(self.MAX_MANA, self.mana + 1)

        # 步数
        self._steps_timer += dt
        if self._steps_timer >= self.STEPS_REGEN_INTERVAL:
            self._steps_timer -= self.STEPS_REGEN_INTERVAL
            self.steps = min(self.MAX_STEPS, self.steps + 1)

        # 冻结
        if self.frozen_timer > 0:
            self.frozen_timer = max(0.0, self.frozen_timer - dt)

        # 护盾到期
        if self.shield_timer > 0:
            self.shield_timer -= dt
            if self.shield_timer <= 0:
                self.shield = 0.0
                self.shield_timer = 0.0

        # 减速到期
        if self.slow_timer > 0:
            self.slow_timer -= dt
            if self.slow_timer <= 0:
                self.slow_timer = 0.0
                self.slow_ratio = 0.0

        # 灼印到期
        if self.burn_mark_timer > 0:
            self.burn_mark_timer -= dt
            if self.burn_mark_timer <= 0:
                self.burn_mark_timer = 0.0

        # 减费 buff 到期
        if self.discount_timer > 0:
            self.discount_timer -= dt
            if self.discount_timer <= 0:
                self.discount_timer = 0.0
                self.discount_next_heart_spade = False

        # 回路增幅器窗口到期
        if self.amplifier_timer > 0:
            self.amplifier_timer -= dt
            if self.amplifier_timer <= 0:
                self.amplifier_timer = 0.0

        # 受伤闪白
        if self.hit_flash_timer > 0:
            self.hit_flash_timer -= dt

        # 连携重置（2秒无出牌）
        if self.combo_count > 0:
            self._combo_reset_timer += dt
            if self._combo_reset_timer >= 2.0:
                self.combo_count = 0
                self._combo_reset_timer = 0.0

        # 追猎火印
        if self.hunt_mark_timer > 0:
            self.hunt_mark_timer = max(0.0, self.hunt_mark_timer - dt)

        # 轻刃模组
        if self.cast_haste_timer > 0:
            self.cast_haste_timer = max(0.0, self.cast_haste_timer - dt)

        # 反击棱镜
        if self.counter_timer > 0:
            self.counter_timer = max(0.0, self.counter_timer - dt)

        # 连发握把
        if self.echo_timer > 0:
            self.echo_timer = max(0.0, self.echo_timer - dt)

        # 铁阵徽章
        if self.iron_badge_timer > 0:
            self.iron_badge_timer = max(0.0, self.iron_badge_timer - dt)

        # 王冠机匣：每3秒回复1费+2步，共9秒
        if self.crown_timer > 0:
            self.crown_timer = max(0.0, self.crown_timer - dt)
            self.crown_pulse += dt
            if self.crown_pulse >= 3.0:
                self.crown_pulse -= 3.0
                self.mana  = min(self.MAX_MANA,  self.mana  + 1)
                self.steps = min(self.MAX_STEPS, self.steps + 2)

        # 后撤烟幕
        if self.smoke_timer > 0:
            self.smoke_timer = max(0.0, self.smoke_timer - dt)

        # 普攻冷却
        if self.atk_cooldown_timer > 0:
            self.atk_cooldown_timer = max(0.0, self.atk_cooldown_timer - dt)

    # ── 移动 ──────────────────────────────────────────────
    def handle_movement(self, dt: float, bounds, all_entities):
        if self.frozen_timer > 0:
            return
        if self.steps <= 0:
            return

        keys = pygame.key.get_pressed()
        c = self.controls
        dx, dy = 0, 0
        if keys[c['up']]:    dy -= 1
        if keys[c['down']]:  dy += 1
        if keys[c['left']]:  dx -= 1
        if keys[c['right']]: dx += 1

        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            dx /= length
            dy /= length

            step_cost_rate = MOVE_STEP_COST / 0.3
            cost = step_cost_rate * dt
            actual_speed = MOVE_SPEED * (1.0 - self.slow_ratio)

            if self.steps >= cost:
                self.steps -= cost
                self.steps = max(0.0, self.steps)  # clamp against float underflow
                self.x += dx * actual_speed * dt
                self.y += dy * actual_speed * dt
                if dx > 0:
                    self.facing_right = True
                elif dx < 0:
                    self.facing_right = False
                # 充能长靴：每次移动返还1步（最多3次）
                if self.boot_charges > 0:
                    self._boot_move_accum = getattr(self, '_boot_move_accum', 0.0) + dt
                    if self._boot_move_accum >= 0.3:
                        self._boot_move_accum -= 0.3
                        self.boot_charges -= 1
                        self.steps = min(self.MAX_STEPS, self.steps + 1)

        w, h = bounds
        self.x = max(self.radius, min(w - self.radius, self.x))
        self.y = max(self.radius, min(h - self.radius, self.y))
        _push_apart(self, all_entities)

    # ── 手牌 ──────────────────────────────────────────────
    def _draw_to_full(self):
        while len(self.hand) < 5:
            if not self.deck:
                if not self._discard:
                    break  # 真的没牌了
                import random
                self.deck = self._discard[:]
                self._discard = []
                random.shuffle(self.deck)
            self.hand.append(self.deck.pop(0))

    def effective_cost(self, card_id: str) -> int:
        """计算卡牌实际费用（含连携/站场/buff减费）"""
        card = CARD_DEFS[card_id]
        cost = card.cost

        # 先手供能：首次出牌费用-1
        for device in self.passive_devices:
            if device.id == "first_strike" and not device.triggered:
                cost -= 1
                break

        # 连携减费：本连段已出2张后
        if card.combo_discount and self.combo_count >= 2:
            cost -= 1

        # 站场减费：己方有生物
        if card.field_discount and self.minions:
            cost -= 1

        # 回路增幅器 buff（红桃或黑桃）—— 只读，不消耗
        from cards import SUIT_HEART, SUIT_SPADE
        if self.discount_next_heart_spade and card.suit in (SUIT_HEART, SUIT_SPADE):
            cost -= 1

        return max(0, cost)

    def play_card(self, slot_index: int) -> Optional[str]:
        """尝试打出手牌，返回 card_id 或 None"""
        if slot_index >= len(self.hand):
            return None
        card_id = self.hand[slot_index]
        if self.casting:
            return None

        cost = self.effective_cost(card_id)
        if self.mana < cost:
            return None

        self.mana -= cost
        self.hand.pop(slot_index)
        self._discard.append(card_id)   # 加入弃牌堆，供循环洗牌
        self._draw_to_full()

        # 连携计数
        self.combo_count += 1
        self._combo_reset_timer = 0.0

        # 消耗先手供能（首次出牌减费后标记已触发）
        from cards import SUIT_HEART, SUIT_SPADE, SUIT_CLUB
        card = CARD_DEFS[card_id]
        for device in self.passive_devices:
            if device.id == "first_strike" and not device.triggered:
                device.triggered = True
                break

        # 消耗回路增幅器 buff（红桃或黑桃）
        if self.discount_next_heart_spade and card.suit in (SUIT_HEART, SUIT_SPADE):
            self.discount_next_heart_spade = False
            self.discount_timer = 0.0

        # 回路增幅器：打出梅花牌时激活下一张红桃/黑桃减费
        if self.amplifier_timer > 0 and card.suit == SUIT_CLUB:
            self.discount_next_heart_spade = True
            self.discount_timer = 10.0

        if card.cast_time > 0:
            # 轻刃模组：前摇-30%
            actual_cast = card.cast_time * (0.7 if self.cast_haste_timer > 0 else 1.0)
            if self.cast_haste_timer > 0:
                self.cast_haste_timer = 0.0
            self.casting = card_id
            self.cast_timer = actual_cast
            return None
        return card_id

    def update_cast(self, dt: float) -> Optional[str]:
        if self.casting:
            self.cast_timer -= dt
            if self.cast_timer <= 0:
                done = self.casting
                self.casting = None
                return done
        return None

    # ── 受伤（统一入口，override Damageable）────────────────
    def take_damage(self, amount: float,
                    dmg_type: str = DMG_NORMAL,
                    source=None) -> float:
        amount = float(amount)
        original_amount = amount

        # 灼印：下次红桃伤害 +60，消耗灼印
        if dmg_type == DMG_HEART and self.burn_mark_timer > 0:
            amount += 60
            self.burn_mark_timer = 0.0

        # 追猎火印：任意伤害命中+25
        if self.hunt_mark_timer > 0:
            amount += 25

        # 反击棱镜：首次受伤时反射100伤害+减速（由 game 层处理，这里只标记）
        # 实际反射在 game._check_counter_reflect 里处理

        # 护盾先吸收
        absorbed = 0.0
        if self.shield > 0:
            absorbed = min(self.shield, amount)
            self.shield -= absorbed
            amount -= absorbed

        actual_damage = amount
        self.hp -= actual_damage
        if self.hp <= 0:
            self.hp = 0.0
            self.alive = False
        if actual_damage > 0:
            self.hit_flash_timer = 0.15

        # 触发战斗反馈回调
        if self.combat_callback is not None:
            # 护盾吸收提示
            if absorbed > 0:
                self.combat_callback(
                    "shield_absorb",
                    x=self.x,
                    y=self.y - self.radius - 20,
                    amount=absorbed
                )
            # 伤害数字
            if actual_damage > 0:
                self.combat_callback(
                    "damage",
                    x=self.x,
                    y=self.y - self.radius - 20,
                    amount=actual_damage,
                    dmg_type=dmg_type
                )

        return actual_damage

    def freeze(self, duration: float):
        self.frozen_timer = max(self.frozen_timer, duration)

    def apply_slow(self, ratio: float, duration: float):
        """叠加减速（取较大值）"""
        self.slow_ratio = max(self.slow_ratio, ratio)
        self.slow_timer = max(self.slow_timer, duration)

    def apply_shield(self, amount: float, duration: float):
        self.shield = max(self.shield, amount)
        self.shield_timer = max(self.shield_timer, duration)

    # ── 状态效果查询 ──────────────────────────────────────
    def get_active_status_effects(self) -> list:
        """返回当前激活的状态效果列表，用于UI显示图标
        每个元素是: (status_id, remaining_time, info_dict)
        """
        effects = []

        if self.shield > 0 and self.shield_timer > 0:
            effects.append((
                StatusEffect.SHIELD,
                self.shield_timer,
                StatusEffect.STATUS_INFO[StatusEffect.SHIELD]
            ))

        if self.slow_timer > 0:
            effects.append((
                StatusEffect.SLOW,
                self.slow_timer,
                StatusEffect.STATUS_INFO[StatusEffect.SLOW]
            ))

        if self.burn_mark_timer > 0:
            effects.append((
                StatusEffect.BURN_MARK,
                self.burn_mark_timer,
                StatusEffect.STATUS_INFO[StatusEffect.BURN_MARK]
            ))

        if self.hunt_mark_timer > 0:
            effects.append((
                StatusEffect.HUNT_MARK,
                self.hunt_mark_timer,
                StatusEffect.STATUS_INFO[StatusEffect.HUNT_MARK]
            ))

        if self.frozen_timer > 0:
            effects.append((
                StatusEffect.FROZEN,
                self.frozen_timer,
                StatusEffect.STATUS_INFO[StatusEffect.FROZEN]
            ))

        if self.cast_haste_timer > 0:
            effects.append((
                StatusEffect.CAST_HASTE,
                self.cast_haste_timer,
                StatusEffect.STATUS_INFO[StatusEffect.CAST_HASTE]
            ))

        if self.counter_timer > 0:
            effects.append((
                StatusEffect.COUNTER,
                self.counter_timer,
                StatusEffect.STATUS_INFO[StatusEffect.COUNTER]
            ))

        if self.echo_timer > 0:
            effects.append((
                StatusEffect.ECHO,
                self.echo_timer,
                StatusEffect.STATUS_INFO[StatusEffect.ECHO]
            ))

        if self.iron_badge_timer > 0:
            effects.append((
                StatusEffect.IRON_BADGE,
                self.iron_badge_timer,
                StatusEffect.STATUS_INFO[StatusEffect.IRON_BADGE]
            ))

        if self.crown_timer > 0:
            effects.append((
                StatusEffect.CROWN,
                self.crown_timer,
                StatusEffect.STATUS_INFO[StatusEffect.CROWN]
            ))

        if self.smoke_timer > 0:
            effects.append((
                StatusEffect.SMOKE,
                self.smoke_timer,
                StatusEffect.STATUS_INFO[StatusEffect.SMOKE]
            ))

        if self.amplifier_timer > 0:
            effects.append((
                StatusEffect.AMPLIFIER,
                self.amplifier_timer,
                StatusEffect.STATUS_INFO[StatusEffect.AMPLIFIER]
            ))

        return effects

    # ── 渲染 ──────────────────────────────────────────────
    def draw(self, surface, font_small):
        if self.hit_flash_timer > 0:
            color = (255, 255, 255)
        elif self.frozen_timer > 0:
            color = COLOR_FROZEN
        else:
            color = self.color
        pygame.draw.circle(surface, color, (int(self.x), int(self.y)), self.radius)

        # 施法进度弧
        if self.casting:
            ratio = 1.0 - (self.cast_timer / CARD_DEFS[self.casting].cast_time)
            pygame.draw.arc(surface, (255, 255, 100),
                            (int(self.x) - self.radius - 4, int(self.y) - self.radius - 4,
                             (self.radius + 4) * 2, (self.radius + 4) * 2),
                            0, ratio * 2 * math.pi, 3)

        # 血条
        bar_w = 60
        hp_ratio = max(0.0, self.hp / self.MAX_HP)
        pygame.draw.rect(surface, (60, 60, 60),
                         (int(self.x) - bar_w // 2, int(self.y) - self.radius - 14, bar_w, 7))
        pygame.draw.rect(surface, (220, 60, 60),
                         (int(self.x) - bar_w // 2, int(self.y) - self.radius - 14,
                          int(bar_w * hp_ratio), 7))

        # 护盾条（蓝色叠在血条上）
        if self.shield > 0:
            shield_ratio = min(1.0, self.shield / 500)
            pygame.draw.rect(surface, (0, 180, 220),
                             (int(self.x) - bar_w // 2, int(self.y) - self.radius - 14,
                              int(bar_w * shield_ratio), 7), 2)

        # 步数耗尽提示（橙色边框）
        if self.steps <= 0:
            pygame.draw.circle(surface, (255, 140, 0),
                               (int(self.x), int(self.y)), self.radius + 3, 2)

        label = font_small.render(f"P{self.id}", True, (255, 255, 255))
        surface.blit(label, (int(self.x) - 10, int(self.y) - 10))
