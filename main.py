from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

app = FastAPI(title="SilverVideoGen API", version="1.0.0")


# ---------- 输入 Schema ----------
class GenerateRequest(BaseModel):
    category: str = Field(..., description="品类，如：羊毛大衣/针织开衫/裤子等")
    season: str = Field(..., description="季节，如：春/夏/秋/冬/春秋")
    core_need: str = Field(..., description="核心需求方向，如：舒适/保暖/宽松/百搭等")

    product_name: Optional[str] = None
    material: Optional[str] = None
    fit: Optional[str] = None
    colors: Optional[List[str]] = None
    price: Optional[str] = None
    size_info: Optional[str] = None
    selling_points: Optional[List[str]] = None
    scenes: Optional[List[str]] = None
    platforms: Optional[List[str]] = None
    duration_sec: Optional[int] = 45


# ---------- 工具函数：规则化生成（不依赖任何大模型也能跑） ----------
BANNED_WORDS = ["爆款", "抢疯了", "闭眼入", "错过后悔", "显年轻十岁", "抗衰", "医疗", "治", "焦虑", "奢华", "贵气拉满"]

DEFAULT_SCENES = ["买菜", "散步", "走亲访友", "社区活动"]

MATERIAL_MAP = {
    "棉": "亲肤透气，日常穿着不闷",
    "粘纤": "柔软垂顺，不僵硬，春秋穿轻便自然",
    "莫代尔": "贴身细腻，打底舒适",
    "羊毛": "更适合秋冬，保暖更踏实，外出不容易透风",
    "涤纶": "不易变形，好打理，日常穿省心",
    "混纺": "兼顾舒适与打理，日常更省心",
}

FIT_MAP = {
    "宽松": "不贴身不拘束，走路抬手更自然",
    "直筒": "线条干净，不显拖沓，日常好搭",
    "A字": "下摆自然，走路轻松，不紧绷",
    "修身": "更利落精神，但要强调不紧绷更舒适",
}


def sanitize(text: str) -> str:
    for w in BANNED_WORDS:
        text = text.replace(w, "")
    return text.strip()


def info_completeness(req: GenerateRequest) -> Dict[str, Any]:
    flags = {
        "category": bool(req.category),
        "season_or_scene": bool(req.season) or bool(req.scenes),
        "core_need": bool(req.core_need),
        "basic_attr": bool(req.material or req.fit or req.price or req.colors),
    }
    score = sum(1 for v in flags.values() if v)
    return {"flags": flags, "score": score}


def gentle_questions(req: GenerateRequest) -> List[str]:
    qs = []
    if not req.material:
        qs.append("方便补充一下材质或穿着感受吗？比如柔软、透气、保暖。")
    if not req.fit:
        qs.append("版型更偏宽松还是直筒呢？这样我能把活动感讲得更准确。")
    if not req.scenes:
        qs.append("主要打算在什么场景穿？比如买菜散步、走亲访友、旅游出行。")
    if not req.colors:
        qs.append("颜色偏好是深色稳重还是浅色清爽呢？")
    if not req.price:
        qs.append("大概价位区间是多少？我会把表达控制得更贴合。")
    return qs[:3]


def pick_scenes(req: GenerateRequest) -> List[str]:
    if req.scenes and len(req.scenes) > 0:
        return req.scenes[:3]
    return DEFAULT_SCENES[:3]


def build_selling_reasons(req: GenerateRequest, scenes: List[str]) -> List[str]:
    # 卖点优先级：舒适体验 > 版型包容 > 场景适配 > 价格合理 > 面料参数
    reasons = []

    mat = (req.material or "").strip() if req.material else ""
    fit = (req.fit or "").strip() if req.fit else ""

    # 1) 舒适体验（从材质/需求转译）
    if mat:
        exp = MATERIAL_MAP.get(mat, f"{mat}材质，穿着更舒服更踏实")
        reasons.append(f"{exp}，适合{req.season}日常穿")
    else:
        reasons.append(f"以{req.core_need}为主，穿着更自然，日常更省心")

    # 2) 版型包容
    if fit:
        exp = FIT_MAP.get(fit, f"{fit}版型，活动更方便")
        reasons.append(exp)
    else:
        reasons.append("版型以活动方便为主，不拘束，抬手走路更自然")

    # 3) 场景适配
    reasons.append(f"适合日常场景：{ '、'.join(scenes) }，穿出去得体不夸张")

    return [sanitize(r) for r in reasons[:3]]


def build_video(req: GenerateRequest, scenes: List[str], reasons: List[str]) -> Dict[str, Any]:
    dur = req.duration_sec or 45
    scene_text = "、".join(scenes[:2])

    hook = f"{req.season}衣服怎么选？{req.core_need}和得体，最重要。"
    hook = sanitize(hook)

    shots = [
        {
            "shot_id": 1,
            "time_range": "0-5s",
            "visual": f"中景：人物出门前拿起{req.category}，展示整体",
            "on_screen_text": f"{req.season}穿衣：{req.core_need}更重要",
            "voice_over": hook,
            "action": "展示衣服整体轮廓与上身第一眼效果"
        },
        {
            "shot_id": 2,
            "time_range": "6-18s",
            "visual": "近景：领口/肩背/面料细节，手触摸演示",
            "on_screen_text": "穿着舒服，才更耐穿",
            "voice_over": sanitize(reasons[0]),
            "action": "手摸面料，轻拉展示舒适与不僵硬"
        },
        {
            "shot_id": 3,
            "time_range": "19-32s",
            "visual": f"中景：户外走动（{scene_text}）镜头，展示活动幅度",
            "on_screen_text": "活动自然，不拘束",
            "voice_over": sanitize(reasons[1]),
            "action": "抬手转身、走路，展示不紧绷"
        },
        {
            "shot_id": 4,
            "time_range": "33-45s",
            "visual": "全景：基础搭配展示（打底+直筒裤/半身裙）",
            "on_screen_text": "日常好搭，穿着得体",
            "voice_over": sanitize(reasons[2]),
            "action": "展示完整搭配，镜头扫全身"
        }
    ]

    cta = "可以结合自己的尺码和常穿风格，选一件日常更好穿的。"

    return {
        "duration_sec": dur,
        "hook": hook,
        "shots": shots,
        "cta": sanitize(cta)
    }


def build_copy(req: GenerateRequest, scenes: List[str], reasons: List[str]) -> Dict[str, Any]:
    scene_text = "、".join(scenes[:2])

    douyin = sanitize(
        f"{req.season}想穿得{req.core_need}又得体，别选太花的。"
        f"{reasons[0]}；{reasons[1]}。"
        f"像{scene_text}这些日常场景穿着更实用，搭配打底+直筒裤就很干净。"
    )

    wechat = sanitize(
        f"{req.season}穿衣建议以{req.core_need}和实用为主。"
        f"{reasons[0]}，{reasons[1]}。"
        f"日常{ '、'.join(scenes[:3]) }都适合，整体更耐看耐穿。"
    )

    bullets = [
        sanitize(reasons[0]),
        sanitize(reasons[1]),
        sanitize(reasons[2]),
    ]

    titles = [
        sanitize(f"{req.season}{req.category}怎么选？{req.core_need}更重要"),
        sanitize(f"日常{scene_text}都合适的一件{req.category}"),
        sanitize(f"穿着自然不拘束，{req.season}更省心")
    ]

    return {
        "douyin": douyin,
        "wechat_channels": wechat,
        "ecommerce_bullets": bullets,
        "titles": titles
    }


def build_notes() -> Dict[str, Any]:
    return {
        "shooting_tips": [
            "用自然光或柔光，画面干净，突出穿着感觉",
            "镜头以中景+近景为主，重点展示活动幅度与版型",
            "字幕每句不超过14字，读起来更轻松"
        ],
        "editing_tips": [
            "节奏保持舒缓清晰，避免花哨特效",
            "转场以简单切镜为主，字幕跟随口播"
        ],
        "bgm_style": "温暖、舒缓、生活化"
    }


# ---------- API ----------
@app.get("/health")
def health():
    return {"ok": True}


@app.post("/generate")
def generate(req: GenerateRequest):
    comp = info_completeness(req)

    # 信息严重不足：<=1项
    if comp["score"] <= 1:
        return {
            "need_more_info": {
                "is_needed": True,
                "questions": gentle_questions(req)
            }
        }

    scenes = pick_scenes(req)
    reasons = build_selling_reasons(req, scenes)
    video = build_video(req, scenes, reasons)
    copy = build_copy(req, scenes, reasons)
    notes = build_notes()

    return {
        "selling_reasons": reasons,
        "video_script": video,
        "copywriting": copy,
        "production_notes": notes,
        "need_more_info": {"is_needed": False, "questions": []}
    }