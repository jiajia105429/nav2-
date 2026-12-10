#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""health_check.py —— chapt8 仿真工作站巡检脚本（第一课成品）

用法：
    source /opt/ros/humble/setup.bash
    source ~/chapt8/chapt8_ws/install/setup.bash
    python3 health_check.py          # 打印 JSON，并写 report.json
    echo "退出码: $?"                # 0=健康  1=有问题  2=环境没准备好

判据（改这三行就能适配任何机器人）：
    NODES   —— 目标点 → 轮子 这条链路上，必须在的节点
    TOPICS  —— 话题 → 期望的最低频率（Hz）
    TF_PAIR —— 必须能查到的坐标变换
"""

import json
import os
import shutil
import subprocess
import sys
import time

# ---------- ① 判据：全部来自 chapt8 实测，不是猜的 ----------
NODES = [
    "/gazebo",                       # 仿真世界 + 激光/相机/IMU
    "/amcl",                         # 定位
    "/planner_server",               # 全局规划
    "/controller_server",            # 局部控制
    "/fishbot_diff_drive_controller",# 底盘：把 cmd_vel 变成轮速 + 发 odom
]
TOPICS = {"/scan": 20.0, "/odom": 50.0}   # 实测标称 40Hz / 100Hz，阈值留一半余量
TF_PAIR = ("map", "laser_link")           # 覆盖图里整条链：map→odom→base_link→laser

SAMPLE_SEC = 5        # 每个话题最多等几秒（拿到第一行频率就提前返回）
TF_SEC = 5            # TF 最多等几秒（同样提前返回）
DISK_LIMIT = 90       # 磁盘使用率红线（%）


# ---------- ② 工具：跑一条命令，拿 stdout；出错一律当"没结果" ----------
def run(cmd, timeout=12):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout
    except Exception:
        return ""


def parse_hz(text):
    """从 `ros2 topic hz` 的输出里取最后一条 average rate"""
    hz = 0.0
    for line in text.splitlines():
        if "average rate" in line:
            try:
                hz = float(line.split(":")[1].strip())
            except (ValueError, IndexError):
                pass
    return hz


# ---------- ③ 四项检查，一项一个函数 ----------
def check_nodes():
    alive = set(run("ros2 node list").split())
    return {n: (n in alive) for n in NODES}


def check_topics():
    result = {}
    for topic, min_hz in TOPICS.items():
        # grep -m1：拿到第一行结果就退出，不用傻等满 SAMPLE_SEC
        text = run(f"timeout {SAMPLE_SEC} ros2 topic hz {topic} --window 20 "
                   f"| grep -m1 'average rate'",
                   timeout=SAMPLE_SEC + 5)
        hz = parse_hz(text)
        result[topic] = {"hz": round(hz, 1), "expect": min_hz, "ok": hz >= min_hz}
    return result


def check_tf():
    a, b = TF_PAIR
    text = run(f"timeout {TF_SEC} ros2 run tf2_ros tf2_echo {a} {b} "
               f"| grep -m1 'At time'", timeout=TF_SEC + 4)
    return {"chain": f"{a}->{b}", "ok": "At time" in text}


def check_disk():
    lines = run("df -h /").strip().splitlines()
    if len(lines) < 2:
        return "?", False
    cols = lines[-1].split()
    if len(cols) < 5 or not cols[4].endswith("%"):
        return "?", False
    percent = cols[4]
    return percent, int(percent.rstrip("%")) < DISK_LIMIT


# ---------- ④ 汇总 + 输出 ----------
def summary_line(report):
    """一行中文结论，给共享屏幕时用（JSON 是给机器看的，这行是给人看的）"""
    nodes_ok = sum(report["nodes"].values())
    node_txt = "%d/%d 节点" % (nodes_ok, len(report["nodes"]))
    parts = []
    for topic, info in report["topics"].items():
        tag = "" if info["ok"] else "(<%g)" % info["expect"]
        parts.append("%s %sHz%s" % (topic, info["hz"], tag))
    topic_txt = " · ".join(parts)
    tf_txt = "TF ✓" if report["tf"]["ok"] else "TF ✗"
    head = "[ OK ]" if report["ok"] else "[FAIL]"
    return (f"{head} {node_txt} · {topic_txt} · {tf_txt} · "
            f"磁盘 {report['disk']} · 耗时 {report['cost_s']}s")


def main():
    if shutil.which("ros2") is None:
        print("找不到 ros2 命令：先 source /opt/ros/humble/setup.bash\n"
              "                    source ~/chapt8/chapt8_ws/install/setup.bash",
              file=sys.stderr)
        return 2

    t0 = time.time()
    report = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "host": os.uname().nodename,
        "nodes": check_nodes(),
        "topics": check_topics(),
        "tf": check_tf(),
    }
    report["disk"], disk_ok = check_disk()
    report["ok"] = (all(report["nodes"].values())
                    and all(v["ok"] for v in report["topics"].values())
                    and report["tf"]["ok"]
                    and disk_ok)
    report["cost_s"] = round(time.time() - t0, 1)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    with open("report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(summary_line(report), file=sys.stderr)

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
