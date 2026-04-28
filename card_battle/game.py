"""
游戏主状态管理
"""
import pygame
import math
import random
from player import (Player, Projectile, Trap, Minion, Beacon, Companion,
                    COLOR_P1, COLOR_P2,
                    DMG_NORMAL, DMG_HEART, DMG_MINION, DMG_TRAP, DMG_DOOM,
                    MINION_RADIUS, TRAP_RADIUS,
                    FloatingText, StatusEffect)
from cards import CARD_DEFS, SUIT_HEART, SUIT_SPADE, DEFAULT_DECK, DEFAULT_COMPANIONS

ARENA_W = 900
ARENA_H = 600

# 普通攻击参数
ATK_RANGE    = 80    # px
ATK_DAMAGE   = 8     # 单次伤害（配合冷却约 10/s DPS）
ATK_COOLDOWN = 0.5   # 普攻冷却秒数

# 终局掉血配置 (秒, 每次伤害, 间隔秒)
DOOM_STAGES = [
    (120, 80,  6),
    (150, 120, 5),
    (180, 180, 4),
]


class SlowZone:
    """减速区域（空场封锁）"""
    def __init__(self, x, y, owner_id, radius, slow_ratio, duration):
        self.x, self.y = x, y
        self.owner_id = owner_id
        self.radius = radius
        self.slow_ratio = slow_ratio
        self.timer = duration
        self.alive = True


class Game:
    def __init__(self):
        self.reset()

    @staticmethod
    def validate_deck(deck: list[str], companions: list[str]) -> list[str]:
        """
        验证卡组和伙伴配置，返回错误列表（空列表表示合法）。
        """
        from cards import COMPANION_DEFS
        errors = []
        if len(deck) != 10:
            errors.append(f"卡组必须恰好10张，当前{len(deck)}张")
        unknown_cards = [c for c in deck if c not in CARD_DEFS]
        if unknown_cards:
            errors.append(f"未知卡牌ID: {unknown_cards}")
        if len(companions) != 3:
            errors.append(f"伙伴必须恰好3张，当前{len(companions)}张")
        unknown_comps = [c for c in companions if c not in COMPANION_DEFS]
        if unknown_comps:
            errors.append(f"未知伙伴ID: {unknown_comps}")
        return errors

    def reset(self, p1_deck=None, p2_deck=None,
              p1_companions=None, p2_companions=None):
        controls_p1 = {
            'up':    pygame.K_w,
            'down':  pygame.K_s,
            'left':  pygame.K_a,
            'right': pygame.K_d,
        }
        controls_p2 = {
            'up':    pygame.K_UP,
            'down':  pygame.K_DOWN,
            'left':  pygame.K_LEFT,
            'right': pygame.K_RIGHT,
        }
        self.p1 = Player(1, 200, ARENA_H//2, COLOR_P1, controls_p1, facing_right=True,
                         deck=p1_deck)
        self.p2 = Player(2, ARENA_W-200, ARENA_H//2, COLOR_P2, controls_p2, facing_right=False,
                         deck=p2_deck)

        self.projectiles: list[Projectile] = []
        self.traps: list[Trap] = []
        self.beacons: list = []
        self.walls: list = []       # 截断墙标
        self.slow_zones: list = []  # 空场封锁减速区

        self.elapsed = 0.0
        self.doom_timer = 0.0
        self.doom_pulse_timer: float = 0.0
        self.winner: int | None = None   # 1, 2, or 0 (draw)

        # 出牌按键映射
        # P1: Q E R F G -> 槽0~4
        # P2: 小键盘 1 2 3 4 5 -> 槽0~4（或 U I O P [ ）
        self.p1_card_keys = [pygame.K_q, pygame.K_e, pygame.K_r,
                             pygame.K_f, pygame.K_g]
        self.p2_card_keys = [pygame.K_KP1, pygame.K_KP2, pygame.K_KP3,
                             pygame.K_KP4, pygame.K_KP5]

        # 伙伴按键：P1: Z/X/C，P2: KP7/8/9
        self.p1_companion_keys = [pygame.K_z, pygame.K_x, pygame.K_c]
        self.p2_companion_keys = [pygame.K_KP7, pygame.K_KP8, pygame.K_KP9]

        # 默认伙伴配置（绯焰术士 + 钢鬃角王 + 影步客）
        _p1_comp = p1_companions if p1_companions and len(p1_companions) == 3 else DEFAULT_COMPANIONS
        _p2_comp = p2_companions if p2_companions and len(p2_companions) == 3 else DEFAULT_COMPANIONS
        for i in range(3):
            self.p1.companion_slots[i]["card_id"] = _p1_comp[i]
            self.p2.companion_slots[i]["card_id"] = _p2_comp[i]

        # 战斗反馈系统
        self.floating_texts: list[FloatingText] = []
        self.passive_trigger_notifications: list[dict] = []

        # 设置战斗回调
        self.p1.combat_callback = self._on_combat_event
        self.p2.combat_callback = self._on_combat_event

    # ── 战斗反馈回调 ──────────────────────────────────────
    def _on_combat_event(self, event_type: str, **kwargs):
        """处理战斗事件回调"""
        if event_type == "damage":
            x = kwargs.get("x", 0)
            y = kwargs.get("y", 0)
            amount = kwargs.get("amount", 0)
            dmg_type = kwargs.get("dmg_type", DMG_NORMAL)

            # 根据伤害类型选择颜色
            if dmg_type == DMG_HEART:
                color = (255, 100, 50)
            elif dmg_type == DMG_MINION:
                color = (200, 180, 60)
            elif dmg_type == DMG_TRAP:
                color = (255, 200, 40)
            elif dmg_type == DMG_DOOM:
                color = (220, 30, 30)
            else:
                color = (255, 80, 80)

            # 随机偏移让文字更自然
            offset_x = random.uniform(-15, 15)
            offset_y = random.uniform(-5, 5)
            text = FloatingText(
                x + offset_x, y + offset_y,
                f"-{int(amount)}",
                color,
                duration=1.0,
                speed=50
            )
            self.floating_texts.append(text)

        elif event_type == "shield_absorb":
            x = kwargs.get("x", 0)
            y = kwargs.get("y", 0)
            amount = kwargs.get("amount", 0)

            offset_x = random.uniform(-15, 15)
            offset_y = random.uniform(-5, 5)
            text = FloatingText(
                x + offset_x, y + offset_y - 25,
                f"🛡 {int(amount)}",
                (0, 220, 220),
                duration=1.2,
                speed=40
            )
            self.floating_texts.append(text)

    def add_passive_trigger_notification(self, player_id: int, device_name: str):
        """添加被动装置触发提示"""
        notification = {
            "player_id": player_id,
            "device_name": device_name,
            "timer": 2.0,
            "alive": True
        }
        self.passive_trigger_notifications.append(notification)

    # ── 主更新 ────────────────────────────────────────────
    def update(self, dt: float, events: list):
        if self.winner is not None:
            return

        self.elapsed += dt

        all_entities = [self.p1, self.p2] + self.p1.minions + self.p2.minions

        # 资源回复
        self.p1.update_resources(dt)
        self.p2.update_resources(dt)
        # 传递elapsed给HUD用
        self.p1._elapsed_ref = self.elapsed
        self.p2._elapsed_ref = self.elapsed

        # 伙伴槽时间解锁
        for player in [self.p1, self.p2]:
            for slot in player.companion_slots:
                if not slot["unlocked"] and self.elapsed >= slot["unlock_time"]:
                    slot["unlocked"] = True
            # 伙伴冷却
            if player.companion_cooldown > 0:
                player.companion_cooldown = max(0.0, player.companion_cooldown - dt)
            # 伙伴死亡检测
            if player.active_companion is not None:
                if not player.active_companion.alive:
                    player.active_companion = None
                    player.companion_cooldown = 10.0

        # 移动
        self.p1.handle_movement(dt, (ARENA_W, ARENA_H), all_entities)
        self.p2.handle_movement(dt, (ARENA_W, ARENA_H), all_entities)

        # 施法前摇完成
        for player in [self.p1, self.p2]:
            done_card = player.update_cast(dt)
            if done_card:
                self._apply_card_effect(done_card, player)

        # 出牌按键
        for event in events:
            if event.type == pygame.KEYDOWN:
                for i, key in enumerate(self.p1_card_keys):
                    if event.key == key:
                        result = self.p1.play_card(i)
                        if result:
                            self._apply_card_effect(result, self.p1)
                for i, key in enumerate(self.p2_card_keys):
                    if event.key == key:
                        result = self.p2.play_card(i)
                        if result:
                            self._apply_card_effect(result, self.p2)
                # 伙伴按键
                for i, key in enumerate(self.p1_companion_keys):
                    if event.key == key:
                        self._try_summon_companion(self.p1, i)
                for i, key in enumerate(self.p2_companion_keys):
                    if event.key == key:
                        self._try_summon_companion(self.p2, i)


        # 自动攻击（每帧检测）
        self._do_basic_attack(self.p1)
        self._do_basic_attack(self.p2)

        # 更新弹丸
        for proj in self.projectiles:
            proj.update(dt, (ARENA_W, ARENA_H))
        self._check_projectile_hits()
        self.projectiles = [p for p in self.projectiles if p.alive]

        # 更新陷阱碰撞
        self._check_trap_hits()
        self.traps = [t for t in self.traps if t.alive]

        # 更新生物
        for minion in self.p1.minions:
            minion.update(dt, self.p2, all_entities, self.projectiles)
        for minion in self.p2.minions:
            minion.update(dt, self.p1, all_entities, self.projectiles)
        self.p1.minions = [m for m in self.p1.minions if m.alive]
        self.p2.minions = [m for m in self.p2.minions if m.alive]

        # 镜甲骑兽死亡盾检测：dying 消散完成后（alive 变 False）触发
        for player in [self.p1, self.p2]:
            for m in list(player.minions):
                if hasattr(m, 'death_shield_owner') and m.dying and m.death_timer <= 0:
                    m.death_shield_owner.apply_shield(180, 6.0)
                    del m.death_shield_owner

        # 慢速区域更新
        for zone in self.slow_zones:
            zone.timer -= dt
            if zone.timer <= 0:
                zone.alive = False
            else:
                for player in [self.p1, self.p2]:
                    if player.owner_id != zone.owner_id:
                        dist = math.hypot(player.x - zone.x, player.y - zone.y)
                        if dist < zone.radius:
                            player.apply_slow(zone.slow_ratio, 0.2)
        self.slow_zones = [z for z in self.slow_zones if z.alive]

        # 墙体更新
        for wall in self.walls:
            wall._wall_timer -= dt
            if wall._wall_timer <= 0:
                wall.alive = False
        self.walls = [w for w in self.walls if w.alive]

        # 反击棱镜：在 _check_projectile_hits 之后处理（通过 counter_pending）
        for player in [self.p1, self.p2]:
            if hasattr(player, '_counter_pending') and player._counter_pending:
                opponent = self.p2 if player.id == 1 else self.p1
                opponent.take_damage(100, dmg_type=DMG_NORMAL, source=player)
                opponent.apply_slow(0.2, 1.0)
                player._counter_pending = False

        # 更新伙伴
        if self.p1.active_companion and self.p1.active_companion.alive:
            self.p1.active_companion.update(dt, self.p2, all_entities, self.projectiles)
        if self.p2.active_companion and self.p2.active_companion.alive:
            self.p2.active_companion.update(dt, self.p1, all_entities, self.projectiles)

        # 被动装置每帧检查（紧急护幕等条件触发型）
        for player in [self.p1, self.p2]:
            for device in player.passive_devices:
                if not device.triggered and device.id == "emergency_shield":
                    if device.trigger_fn(player, self):
                        device.effect_fn(player, self)
                        device.triggered = True

        # 信标更新 (Task 8.4)
        for beacon in self.beacons:
            beacon.update(dt)
        self.beacons = [b for b in self.beacons if b.alive]

        # 终局掉血
        self._update_doom(dt)

        # 更新浮动文字
        for text in self.floating_texts:
            text.update(dt)
        self.floating_texts = [t for t in self.floating_texts if t.alive]

        # 更新被动装置触发提示
        for notif in self.passive_trigger_notifications:
            notif["timer"] -= dt
            if notif["timer"] <= 0:
                notif["alive"] = False
        self.passive_trigger_notifications = [n for n in self.passive_trigger_notifications if n["alive"]]

        # 胜负判断
        if not self.p1.alive and not self.p2.alive:
            self.winner = 0
        elif not self.p1.alive:
            self.winner = 2
        elif not self.p2.alive:
            self.winner = 1

    # ── 卡牌效果 ──────────────────────────────────────────
    def _apply_card_effect(self, card_id: str, caster: Player):
        opponent = self.p2 if caster.id == 1 else self.p1

        # ── 梅花战术 ──────────────────────────────────────────────────────────

        if card_id == "side_step":
            if caster.steps >= 2:
                caster.steps -= 2
                dist = 80
                dx = dist if caster.facing_right else -dist
                caster.x = max(caster.radius,
                               min(ARENA_W - caster.radius, caster.x + dx))

        elif card_id == "club_2":
            # 后撤烟幕：向后撤步，留下0.8秒烟幕
            dist = 70
            dx = -dist if caster.facing_right else dist
            caster.x = max(caster.radius, min(ARENA_W - caster.radius, caster.x + dx))
            caster.smoke_timer = 0.8
            self._trigger_club_passive(caster)

        elif card_id == "club_3":
            if caster.minions:
                nearest = min(caster.minions,
                              key=lambda m: math.hypot(m.x - caster.x, m.y - caster.y))
                caster.x, nearest.x = nearest.x, caster.x
                caster.y, nearest.y = nearest.y, caster.y
            self._trigger_club_passive(caster)

        elif card_id == "club_4":
            # 诱导布阵：下一张黑桃放置更远 + 4秒25%移速
            caster.lure_buff = True
            caster.apply_slow(-0.25, 4.0)   # 负减速 = 加速
            self._trigger_club_passive(caster)

        elif card_id == "freeze_trap":
            offset = 80 if caster.facing_right else -80
            tx = max(TRAP_RADIUS, min(ARENA_W - TRAP_RADIUS, caster.x + offset))
            ty = caster.y
            trap = Trap(tx, ty, caster.id)
            self.traps.append(trap)

        elif card_id == "club_6":
            # 曲射站位：小幅位移 + 下一张红桃穿透
            dist = 50
            dx = dist if caster.facing_right else -dist
            caster.x = max(caster.radius, min(ARENA_W - caster.radius, caster.x + dx))
            caster.arc_buff = True
            self._trigger_club_passive(caster)

        elif card_id == "club_7":
            # 截断墙标：生成持续3秒的临时障碍（用陷阱模拟，无伤害）
            offset = 60 if caster.facing_right else -60
            wx = max(TRAP_RADIUS, min(ARENA_W - TRAP_RADIUS, caster.x + offset))
            wall = Trap(wx, caster.y, caster.id, damage=0, freeze_duration=0)
            wall._is_wall = True
            wall._wall_timer = 3.0
            self.walls.append(wall)
            self._trigger_club_passive(caster)

        elif card_id == "club_8":
            # 影步追身：瞬移到最近己方单位或信标，下一次伤害+80
            targets = list(caster.minions)
            my_beacons = [b for b in self.beacons if b.owner_id == caster.id]
            targets += my_beacons
            if caster.active_companion and caster.active_companion.alive:
                targets.append(caster.active_companion)
            if targets:
                nearest = min(targets, key=lambda t: math.hypot(t.x - caster.x, t.y - caster.y))
                caster.x = max(caster.radius, min(ARENA_W - caster.radius, nearest.x + 40))
                caster.y = max(caster.radius, min(ARENA_H - caster.radius, nearest.y))
            caster.next_dmg_bonus = 80.0
            self._trigger_club_passive(caster)

        elif card_id == "club_9":
            # 空场封锁：生成持续3秒减速区域
            sx = max(60, min(ARENA_W - 60, caster.x + (80 if caster.facing_right else -80)))
            zone = SlowZone(sx, caster.y, owner_id=caster.id,
                            radius=80, slow_ratio=0.3, duration=3.0)
            self.slow_zones.append(zone)
            self._trigger_club_passive(caster)

        elif card_id == "club_10":
            my_beacons = [b for b in self.beacons if b.owner_id == caster.id]
            if my_beacons:
                beacon = my_beacons[0]
                caster.x, caster.y = beacon.x, beacon.y
                beacon.alive = False
            else:
                beacon = Beacon(caster.x, caster.y, caster.id)
                self.beacons.append(beacon)
            self._trigger_club_passive(caster)

        # ── 红桃咒语 ──────────────────────────────────────────────────────────

        elif card_id == "fire_needle":
            self._fire_projectile(caster, opponent, damage=120, dmg_type=DMG_HEART)

        elif card_id == "heart_2":
            self._deal_heart_dmg(caster, opponent, 70)
            opponent.burn_mark_timer = 4.0

        elif card_id == "heart_3":
            self._deal_heart_dmg(caster, opponent, 160)
            opponent.apply_slow(0.15, 1.0)

        elif card_id == "heart_4":
            # 双焰回响：连续两段火弹，各90伤害；两段都命中才返还1步
            heart4_id = id(caster)   # 用施法者id标记这对弹丸
            self._fire_projectile(caster, opponent, damage=90, dmg_type=DMG_HEART,
                                  heart4_id=heart4_id)
            self._fire_projectile(caster, opponent, damage=90, dmg_type=DMG_HEART,
                                  speed_offset=30, heart4_id=heart4_id)
            # 步数返还在 _check_projectile_hits 中处理

        elif card_id == "heart_5":
            # 熔心爆点：AOE 220伤害
            self._deal_heart_dmg(caster, opponent, 220, aoe=True)

        elif card_id == "heart_6":
            # 追猎火印：施加6秒猎印
            opponent.hunt_mark_timer = 6.0

        elif card_id == "heart_7":
            # 逆燃护咒：180护盾 + 近距敌人100伤害
            caster.apply_shield(180, 8.0)
            dist = math.hypot(opponent.x - caster.x, opponent.y - caster.y)
            if dist < 120:
                self._deal_heart_dmg(caster, opponent, 100)

        elif card_id == "heart_8":
            # 赤潮连射：5枚火弹，总300伤害（每枚60）
            for i in range(5):
                self._fire_projectile(caster, opponent, damage=60, dmg_type=DMG_HEART,
                                      speed_offset=i * 20)

        elif card_id == "heart_9":
            # 裂空审判：直线火柱320伤害+轻微击退（已有0.6秒前摇）
            self._deal_heart_dmg(caster, opponent, 320)
            # 击退
            dx = opponent.x - caster.x
            dy = opponent.y - caster.y
            dist = math.hypot(dx, dy)
            if dist > 0:
                opponent.x = max(opponent.radius,
                                 min(ARENA_W - opponent.radius, opponent.x + (dx/dist)*60))
                opponent.y = max(opponent.radius,
                                 min(ARENA_H - opponent.radius, opponent.y + (dy/dist)*60))

        elif card_id == "heart_10":
            dmg = 340
            if opponent.hp < opponent.max_hp * 0.4:
                dmg += 120
            self._deal_heart_dmg(caster, opponent, dmg)

        # ── 黑桃生物 ──────────────────────────────────────────────────────────

        elif card_id == "shield_bug":
            offset = 60 if caster.facing_right else -60
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_1":
            offset = 60 if caster.facing_right else -60
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id,
                            hp=180, attack=40, speed=220, radius=10)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_3":
            # 猎羽鸦：远程生物，生命220，1.1秒一次45伤害
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id,
                            hp=220, attack=45, speed=60, radius=14,
                            attack_cooldown=1.1, stationary=True)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_4":
            opponent.take_damage(80, dmg_type=DMG_MINION, source=caster)
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id, hp=280, attack=60, speed=90)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_5":
            # 铁角卫兵：生命520，攻击55，召唤后嘲讽（让对方生物优先攻击它）
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id,
                            hp=520, attack=55, speed=50, radius=20)
            minion.taunt = True
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_6":
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id,
                            hp=360, attack=60, speed=0,
                            attack_cooldown=1.2, stationary=True)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_7":
            # 缚足藤兽：召唤时缠绕最近敌人0.8秒，生命420，攻击45
            opponent.freeze(0.8)
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id, hp=420, attack=45, speed=55)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_8":
            # 镜甲骑兽：生命460，攻击55；死亡时给你180护盾
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id, hp=460, attack=55, speed=70)
            minion.death_shield_owner = caster   # 死亡时触发
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        elif card_id == "spade_9":
            # 影袭双子：同时召唤2个分身，各生命220，攻击45
            for i in range(2):
                offset = (60 + i * 35) if caster.facing_right else -(60 + i * 35)
                mx = max(MINION_RADIUS, min(ARENA_W - MINION_RADIUS, caster.x + offset))
                minion = Minion(mx, caster.y, caster.id, hp=220, attack=45, speed=100)
                self._apply_saddle_buff(caster, minion)
                self._apply_passive_summon_bonus(caster, minion)
                caster.minions.append(minion)

        elif card_id == "spade_10":
            # 王庭巨像：生命800，攻击70，体积大
            offset = self._summon_offset(caster)
            mx = max(MINION_RADIUS + 10, min(ARENA_W - MINION_RADIUS - 10, caster.x + offset))
            minion = Minion(mx, caster.y, caster.id,
                            hp=800, attack=70, speed=40, radius=28)
            self._apply_saddle_buff(caster, minion)
            self._apply_passive_summon_bonus(caster, minion)
            caster.minions.append(minion)

        # ── 方片装备 ──────────────────────────────────────────────────────────

        elif card_id == "diamond_1":
            # 轻刃模组：下一张牌前摇-30%
            caster.cast_haste_timer = 6.0

        elif card_id == "diamond_2":
            caster.apply_shield(160, 6.0)

        elif card_id == "diamond_3":
            # 充能长靴：接下来3次移动各返还1步
            caster.boot_charges = 3
            caster._boot_move_accum = 0.0

        elif card_id == "diamond_4":
            # 召唤鞍座：下一张黑桃生物+150hp+15atk
            caster.saddle_buff = True

        elif card_id == "diamond_5":
            # 反击棱镜：6秒内首次受伤反射100伤害+减速
            caster.counter_timer = 6.0

        elif card_id == "diamond_6":
            # 急冷装甲：清除减速/灼烧，获得220护盾
            caster.slow_ratio = 0.0
            caster.slow_timer = 0.0
            caster.burn_mark_timer = 0.0
            caster.apply_shield(220, 8.0)

        elif card_id == "diamond_7":
            # 连发握把：下一张红桃追加60%复制
            caster.echo_timer = 10.0

        elif card_id == "diamond_8":
            # 铁阵徽章：8秒内生物+20%生命
            caster.iron_badge_timer = 8.0
            for m in caster.minions:
                bonus = m.max_hp * 0.2
                m.max_hp += bonus
                m.hp = min(m.max_hp, m.hp + bonus)

        elif card_id == "diamond_9":
            caster.amplifier_timer = 5.0

        elif card_id == "diamond_10":
            # 王冠机匣：9秒内每3秒回复1费+2步
            caster.crown_timer = 9.0
            caster.crown_pulse = 0.0

    def _summon_offset(self, caster: Player) -> float:
        """计算召唤偏移，诱导布阵时更远"""
        base = 60 if caster.facing_right else -60
        if caster.lure_buff:
            base = 120 if caster.facing_right else -120
            caster.lure_buff = False
        return base

    def _apply_saddle_buff(self, caster: Player, minion):
        """召唤鞍座：下一张黑桃+150hp+15atk"""
        if caster.saddle_buff:
            minion.hp += 150
            minion.max_hp += 150
            minion.attack += 15
            caster.saddle_buff = False

    def _deal_heart_dmg(self, caster: Player, target, amount: float, aoe: bool = False):
        """统一红桃伤害入口，处理 next_dmg_bonus 和 echo"""
        amount += caster.next_dmg_bonus
        caster.next_dmg_bonus = 0.0
        target.take_damage(amount, dmg_type=DMG_HEART, source=caster)
        # 连发握把：追加60%复制
        if caster.echo_timer > 0:
            caster.echo_timer = 0.0
            target.take_damage(amount * 0.6, dmg_type=DMG_HEART, source=caster)
        # AOE：同时对敌方所有生物和伙伴造成相同伤害
        if aoe:
            opponent = self.p2 if caster.id == 1 else self.p1
            for m in opponent.minions:
                m.take_damage(amount, dmg_type=DMG_HEART, source=caster)
            if opponent.active_companion and opponent.active_companion.alive:
                opponent.active_companion.take_damage(amount, dmg_type=DMG_HEART, source=caster)

    def _fire_projectile(self, caster: Player, target, damage: float,
                         dmg_type: str = DMG_HEART, speed_offset: float = 0,
                         heart4_id: int | None = None):
        """发射弹丸，自动瞄准 target 当前位置，处理 arc_buff 和 next_dmg_bonus"""
        damage += caster.next_dmg_bonus
        caster.next_dmg_bonus = 0.0
        dx = target.x - caster.x
        dy = target.y - caster.y
        length = math.hypot(dx, dy)
        if length == 0:
            # 目标与施法者重叠时，按朝向发射
            dx = 1.0 if caster.facing_right else -1.0
            dy = 0.0
            length = 1.0
        proj = Projectile(caster.x, caster.y,
                          dx/length, dy/length,
                          damage=damage, owner_id=caster.id,
                          dmg_type=dmg_type,
                          speed=420 + speed_offset)
        if caster.arc_buff:
            proj.piercing = True
        if heart4_id is not None:
            proj.heart4_id = heart4_id
        self.projectiles.append(proj)
        # 连发握把：追加60%复制弹
        if caster.echo_timer > 0:
            caster.echo_timer = 0.0
            proj2 = Projectile(caster.x, caster.y,
                               dx/length, dy/length,
                               damage=damage * 0.6, owner_id=caster.id,
                               dmg_type=dmg_type, speed=380)
            self.projectiles.append(proj2)

    def _do_basic_attack(self, attacker: Player):
        """普通攻击：冷却到期后对范围内敌方玩家和生物造成伤害"""
        if attacker.atk_cooldown_timer > 0:
            return
        opponent = self.p2 if attacker.id == 1 else self.p1
        hit = False

        # 攻击敌方玩家
        dist = math.hypot(opponent.x - attacker.x, opponent.y - attacker.y)
        if dist <= ATK_RANGE:
            dmg = ATK_DAMAGE + attacker.next_dmg_bonus
            attacker.next_dmg_bonus = 0.0
            # 反击棱镜检测
            if opponent.counter_timer > 0:
                opponent.counter_timer = 0.0
                opponent._counter_pending = True
            opponent.take_damage(dmg, dmg_type=DMG_NORMAL, source=attacker)
            hit = True

        # 攻击敌方生物
        enemy_minions = list(opponent.minions)
        if opponent.active_companion and opponent.active_companion.alive:
            enemy_minions.append(opponent.active_companion)
        for m in enemy_minions:
            dist = math.hypot(m.x - attacker.x, m.y - attacker.y)
            if dist <= ATK_RANGE:
                m.take_damage(ATK_DAMAGE, dmg_type=DMG_NORMAL, source=attacker)
                hit = True

        if hit:
            attacker.atk_cooldown_timer = ATK_COOLDOWN

    def _try_summon_companion(self, player: Player, slot_index: int):
        """尝试召唤伙伴"""
        if slot_index >= len(player.companion_slots):
            return
        slot = player.companion_slots[slot_index]
        if not slot["unlocked"]:
            return
        if slot["used"]:
            return
        if player.active_companion is not None:
            return
        if player.companion_cooldown > 0:
            return

        companion_id = slot["card_id"]
        if companion_id is None:
            return

        offset = 70 if player.facing_right else -70
        cx = max(20, min(ARENA_W - 20, player.x + offset))
        cy = player.y

        from cards import COMPANION_DEFS
        if companion_id in COMPANION_DEFS:
            cdef = COMPANION_DEFS[companion_id]
            companion = Companion(cx, cy, player.id, companion_id,
                                  hp=cdef.hp, attack=cdef.attack, speed=cdef.speed,
                                  radius=cdef.radius, attack_cooldown=cdef.attack_cooldown,
                                  stationary=cdef.stationary)
        else:
            return

        player.active_companion = companion
        slot["used"] = True

    def _apply_passive_summon_bonus(self, caster: Player, minion: Minion):
        """检查孵化槽被动：首次召唤黑桃单位时+180生命"""
        for device in caster.passive_devices:
            if device.id == "hatchery" and not device.triggered:
                if device.trigger_fn(caster, self):
                    device.effect_fn(caster, self, minion)
                    device.triggered = True

    def _trigger_club_passive(self, caster: Player):
        """检查预判陀螺被动：首次使用梅花牌时回复2步"""
        for device in caster.passive_devices:
            if device.id == "gyro" and not device.triggered:
                if device.trigger_fn(caster, self):
                    device.effect_fn(caster, self)
                    device.triggered = True

    def _check_projectile_hits(self):
        targets = [self.p1, self.p2]
        all_targets = targets + self.p1.minions + self.p2.minions
        for proj in self.projectiles:
            if not proj.alive:
                continue
            for target in all_targets:
                if not getattr(target, 'alive', True):
                    continue
                if hasattr(target, 'id') and target.id == proj.owner_id:
                    continue
                dist = math.hypot(proj.x - target.x, proj.y - target.y)
                if dist < proj.radius + target.radius:
                    # 反击棱镜：玩家被弹丸命中时触发
                    if hasattr(target, 'counter_timer') and target.counter_timer > 0:
                        target.counter_timer = 0.0
                        target._counter_pending = True
                    target.take_damage(proj.damage,
                                       dmg_type=proj.dmg_type,
                                       source=proj)
                    # heart_4 命中追踪：两弹都命中才返还1步
                    if hasattr(proj, 'heart4_id'):
                        h4id = proj.heart4_id
                        caster = self.p1 if proj.owner_id == 1 else self.p2
                        if not hasattr(caster, '_heart4_hits'):
                            caster._heart4_hits = {}
                        caster._heart4_hits[h4id] = caster._heart4_hits.get(h4id, 0) + 1
                        if caster._heart4_hits[h4id] >= 2:
                            caster.steps = min(caster.MAX_STEPS, caster.steps + 1)
                            del caster._heart4_hits[h4id]
                    # 穿透弹不消亡
                    if not getattr(proj, 'piercing', False):
                        proj.alive = False
                        break

    def _check_trap_hits(self):
        for trap in self.traps:
            if not trap.alive:
                continue
            for player in [self.p1, self.p2]:
                if player.id == trap.owner_id:
                    continue
                if not player.alive:
                    continue
                dist = math.hypot(trap.x - player.x, trap.y - player.y)
                if dist < trap.radius + player.radius:
                    player.take_damage(trap.damage, dmg_type=DMG_TRAP, source=trap)
                    player.freeze(trap.freeze_duration)
                    trap.alive = False
                    break

    def _update_doom(self, dt):
        # 找当前阶段
        stage = None
        for start_t, dmg, interval in DOOM_STAGES:
            if self.elapsed >= start_t:
                stage = (dmg, interval)
        if stage is None:
            return
        dmg, interval = stage
        self.doom_pulse_timer += dt
        self.doom_timer += dt
        if self.doom_timer >= interval:
            self.doom_timer -= interval
            self.p1.take_damage(dmg, dmg_type=DMG_DOOM)
            self.p2.take_damage(dmg, dmg_type=DMG_DOOM)

    # ── 渲染 ──────────────────────────────────────────────
    def draw(self, surface, font_small):
        # 场地背景
        surface.fill((30, 35, 40))
        pygame.draw.rect(surface, (50, 55, 60), (0, 0, ARENA_W, ARENA_H), 3)

        # 终局压迫边缘红色脉冲效果 (Task 16.3)
        if self.elapsed >= 120:
            pulse = (math.sin(self.doom_pulse_timer * 3) + 1) / 2  # 0.0 ~ 1.0
            alpha = int(60 + pulse * 140)  # 60 ~ 200
            border_w = 8
            doom_overlay = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            # 上边
            pygame.draw.rect(doom_overlay, (220, 30, 30, alpha),
                             (0, 0, ARENA_W, border_w))
            # 下边
            pygame.draw.rect(doom_overlay, (220, 30, 30, alpha),
                             (0, ARENA_H - border_w, ARENA_W, border_w))
            # 左边
            pygame.draw.rect(doom_overlay, (220, 30, 30, alpha),
                             (0, 0, border_w, ARENA_H))
            # 右边
            pygame.draw.rect(doom_overlay, (220, 30, 30, alpha),
                             (ARENA_W - border_w, 0, border_w, ARENA_H))
            surface.blit(doom_overlay, (0, 0))

        # 中线
        pygame.draw.line(surface, (60, 65, 70),
                         (ARENA_W//2, 0), (ARENA_W//2, ARENA_H), 1)

        # 陷阱
        for trap in self.traps:
            trap.draw(surface)

        # 墙体（截断墙标）
        for wall in self.walls:
            cx, cy = int(wall.x), int(wall.y)
            pygame.draw.rect(surface, (100, 80, 200),
                             (cx - 8, cy - 30, 16, 60), border_radius=3)
            pygame.draw.rect(surface, (160, 140, 255),
                             (cx - 8, cy - 30, 16, 60), 2, border_radius=3)

        # 慢速区域（空场封锁）
        for zone in self.slow_zones:
            s = pygame.Surface((zone.radius * 2, zone.radius * 2), pygame.SRCALPHA)
            alpha = int(60 * (zone.timer / 3.0))
            pygame.draw.circle(s, (80, 80, 220, alpha),
                               (zone.radius, zone.radius), zone.radius)
            surface.blit(s, (int(zone.x) - zone.radius, int(zone.y) - zone.radius))

        # 信标 (Task 8.3)
        for beacon in self.beacons:
            beacon.draw(surface, font_small)

        # 生物
        for m in self.p1.minions + self.p2.minions:
            m.draw(surface)

        # 伙伴
        for player in [self.p1, self.p2]:
            if player.active_companion and player.active_companion.alive:
                player.active_companion.draw(surface)

        # 弹丸
        for proj in self.projectiles:
            proj.draw(surface)

        # 普通攻击范围提示（始终显示，有目标时变红）
        for player in [self.p1, self.p2]:
            opponent = self.p2 if player.id == 1 else self.p1
            enemy_targets = [opponent] + list(opponent.minions)
            if opponent.active_companion and opponent.active_companion.alive:
                enemy_targets.append(opponent.active_companion)
            in_range = any(
                math.hypot(t.x - player.x, t.y - player.y) <= ATK_RANGE
                for t in enemy_targets
            )
            circle_color = (255, 80, 80, 25) if in_range else (255, 255, 255, 18)
            s = pygame.Surface((ATK_RANGE * 2, ATK_RANGE * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, circle_color, (ATK_RANGE, ATK_RANGE), ATK_RANGE)
            surface.blit(s, (int(player.x) - ATK_RANGE, int(player.y) - ATK_RANGE))

        # 玩家
        self.p1.draw(surface, font_small)
        self.p2.draw(surface, font_small)

        # 浮动文字（伤害数字、护盾吸收等）
        for text in self.floating_texts:
            alpha = text.alpha
            if alpha <= 0:
                continue
            # 渲染文字
            text_surf = font_small.render(text.text, True, text.color)
            # 创建带alpha的surface
            if alpha < 1.0:
                temp_surf = pygame.Surface(text_surf.get_size(), pygame.SRCALPHA)
                temp_surf.blit(text_surf, (0, 0))
                temp_surf.set_alpha(int(255 * alpha))
                surface.blit(temp_surf, (int(text.x) - text_surf.get_width()//2,
                                        int(text.y) - text_surf.get_height()//2))
            else:
                surface.blit(text_surf, (int(text.x) - text_surf.get_width()//2,
                                        int(text.y) - text_surf.get_height()//2))

        # 终局警告
        if self.elapsed >= 120:
            warn = font_small.render("⚠ 终局压迫中", True, (255, 80, 80))
            surface.blit(warn, (ARENA_W//2 - warn.get_width()//2, 10))

