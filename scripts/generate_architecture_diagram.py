"""生成高清系统架构图（PNG），用于插入期末项目设计报告第 2 节。"""

from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc"]
        if bold
        else [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeui.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size=size)
    return ImageFont.load_default()


def _box(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int, int, int],
    title: str,
    lines: list[str],
    fill: tuple[int, int, int],
    outline: tuple[int, int, int],
    title_color: tuple[int, int, int] = (22, 46, 41),
    text_color: tuple[int, int, int] = (55, 82, 74),
) -> None:
    draw.rounded_rectangle(xy, radius=18, fill=fill, outline=outline, width=3)
    x0, y0, _, _ = xy
    draw.text((x0 + 20, y0 + 16), title, fill=title_color, font=_font(21, bold=True))
    y = y0 + 54
    for line in lines:
        draw.text((x0 + 20, y), line, fill=text_color, font=_font(16))
        y += 28


def _pill_label(
    draw: ImageDraw.ImageDraw,
    center: tuple[int, int],
    text: str,
    fg: tuple[int, int, int],
    bg: tuple[int, int, int] = (250, 252, 248),
) -> None:
    f = _font(15, bold=True)
    bbox = draw.textbbox((0, 0), text, font=f)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    cx, cy = center
    pad_x, pad_y = 10, 5
    draw.rounded_rectangle(
        [cx - tw // 2 - pad_x, cy - th // 2 - pad_y, cx + tw // 2 + pad_x, cy + th // 2 + pad_y],
        radius=8,
        fill=bg,
        outline=fg,
        width=1,
    )
    draw.text((cx - tw // 2, cy - th // 2 - 2), text, fill=fg, font=f)


def _polyline_arrow(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[int, int]],
    label: str = "",
    label_pos: tuple[int, int] | None = None,
    color: tuple[int, int, int] = (23, 73, 62),
) -> None:
    for i in range(len(points) - 1):
        draw.line([points[i], points[i + 1]], fill=color, width=3)
    sx, sy = points[-2]
    ex, ey = points[-1]
    angle = math.atan2(ey - sy, ex - sx)
    size = 12
    p1 = (ex - size * math.cos(angle - 0.45), ey - size * math.sin(angle - 0.45))
    p2 = (ex - size * math.cos(angle + 0.45), ey - size * math.sin(angle + 0.45))
    draw.polygon([points[-1], p1, p2], fill=color)
    if label:
        pos = label_pos or ((points[0][0] + points[-1][0]) // 2, (points[0][1] + points[-1][1]) // 2)
        _pill_label(draw, pos, label, fg=color)


def build_architecture_png(out_path: Path) -> Path:
    """绘制无任何文字重叠的 1860x980 端—云—模型—端闭环系统架构图。"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 1860, 980
    img = Image.new("RGB", (w, h), (250, 252, 248))
    draw = ImageDraw.Draw(img)

    # 顶栏标题
    draw.text((54, 28), "CueLearn 智能教育 App 系统架构与数据闭环图", fill=(22, 46, 41), font=_font(34, bold=True))
    draw.text(
        (54, 78),
        "端（Android RN/Expo）— 云（上海阿里云 ECS：Nginx + PocketBase + FastAPI）— 离线建模（Orange 3.41.0）",
        fill=(92, 114, 107),
        font=_font(19),
    )

    # ===== 区域 1：Android 客户端（x: 46..470）=====
    draw.rounded_rectangle([46, 134, 470, 926], radius=24, fill=(235, 244, 238), outline=(170, 204, 188), width=2)
    draw.text((70, 154), "Android 客户端（RN / Expo APK）", fill=(23, 73, 62), font=_font(20, bold=True))

    _box(
        draw,
        (70, 204, 446, 520),
        "三屏交互与自适应反馈 UI",
        [
            "• 学习页：导入本地 MP4 与 SRT/VTT",
            "• 播放字幕页：逐句高亮、点词查词收藏",
            "• 词本复习页：无提示首答 → AI 反馈",
            "  - 首答错：解析 + 回听原句 + 巩固题",
            "  - 高风险：建议回听原句并巩固",
            "  - 低风险：进入新语境迁移挑战",
            "  - 冷启动：显式普通复习 (default)",
            "• 我的页：统计与 round_id 三端对照",
        ],
        fill=(255, 255, 255),
        outline=(23, 73, 62),
    )

    _box(
        draw,
        (70, 610, 446, 896),
        "手机本地存储（零视频上云）",
        [
            "• 应用私有目录：MP4 视频与 SRT 字幕",
            "• 重启持久可播、原句秒级定位回听",
            "• SecureStore：安全保存登录 Token",
            "• 定向网络配置：仅放行 ECS 裸 IP",
            "• 按账号隔离本地媒体库与进度索引",
        ],
        fill=(255, 255, 255),
        outline=(114, 160, 142),
    )
    _polyline_arrow(draw, [(258, 520), (258, 610)], "本地读写与秒级回听", (258, 565))

    # ===== 区域 2：上海阿里云 ECS（x: 640..1240）=====
    draw.rounded_rectangle([640, 134, 1240, 926], radius=24, fill=(242, 248, 245), outline=(23, 73, 62), width=3)
    draw.text((666, 154), "上海阿里云 ECS（8.153.177.51:18080 · 2C2G）", fill=(23, 73, 62), font=_font(20, bold=True))

    _box(
        draw,
        (666, 204, 1214, 324),
        "Nginx 统一反代入口（监听 18080）",
        [
            "• 根路径 /   →  PocketBase (127.0.0.1:18090)",
            "• 路径 /ai/  →  FastAPI 推理 (127.0.0.1:18000)",
        ],
        fill=(23, 73, 62),
        outline=(16, 54, 45),
        title_color=(250, 252, 248),
        text_color=(213, 233, 223),
    )

    _box(
        draw,
        (666, 404, 1110, 614),
        "PocketBase v0.40.4 后端",
        [
            "• 认证 (users) 与 owner 权限隔离",
            "• 词本与原句 (vocabulary / contexts)",
            "• 行为明细 (study_behaviors) 去重",
            "• 复习审计 (review_rounds) 与加密题库",
            "• 管理后台 /_/ 实时展示数据动态",
        ],
        fill=(255, 255, 255),
        outline=(23, 73, 62),
    )

    _box(
        draw,
        (666, 694, 1110, 896),
        "FastAPI 业务与推理服务",
        [
            "• Python 3.13 + Orange3 3.41.0 单进程",
            "• PB Token 鉴权 + 服务端脱敏判分",
            "• 轮次开始前冻结 9 维防泄漏特征",
            "• 加载 .pkcls 输出 p_error 与动作",
        ],
        fill=(255, 255, 255),
        outline=(23, 73, 62),
    )

    # ECS 内部清晰无重叠路由箭头（右侧专用通道 x=1175 绕过 PocketBase 直达 FastAPI）
    _polyline_arrow(draw, [(888, 324), (888, 404)], "/api/ 与 /_/", (888, 364))
    _polyline_arrow(
        draw,
        [(1175, 324), (1175, 795), (1110, 795)],
        "/ai/review/*",
        (1175, 535),
    )
    _polyline_arrow(draw, [(888, 694), (888, 614)], "查历史 / 写预测与判分", (888, 654))

    # ===== 区域 3：离线建模（x: 1410..1814）=====
    draw.rounded_rectangle([1410, 134, 1814, 926], radius=24, fill=(254, 248, 236), outline=(214, 173, 92), width=2)
    draw.text((1434, 154), "离线建模与评估（开发机）", fill=(135, 93, 20), font=_font(20, bold=True))

    _box(
        draw,
        (1434, 240, 1790, 490),
        "匿名真实数据导出",
        [
            "• 过滤有效无提示首答样本",
            "• 学生脱敏为 S01..Sn",
            "• 输出 9 维作答前特征集",
            "• 文件：real_learning_data.csv",
            "• 生成样本分布与缺失摘要",
        ],
        fill=(255, 255, 255),
        outline=(185, 119, 14),
    )

    _box(
        draw,
        (1434, 600, 1790, 896),
        "Orange 3.41.0 训练与导出",
        [
            "• review_risk.ows（相对路径）",
            "• 按 learner_group 分组 CV",
            "• 对比 Constant / LR / Tree",
            "• 混淆矩阵与 Recall / F1",
            "• Save Model 导出 .pkcls",
            "• 线上 <1e-6 一致性校验",
        ],
        fill=(255, 255, 255),
        outline=(185, 119, 14),
    )
    _polyline_arrow(
        draw, [(1612, 490), (1612, 600)], "加载匿名 CSV 训练", (1612, 545), color=(135, 93, 20)
    )

    # ===== 跨区域宽通道箭头（完全无遮挡）=====
    _polyline_arrow(draw, [(446, 250), (666, 250)], "登录 / 收藏 / 行为上报", (556, 224))
    _polyline_arrow(draw, [(666, 305), (446, 305)], "判分 / p_error / 推荐", (556, 334))

    _polyline_arrow(
        draw,
        [(1110, 460), (1290, 460), (1290, 365), (1434, 365)],
        "导出匿名 CSV",
        (1325, 330),
        color=(135, 93, 20),
    )
    _polyline_arrow(
        draw,
        [(1434, 835), (1110, 835)],
        "部署 .pkcls 模型",
        (1325, 808),
        color=(135, 93, 20),
    )

    img.save(out_path, format="PNG")
    return out_path


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "delivery" / "assets" / "system_architecture.png"
    p = build_architecture_png(target)
    print(f"系统架构图生成成功：{p} ({p.stat().st_size} bytes)")
