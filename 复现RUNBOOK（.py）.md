# 复现 RUNBOOK：从零到"看见车在跑"

> 目标：30 分钟内，在自己的机器上把 chapt8 仿真跑起来，并确认 5 个节点、2 个话题、1 条 TF 都正常。
> 全部命令按顺序执行，**每个终端先 source**。

---

## 0. 每个终端都要先执行

```bash
source /opt/ros/humble/setup.bash
source ~/chapt8/chapt8_ws/install/setup.bash
```

> 路径按你自己的实际位置改。忘了 source 的典型症状：`ros2: command not found`。

---

## 1. 三条启动命令（顺序不能乱）

| 终端 | 命令 | 什么时候算"起来了" | 参考耗时 |
|---|---|---|---|
| T1 | `ros2 launch fishbot_description gazebo_sim.launch.py` | 另开终端 `ros2 topic echo /scan --once` 能出数据 | 10–20 s |
| T2 | `ros2 launch fishbot_navigation2 navigation2.launch.py` | `ros2 lifecycle get /amcl` 返回 `active [3]` | 约 20 s |
| T3 | `ros2 run fishbot_application init_robot_pose` | `ros2 run tf2_ros tf2_echo map laser_link` 出现 `At time` | 约 5 s |

### 为什么必须有 T3

chapt8 的 `map → odom` 不是开机就有的，**要 AMCL 收到初始位姿之后才开始发**。
不跑 T3，巡检会在 TF 那一项判红、其他三项全绿——这正是课上要讲的"同样的红，不同的因"。

> 别用 `autopartol.launch.py` 代替 T3：它里面的 `patrol_node` 一启动就等语音服务，
> 而 `speaker` 依赖 `espeakng` 和音频设备，起不来会永远卡在"语合成服务未上线，等待中。。。"。

---

## 2. 跑巡检

```bash
cd ~/chapt8_ops
python3 health_check.py
echo "退出码: $?"
```

健康态应看到：

```
[ OK ] 5/5 节点 · /scan 39.8Hz · /odom 99.7Hz · TF ✓ · 磁盘 55% · 耗时 11.9s
```

退出码含义：`0` 健康 / `1` 有问题 / `2` 环境没 source 好。

---

## 3. 四种状态（都实测过，课堂用）

### ① 健康

```
[ OK ] 5/5 节点 · /scan 39.8Hz · /odom 99.7Hz · TF ✓ · 磁盘 55% · 耗时 11.9s
```

### ② 关掉 Gazebo（最震撼的一屏）

关掉后 6 秒内跑：

```
[FAIL] 5/5 节点 · /scan 0.0Hz(<20) · /odom 0.0Hz(<50) · TF ✗ · 磁盘 55% · 耗时 15.7s
```

**五个节点全绿，两个话题归零。** 节点还在，是因为 DDS 发现缓存还没过期（约 10 秒）。
再等 20 秒跑同一条命令：

```
[FAIL] 3/5 节点 · /scan 0.0Hz(<20) · ...
```

`/gazebo` 和 `/fishbot_diff_drive_controller` 这时才变 false。
**两个结果都对，只是抓的是不同时刻。**

### ③ 只杀 `robot_state_publisher`

```
[FAIL] 5/5 节点 · /scan 40.0Hz · /odom 100.1Hz · TF ✗ · 磁盘 55% · 耗时 14.0s
```

节点全在、频率全对，只有 TF 红 —— 最干净的单点故障。

> chapt8 里 Nav2 的 11 个节点在**同一个进程** `/nav2_container` 里，
> 单独杀 `planner_server` 做不到，用这个代替，效果更好。

### ④ 忘了跑 `init_robot_pose`

```
[FAIL] 5/5 节点 · /scan 40.0Hz · /odom 100.0Hz · TF ✗ · 磁盘 55% · 耗时 11.6s
```

和 ③ **长得一模一样**——这就是运维里最真实的一幕：**同一个现象，两个根因**。

怎么区分：

```bash
ros2 node list | grep robot_state_publisher    # 在不在
ros2 lifecycle get /amcl                        # active 却查不到 map→odom = 没设位姿
```

---

## 4. 恢复

重新 `ros2 launch`，等 `/scan` 有数、`/amcl` active，再跑一次 `init_robot_pose`，
脚本变回 `[ OK ]`。**一定要演示恢复**，否则学生以为这只是个报警器。

---

## 5. 没跑通时按这个顺序查

| 现象 | 先查什么 | 命令 |
|---|---|---|
| 退出码 2，提示找不到 ros2 | 忘了 source | `echo $ROS_DISTRO` |
| 五项全 false、hz 全 0 | 仿真没起来 / `ROS_DOMAIN_ID` 不一致 | `ros2 node list`、`echo $ROS_DOMAIN_ID` |
| 只有 TF 红 | 没设初始位姿 | `ros2 lifecycle get /amcl` |
| 某话题偶发 0Hz | DDS 发现慢，等 10 秒再跑 | — |
| 节点数数到 60 多 | 上一次没清干净，叠了多套 | `pkill -f "[n]av2_container"` 再启动 |
| Gazebo 黑屏/起不来 | 虚拟机没显卡加速 | `export LIBGL_ALWAYS_SOFTWARE=1` |

---

## 6. 交作业要交什么

1. `report.json` 截图（健康态一次）
2. 一张故障态截图（关掉 Gazebo 后 6 秒内）
3. 200 字踩坑记录：想做什么 / 卡在哪 / 报错原文 / 怎么解决 / 下次怎么避免
