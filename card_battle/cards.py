"""
卡牌定义
CardDef 包含完整字段，支持减费、连携、站场折扣、伙伴、被动等后续系统。
"""
from dataclasses import dataclass, field
from typing import FrozenSet

SUIT_HEART = "♥"
SUIT_SPADE = "♠"
SUIT_CLUB  = "♣"
SUIT_DIAMOND = "♦"

# card_type 枚举值
TYPE_SPELL     = "spell"      # 红桃咒语
TYPE_SUMMON    = "summon"     # 黑桃生物
TYPE_TACTIC    = "tactic"     # 梅花战术
TYPE_EQUIPMENT = "equipment"  # 方片装备
TYPE_COMPANION = "companion"  # 伙伴卡

# targeting 枚举值
TARGET_NONE        = "none"         # 无目标（自身/方向）
TARGET_ENEMY       = "enemy"        # 指向敌方玩家
TARGET_ALLY_MINION = "ally_minion"  # 指向己方生物
TARGET_POINT       = "point"        # 指向场地坐标
TARGET_SELF        = "self"         # 仅作用于施法者


@dataclass
class CardDef:
    id: str
    name: str
    suit: str
    cost: int
    description: str
    # 强度层级 1-10（1-2=1费, 3-4=2费, 5-10=3费）
    rank: int = 1
    card_type: str = TYPE_SPELL
    targeting: str = TARGET_NONE
    cast_time: float = 0.0          # 施法前摇秒数，0=瞬发
    step_cost: int = 0              # 额外消耗步数（侧闪步等）
    aoe: bool = False               # 是否为范围伤害咒语（默认按直接咒语处理）
    combo_discount: bool = False    # 连携减费：本连段已出2张后费用-1
    field_discount: bool = False    # 站场减费：己方有生物时费用-1
    once_per_match: bool = False    # 每局只能使用1次（伙伴卡用）
    tags: FrozenSet[str] = field(default_factory=frozenset)
    # tags 示例: frozenset({"heart"}), frozenset({"summon"}), frozenset({"trap"})


# ── 卡牌库 ────────────────────────────────────────────────────────────────────
CARD_DEFS: dict[str, CardDef] = {

    # 梅花战术
    "side_step": CardDef(
        id="side_step", name="侧闪步", suit=SUIT_CLUB, cost=1, rank=1,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="向面朝方向快速侧闪，消耗2步",
        cast_time=0.0, step_cost=2,
        tags=frozenset({"tactic", "move"}),
    ),
    "freeze_trap": CardDef(
        id="freeze_trap", name="冻结陷阱", suit=SUIT_CLUB, cost=3, rank=5,
        card_type=TYPE_TACTIC, targeting=TARGET_POINT,
        description="布置陷阱，踩中定身1.2秒并受90伤害",
        cast_time=0.2,
        tags=frozenset({"tactic", "trap"}),
    ),

    # 红桃咒语
    "fire_needle": CardDef(
        id="fire_needle", name="火星针刺", suit=SUIT_HEART, cost=1, rank=1,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="发射火针，造成120伤害",
        cast_time=0.1,
        tags=frozenset({"heart", "projectile"}),
    ),

    # 黑桃生物
    "shield_bug": CardDef(
        id="shield_bug", name="盾壳虫", suit=SUIT_SPADE, cost=1, rank=2,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="召唤防御生物，生命320，攻击20",
        cast_time=0.3,
        tags=frozenset({"summon", "spade"}),
    ),

    # ── 扩充红桃咒语牌 ────────────────────────────────────────────────────────
    "heart_2": CardDef(
        id="heart_2", name="余烬标记", suit=SUIT_HEART, cost=1, rank=2,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="造成70伤害并附加灼印4秒，目标下次受红桃伤害+60",
        cast_time=0.0,
        tags=frozenset({"heart"}),
    ),
    "heart_3": CardDef(
        id="heart_3", name="脉冲灼击", suit=SUIT_HEART, cost=2, rank=3,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="造成160伤害并使目标减速15%持续1秒",
        cast_time=0.0,
        tags=frozenset({"heart"}),
    ),
    "heart_5": CardDef(
        id="heart_5", name="熔心爆点", suit=SUIT_HEART, cost=3, rank=5,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="小范围AOE爆炸造成220伤害",
        cast_time=0.5,
        aoe=True,
        combo_discount=True,
        tags=frozenset({"heart", "aoe"}),
    ),
    "heart_10": CardDef(
        id="heart_10", name="终焰裁决", suit=SUIT_HEART, cost=3, rank=10,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="单体340伤害，目标血量低于40%时额外+120",
        cast_time=0.8,
        combo_discount=True,
        tags=frozenset({"heart"}),
    ),

    # ── 扩充黑桃生物牌 ────────────────────────────────────────────────────────
    "spade_1": CardDef(
        id="spade_1", name="刺爪鼠", suit=SUIT_SPADE, cost=1, rank=1,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="生命180，攻击40，移速快的小型近战生物",
        cast_time=0.0,
        tags=frozenset({"summon", "spade"}),
    ),
    "spade_4": CardDef(
        id="spade_4", name="链尾狼", suit=SUIT_SPADE, cost=2, rank=4,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="召唤时先扑击80伤害，生命280，攻击60",
        cast_time=0.0,
        field_discount=True,
        tags=frozenset({"summon", "spade"}),
    ),
    "spade_6": CardDef(
        id="spade_6", name="炮口傀儡", suit=SUIT_SPADE, cost=3, rank=6,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="定点炮台，生命360，每1.2秒发射炮弹60伤害",
        cast_time=0.3,
        field_discount=True,
        tags=frozenset({"summon", "spade", "turret"}),
    ),

    # ── 扩充梅花战术牌 ────────────────────────────────────────────────────────
    "club_3": CardDef(
        id="club_3", name="牵引换位", suit=SUIT_CLUB, cost=2, rank=3,
        card_type=TYPE_TACTIC, targeting=TARGET_ALLY_MINION,
        description="与己方一个生物换位",
        cast_time=0.0,
        tags=frozenset({"tactic", "club"}),
    ),
    "club_10": CardDef(
        id="club_10", name="预设王车", suit=SUIT_CLUB, cost=3, rank=10,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="无信标时放置8秒信标；有信标时立即换位并销毁",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "beacon"}),
    ),

    # ── 扩充方片装备牌 ────────────────────────────────────────────────────────
    "diamond_2": CardDef(
        id="diamond_2", name="折光披片", suit=SUIT_DIAMOND, cost=1, rank=2,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="获得160护盾持续6秒",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "shield"}),
    ),
    "diamond_9": CardDef(
        id="diamond_9", name="回路增幅器", suit=SUIT_DIAMOND, cost=3, rank=9,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="5秒内打出梅花牌则下一张红桃或黑桃费用-1",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "amplifier"}),
    ),

    # ── 扩充红桃咒语牌（剩余）────────────────────────────────────────────────
    "heart_4": CardDef(
        id="heart_4", name="双焰回响", suit=SUIT_HEART, cost=2, rank=4,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="连续发射两段火弹，每段90伤害；两段都命中则返还1步",
        cast_time=0.0,
        tags=frozenset({"heart", "projectile"}),
    ),
    "heart_6": CardDef(
        id="heart_6", name="追猎火印", suit=SUIT_HEART, cost=3, rank=6,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="对目标施加6秒猎印；期间每次命中额外+25伤害",
        cast_time=0.2,
        tags=frozenset({"heart", "debuff"}),
    ),
    "heart_7": CardDef(
        id="heart_7", name="逆燃护咒", suit=SUIT_HEART, cost=3, rank=7,
        card_type=TYPE_SPELL, targeting=TARGET_SELF,
        description="自身获得180护盾，并对周围近距敌人造成100伤害",
        cast_time=0.0,
        tags=frozenset({"heart", "shield"}),
    ),
    "heart_8": CardDef(
        id="heart_8", name="赤潮连射", suit=SUIT_HEART, cost=3, rank=8,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="迅速打出5枚火弹，总伤害300",
        cast_time=0.3,
        combo_discount=True,
        tags=frozenset({"heart", "projectile"}),
    ),
    "heart_9": CardDef(
        id="heart_9", name="裂空审判", suit=SUIT_HEART, cost=3, rank=9,
        card_type=TYPE_SPELL, targeting=TARGET_ENEMY,
        description="0.6秒后在直线区域降下火柱，造成320伤害并轻微击退",
        cast_time=0.6,
        combo_discount=True,
        tags=frozenset({"heart", "aoe"}),
    ),

    # ── 扩充黑桃生物牌（剩余）────────────────────────────────────────────────
    "spade_3": CardDef(
        id="spade_3", name="猎羽鸦", suit=SUIT_SPADE, cost=2, rank=3,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="召唤远程生物，生命220，1.1秒一次，单次45伤害",
        cast_time=0.0,
        tags=frozenset({"summon", "spade", "ranged"}),
    ),
    "spade_5": CardDef(
        id="spade_5", name="铁角卫兵", suit=SUIT_SPADE, cost=3, rank=5,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="厚重前排，生命520，攻击55，召唤后短暂嘲讽附近敌人",
        cast_time=0.3,
        field_discount=True,
        tags=frozenset({"summon", "spade", "taunt"}),
    ),
    "spade_7": CardDef(
        id="spade_7", name="缚足藤兽", suit=SUIT_SPADE, cost=3, rank=7,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="召唤时缠绕最近敌人0.8秒，生命420，攻击45",
        cast_time=0.2,
        tags=frozenset({"summon", "spade", "control"}),
    ),
    "spade_8": CardDef(
        id="spade_8", name="镜甲骑兽", suit=SUIT_SPADE, cost=3, rank=8,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="生命460，攻击55；死亡时给你180护盾",
        cast_time=0.2,
        tags=frozenset({"summon", "spade", "deathrattle"}),
    ),
    "spade_9": CardDef(
        id="spade_9", name="影袭双子", suit=SUIT_SPADE, cost=3, rank=9,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="同时召唤2个分身，各生命220，攻击45",
        cast_time=0.3,
        combo_discount=True,
        tags=frozenset({"summon", "spade", "multi"}),
    ),
    "spade_10": CardDef(
        id="spade_10", name="王庭巨像", suit=SUIT_SPADE, cost=3, rank=10,
        card_type=TYPE_SUMMON, targeting=TARGET_NONE,
        description="巨型单位，生命800，攻击70，碰撞体积极大",
        cast_time=0.5,
        combo_discount=True,
        tags=frozenset({"summon", "spade", "giant"}),
    ),

    # ── 扩充方片装备牌（剩余）────────────────────────────────────────────────
    "diamond_1": CardDef(
        id="diamond_1", name="轻刃模组", suit=SUIT_DIAMOND, cost=1, rank=1,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="6秒内你打出的下一张普通卡施法前摇-30%",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "haste"}),
    ),
    "diamond_3": CardDef(
        id="diamond_3", name="充能长靴", suit=SUIT_DIAMOND, cost=2, rank=3,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="接下来3次基础移动，每次返还1步",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "move"}),
    ),
    "diamond_4": CardDef(
        id="diamond_4", name="召唤鞍座", suit=SUIT_DIAMOND, cost=2, rank=4,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="下一张黑桃生物牌获得+150生命与+15攻击",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "summon_buff"}),
    ),
    "diamond_5": CardDef(
        id="diamond_5", name="反击棱镜", suit=SUIT_DIAMOND, cost=2, rank=5,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="6秒内首次受到伤害时，反射100伤害并让敌人减速20% 1秒",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "counter"}),
    ),
    "diamond_6": CardDef(
        id="diamond_6", name="急冷装甲", suit=SUIT_DIAMOND, cost=3, rank=6,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="立刻解除减速/灼烧类负面效果，并获得220护盾",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "cleanse", "shield"}),
    ),
    "diamond_7": CardDef(
        id="diamond_7", name="连发握把", suit=SUIT_DIAMOND, cost=3, rank=7,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="你的下一张红桃牌会自动追加一次60%威力的复制释放",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "echo"}),
    ),
    "diamond_8": CardDef(
        id="diamond_8", name="铁阵徽章", suit=SUIT_DIAMOND, cost=3, rank=8,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="8秒内你场上的所有生物+20%生命，且更容易挡住路线",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "summon_buff"}),
    ),
    "diamond_10": CardDef(
        id="diamond_10", name="王冠机匣", suit=SUIT_DIAMOND, cost=3, rank=10,
        card_type=TYPE_EQUIPMENT, targeting=TARGET_SELF,
        description="9秒内每3秒回复1费与2步，共触发3次",
        cast_time=0.0,
        tags=frozenset({"equipment", "diamond", "resource"}),
    ),

    # ── 扩充梅花战术牌（剩余）────────────────────────────────────────────────
    "club_2": CardDef(
        id="club_2", name="后撤烟幕", suit=SUIT_CLUB, cost=1, rank=2,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="向后撤步并留下0.8秒烟幕，敌方锁定效率下降",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "move"}),
    ),
    "club_4": CardDef(
        id="club_4", name="诱导布阵", suit=SUIT_CLUB, cost=2, rank=4,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="下一张黑桃生物可放得更远，并获得4秒25%移速",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "summon_buff"}),
    ),
    "club_6": CardDef(
        id="club_6", name="曲射站位", suit=SUIT_CLUB, cost=3, rank=6,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="小幅位移并强化下一张红桃：射程+25%，且可穿透1个目标",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "move", "buff"}),
    ),
    "club_7": CardDef(
        id="club_7", name="截断墙标", suit=SUIT_CLUB, cost=3, rank=7,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="生成持续3秒的临时障碍物",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "obstacle"}),
    ),
    "club_8": CardDef(
        id="club_8", name="影步追身", suit=SUIT_CLUB, cost=3, rank=8,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="瞬移到最近己方单位或己方信标附近，并使下一次伤害+80",
        cast_time=0.0,
        tags=frozenset({"tactic", "club", "teleport"}),
    ),
    "club_9": CardDef(
        id="club_9", name="空场封锁", suit=SUIT_CLUB, cost=3, rank=9,
        card_type=TYPE_TACTIC, targeting=TARGET_NONE,
        description="制造持续3秒的减速区域，区域内敌人减速30%",
        cast_time=0.2,
        tags=frozenset({"tactic", "club", "slow_zone"}),
    ),
}

# ── 完整卡池（40张）────────────────────────────────────────────────────────────
FULL_CARD_POOL: list[str] = [
    # 红桃 ♥ 10张
    "fire_needle", "heart_2", "heart_3", "heart_4", "heart_5",
    "heart_6", "heart_7", "heart_8", "heart_9", "heart_10",
    # 黑桃 ♠ 10张
    "spade_1", "shield_bug", "spade_3", "spade_4", "spade_5",
    "spade_6", "spade_7", "spade_8", "spade_9", "spade_10",
    # 方片 ♦ 10张
    "diamond_1", "diamond_2", "diamond_3", "diamond_4", "diamond_5",
    "diamond_6", "diamond_7", "diamond_8", "diamond_9", "diamond_10",
    # 梅花 ♣ 10张
    "side_step", "club_2", "club_3", "club_4", "freeze_trap",
    "club_6", "club_7", "club_8", "club_9", "club_10",
]

# ── 伙伴卡定义（12张）──────────────────────────────────────────────────────────
@dataclass
class CompanionDef:
    id: str
    name: str
    suit: str
    description: str
    hp: int
    attack: int
    speed: float
    radius: int
    attack_cooldown: float = 1.5
    stationary: bool = False


COMPANION_DEFS: dict[str, CompanionDef] = {
    # 红桃伙伴
    "crimson_mage": CompanionDef(
        id="crimson_mage", name="绯焰术士", suit=SUIT_HEART,
        description="持续发射火弹；生命1000，远程输出型",
        hp=1000, attack=55, speed=50, radius=20, attack_cooldown=1.0,
    ),
    "disaster_singer": CompanionDef(
        id="disaster_singer", name="灾厄歌者", suit=SUIT_HEART,
        description="周围生成灼烧领域，敌人每秒受伤；生命900",
        hp=900, attack=45, speed=55, radius=18, attack_cooldown=1.2,
    ),
    "heart_priest": CompanionDef(
        id="heart_priest", name="心律祭司", suit=SUIT_HEART,
        description="每8秒给你一层120护盾；你打出红桃牌时追加小型火弹；生命850",
        hp=850, attack=40, speed=60, radius=18, attack_cooldown=1.5,
    ),
    # 黑桃伙伴
    "steel_horn": CompanionDef(
        id="steel_horn", name="钢鬃角王", suit=SUIT_SPADE,
        description="高生命大体积前排；生命1300",
        hp=1300, attack=80, speed=40, radius=28, attack_cooldown=1.8,
    ),
    "night_raven": CompanionDef(
        id="night_raven", name="夜鸦统领", suit=SUIT_SPADE,
        description="提升你所有黑桃单位15%攻击；自身为远程压制；生命1000",
        hp=1000, attack=60, speed=50, radius=20, attack_cooldown=1.2,
    ),
    "vine_mother": CompanionDef(
        id="vine_mother", name="缚地树母", suit=SUIT_SPADE,
        description="周期性释放藤蔓缠绕，帮助留人集火；生命1150",
        hp=1150, attack=50, speed=35, radius=24, attack_cooldown=2.0,
    ),
    # 方片伙伴
    "workshop_master": CompanionDef(
        id="workshop_master", name="工坊大师", suit=SUIT_DIAMOND,
        description="周期性部署小炮台或补给件，偏阵地战；生命950",
        hp=950, attack=50, speed=45, radius=20, attack_cooldown=1.5,
    ),
    "crystal_shield": CompanionDef(
        id="crystal_shield", name="晶盾执事", suit=SUIT_DIAMOND,
        description="定期给你和最近单位上护盾，增强换血能力；生命1050",
        hp=1050, attack=45, speed=40, radius=22, attack_cooldown=1.8,
    ),
    "war_arbiter": CompanionDef(
        id="war_arbiter", name="战械裁定者", suit=SUIT_DIAMOND,
        description="缩短你普通卡施法前摇，并让首张方片额外增强；生命900",
        hp=900, attack=55, speed=50, radius=20, attack_cooldown=1.3,
    ),
    # 梅花伙伴
    "shadow_walker": CompanionDef(
        id="shadow_walker", name="影步客", suit=SUIT_CLUB,
        description="会短距闪现追击低血目标，适合收尾；生命850",
        hp=850, attack=70, speed=80, radius=16, attack_cooldown=1.0,
    ),
    "trap_master": CompanionDef(
        id="trap_master", name="布陷师", suit=SUIT_CLUB,
        description="自动在关键路径放陷阱，限制对手移动；生命900",
        hp=900, attack=40, speed=45, radius=18, attack_cooldown=2.0,
    ),
    "chess_advisor": CompanionDef(
        id="chess_advisor", name="棋局军师", suit=SUIT_CLUB,
        description="周期性放置换位信标，并强化你的梅花牌效果；生命950",
        hp=950, attack=45, speed=50, radius=20, attack_cooldown=1.5,
    ),
}

# 完整伙伴池（12张）
FULL_COMPANION_POOL: list[str] = list(COMPANION_DEFS.keys())

# ── 默认卡组（10张，4种牌循环）────────────────────────────────────────────────
DEFAULT_DECK = [
    "side_step", "fire_needle", "shield_bug", "freeze_trap",
    "heart_2", "heart_3", "spade_1", "diamond_2",
    "club_10", "heart_10",
]

# 默认伙伴组（3张，每张不重复，覆盖红桃/黑桃/梅花三个花色）
DEFAULT_COMPANIONS = ["crimson_mage", "steel_horn", "shadow_walker"]
