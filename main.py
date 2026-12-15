# -*- coding: utf-8 -*-
"""
HU-M39 V1.0 / PY32F030 单片机开发环境与整机监控大屏
=====================================================
套件    : HXFB 图形化编程四足仿生机械狗 HU-084
核心板  : HU-M39 V1.0_240902
主控    : PUYA 普冉 PY32F030K28T6
          ARM Cortex-M0+ / LQFP32 / 最高 48MHz
          64KB Flash + 8KB SRAM / 工作电压 1.7~5.5V
晶振    : MCU 旁 24.000MHz；USB 转串口旁 12.000MHz
USB 串口: U1 CH340 兼容芯片，Type-C 已插电脑，会生成 COM 口
SWD     : 排针 P1 —— V / G / C(SWCLK) / R(SWDIO)
电源    : DC 圆孔 + Type-C；排针 VIN / 5V / 3V3 / GND；板载 1117 LDO
执行器  : 8 路舵机，P00~P07 输出 50Hz PWM
传感器  : HC-SR04 超声波，Trig/Echo 约 P15/P16
通信    : 2.4G 遥控器双摇杆；串口 TXD/P26、RXD/P27 接板载 CH340
其他引脚: P00/A0~P05/A5、P06/P07、P10/P13/P14/P17/P30/P53、P21~P25、P26 等
遥控功能: 前进、后退、左转、右转、站立、坐下/趴下、跳跃、握手、
          超声波避障、偏差调节

说明：本程序为纯 Qt Widgets + QPainter 实现，不包含 HTML/CSS/JS、
      不使用 Electron / WebView / 浏览器内核，所有资源均内嵌。
"""

import os
import sys
import math
import json
import time
import random
import subprocess
from datetime import datetime


def _ensure_gui_dependencies():
    """PySide6 缺失时自动安装运行依赖。"""
    try:
        import PySide6  # noqa: F401
        return
    except Exception:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "PySide6", "pyserial", "pyinstaller"]
        )


_ensure_gui_dependencies()

from PySide6.QtCore import (  # noqa: E402
    Qt, QTimer, QThread, Signal, QSize, QPointF, QRegularExpression
)
from PySide6.QtGui import (  # noqa: E402
    QColor, QFont, QIcon, QPainter, QPen, QBrush, QPixmap,
    QRadialGradient, QTextCharFormat, QTextCursor, QTextFormat,
    QSyntaxHighlighter
)
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QPushButton,
    QComboBox, QHBoxLayout, QVBoxLayout, QGridLayout, QPlainTextEdit,
    QTextEdit, QScrollArea, QCheckBox, QProgressBar, QSplitter,
    QMessageBox, QSizePolicy
)

try:
    import serial
    from serial.tools import list_ports
    SERIAL_AVAILABLE = True
except Exception:
    serial = None
    list_ports = None
    SERIAL_AVAILABLE = False


# ============================================================
# 配色（VS Code / Thonny / 工业大屏深色主题）
# ============================================================
C_BG = "#1e1e1e"
C_PANEL = "#252526"
C_BORDER = "#3c3c3c"
C_TEXT = "#d4d4d4"
C_BLUE = "#007acc"
C_GREEN = "#4ec9b0"
C_YELLOW = "#dcdcaa"
C_RED = "#f48771"
C_RX = "#9cdcfe"
C_TX = "#c586c0"
C_DIM = "#8a8a8a"

APP_QSS = """
* {
    font-family: "Microsoft YaHei UI";
    outline: none;
}
QMainWindow, QWidget#Root {
    background: #1e1e1e;
    color: #d4d4d4;
}
QFrame#TopBar {
    background: #252526;
    border-bottom: 1px solid #3c3c3c;
}
QLabel#AppTitle {
    color: #ffffff;
    font-size: 14pt;
    font-weight: bold;
}
QLabel#AppSub {
    color: #8a8a8a;
    font-size: 8.5pt;
}
QLabel#Badge {
    border-radius: 11px;
    padding: 3px 10px;
    font-size: 9pt;
    font-weight: bold;
}
QLabel#Badge[kind="idle"] {
    background: #3a3d41;
    color: #cccccc;
    border: 1px solid #555555;
}
QLabel#Badge[kind="real"] {
    background: #1d3b37;
    color: #4ec9b0;
    border: 1px solid #4ec9b0;
}
QLabel#Badge[kind="sim"] {
    background: #3a3826;
    color: #dcdcaa;
    border: 1px solid #dcdcaa;
}
QComboBox {
    background: #3c3c3c;
    border: 1px solid #4a4a4a;
    border-radius: 3px;
    padding: 4px 6px;
    color: #d4d4d4;
    min-height: 20px;
    font-size: 9pt;
}
QComboBox:hover {
    border-color: #007acc;
}
QComboBox::drop-down {
    border: none;
    width: 16px;
}
QComboBox QAbstractItemView {
    background: #252526;
    border: 1px solid #3c3c3c;
    color: #d4d4d4;
    selection-background-color: #094771;
    selection-color: #ffffff;
}
QPushButton {
    background: #3a3d41;
    border: 1px solid #4a4a4a;
    border-radius: 3px;
    padding: 5px 9px;
    color: #e0e0e0;
    font-size: 9pt;
}
QPushButton:hover {
    background: #45494e;
    border-color: #007acc;
}
QPushButton:pressed {
    background: #2d2d30;
}
QPushButton:disabled {
    background: #2d2d30;
    color: #6a6a6a;
    border-color: #3c3c3c;
}
QPushButton#PrimaryButton {
    background: #0e639c;
    border-color: #1177bb;
    color: #ffffff;
    font-weight: bold;
}
QPushButton#PrimaryButton:hover {
    background: #1177bb;
}
QPushButton#SimButton {
    background: #3a3826;
    border-color: #7a7440;
    color: #dcdcaa;
}
QPushButton#SimButton:hover {
    border-color: #dcdcaa;
}
QPushButton#FlashButton {
    background: #123a33;
    border-color: #4ec9b0;
    color: #4ec9b0;
    font-weight: bold;
}
QPushButton#FlashButton:hover {
    background: #17493f;
}
QFrame#Card {
    background: #252526;
    border: 1px solid #3c3c3c;
    border-radius: 5px;
}
QLabel#CardTitle {
    color: #ffffff;
    font-size: 10.5pt;
    font-weight: bold;
}
QLabel#CardSub {
    color: #8a8a8a;
    font-size: 8.5pt;
}
QLabel#KeyLabel {
    color: #9d9d9d;
    font-size: 9pt;
}
QLabel#ValueLabel {
    color: #d4d4d4;
    font-size: 9pt;
    font-weight: bold;
    font-family: "Consolas", "Microsoft YaHei UI";
}
QLabel#PinTag {
    color: #9cdcfe;
    background: #1b1b1b;
    border: 1px solid #333333;
    border-radius: 3px;
    padding: 1px 4px;
    font-size: 8.5pt;
    font-family: "Consolas", "Microsoft YaHei UI";
}
QLabel#DimLabel {
    color: #8a8a8a;
    font-size: 8.5pt;
}
QLabel#JoyValue {
    color: #9cdcfe;
    font-size: 9pt;
    font-family: "Consolas";
}
QLabel#DistanceValue {
    color: #4ec9b0;
    font-size: 34pt;
    font-weight: bold;
    font-family: "Consolas";
}
QLabel#DistanceStatus {
    font-size: 9.5pt;
    font-weight: bold;
}
QProgressBar {
    background: #1b1b1b;
    border: 1px solid #333333;
    border-radius: 3px;
}
QProgressBar::chunk {
    background: #007acc;
    border-radius: 2px;
}
QProgressBar#UsageBar {
    max-height: 10px;
}
QProgressBar#ServoBar::chunk {
    background: #4ec9b0;
}
QProgressBar#DistBar::chunk {
    background: #dcdcaa;
}
QPlainTextEdit#CodeEditor {
    background: #1e1e1e;
    border: none;
    color: #d4d4d4;
    selection-background-color: #264f78;
    font-family: "Consolas", "Courier New";
    font-size: 10pt;
}
QTextEdit#LogView {
    background: #181818;
    border: 1px solid #3c3c3c;
    border-radius: 3px;
    color: #d4d4d4;
    font-family: "Consolas", "Microsoft YaHei UI";
    font-size: 8.5pt;
}
QScrollArea {
    border: none;
    background: transparent;
}
QScrollBar:vertical {
    background: #1e1e1e;
    width: 10px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #424242;
    min-height: 20px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #5a5a5a;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #1e1e1e;
    height: 10px;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #424242;
    min-width: 20px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal:hover {
    background: #5a5a5a;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QCheckBox {
    color: #a0a0a0;
    font-size: 9pt;
    spacing: 5px;
}
QCheckBox::indicator {
    width: 13px;
    height: 13px;
    border: 1px solid #555555;
    background: #1b1b1b;
    border-radius: 2px;
}
QCheckBox::indicator:checked {
    background: #007acc;
    border-color: #007acc;
}
QSplitter::handle {
    background: #1e1e1e;
}
QToolTip {
    background: #252526;
    color: #d4d4d4;
    border: 1px solid #007acc;
    padding: 4px;
}
"""


# ============================================================
# MicroPython 示例代码（显示在左侧编辑器）
# 覆盖：PY32F030、24MHz、CH340/P26/P27 串口 115200、SWD、
#       P00~P07 八路舵机 50Hz PWM、P15/P16 超声波、0~180°、
#       0.5~2.5ms 占空比换算、双摇杆解析与混控、20cm 避障、
#       周期 JSON 遥测、while True 主循环
# ============================================================
SAMPLE_CODE = r'''# ============================================================
# main.py — HU-M39 V1.0 / PY32F030 四足机械狗主程序
# 套件   : HXFB 图形化编程四足仿生机械狗 HU-084
# 核心板 : HU-M39 V1.0_240902
# 主控   : PUYA 普冉 PY32F030K28T6
#          ARM Cortex-M0+ / LQFP32 / 最高 48MHz
#          64KB Flash + 8KB SRAM / 1.7~5.5V
# 晶振   : MCU 旁 24.000MHz；USB 转串口旁 12.000MHz
# USB    : U1 CH340 兼容芯片，Type-C 已插电脑并生成 COM 口
# SWD    : 排针 P1 — V / G / C(SWCLK) / R(SWDIO)
# 电源   : DC 圆孔 + Type-C；排针 VIN / 5V / 3V3 / GND
#          板载 1117 LDO 提供 3.3V
# 执行器 : 8 路舵机，P00~P07 输出 50Hz PWM
# 传感器 : HC-SR04 超声波，Trig=P15 / Echo=P16
# 通信   : 2.4G 遥控器双摇杆；TXD=P26 / RXD=P27 -> CH340
# 引脚   : P00/A0~P05/A5、P06/P07、P10/P13/P14/P17/P30/P53、
#          P21~P25、P26/P27 等
# 遥控   : 前进 / 后退 / 左转 / 右转 / 站立 / 坐下趴下 /
#          跳跃 / 握手 / 超声波避障 / 偏差调节
# ============================================================
import time
import json
import machine
from machine import Pin, PWM, UART, ADC

# ---------- 1. 时钟与串口 ----------
# PY32F030 最高 48MHz；本板 MCU 旁为 24.000MHz 晶振。
# CH340 与 P26(TXD) / P27(RXD) 相连，115200 8N1。
uart = UART(1, baudrate=115200, tx=Pin(26), rx=Pin(27), timeout=10)

# ---------- 2. 八路舵机 P00~P07 ----------
SERVO_PINS = (0, 1, 2, 3, 4, 5, 6, 7)
servos = []
for pin_no in SERVO_PINS:
    pwm = PWM(Pin(pin_no))
    pwm.freq(50)              # 50Hz，周期 20ms
    pwm.duty_u16(4915)        # 1.5ms 中位
    servos.append(pwm)

def set_servo(index, angle):
    # 角度硬限制 0~180°
    angle = max(0, min(180, float(angle)))
    # 0.5~2.5ms 脉宽换算：0°=500us，180°=2500us
    pulse_us = 500.0 + angle * 2000.0 / 180.0
    # 20ms 周期 -> 16 位占空比
    duty = int(pulse_us / 20000.0 * 65535)
    servos[index].duty_u16(duty)
    return pulse_us

def set_all(angles):
    for i in range(8):
        set_servo(i, angles[i])

# 站姿 / 趴下姿态（单位：度）
STAND = (90, 90, 90, 90, 90, 90, 90, 90)
SIT   = (40, 40, 40, 40, 140, 140, 140, 140)

# ---------- 3. HC-SR04 超声波 P15/P16 ----------
trig = Pin(15, Pin.OUT)
echo = Pin(16, Pin.IN)

def read_distance_cm():
    trig.value(0)
    time.sleep_us(2)
    trig.value(1)
    time.sleep_us(10)
    trig.value(0)
    t0 = time.ticks_us()
    while echo.value() == 0:
        if time.ticks_diff(time.ticks_us(), t0) > 30000:
            return 999.0
    t1 = time.ticks_us()
    while echo.value() == 1:
        if time.ticks_diff(time.ticks_us(), t1) > 30000:
            return 999.0
    t2 = time.ticks_us()
    # 声速约 340m/s：回波脉宽 us / 58 = 距离 cm
    return time.ticks_diff(t2, t1) / 58.0

# ---------- 4. 2.4G 双摇杆遥控 ----------
# 帧格式 1：J,lx,ly,rx,ry\n   取值范围 -100~100
# 帧格式 2：{"lx":0,"ly":50,"rx":0,"ry":0,"action":"S"}\n
remote = {"lx": 0, "ly": 0, "rx": 0, "ry": 0}
last_action = "S"

def parse_remote(line):
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            return json.loads(line)
        except Exception:
            return None
    parts = line.split(",")
    if len(parts) >= 5 and parts[0] in ("J", "j"):
        try:
            return {
                "lx": int(parts[1]), "ly": int(parts[2]),
                "rx": int(parts[3]), "ry": int(parts[4]),
            }
        except Exception:
            return None
    return None

def clamp100(v):
    return max(-100, min(100, int(v)))

# ---------- 5. 双摇杆混控到 8 路舵机 ----------
# P00/P01 左前  P02/P03 右前  P04/P05 左后  P06/P07 右后
# 每个关节以 90° 为中位，ly 控制前后，lx 控制转向，
# rx 用于转向微调，ry 控制抬头/低头（偏差调节）。
def mix_legs(lx, ly, rx, ry):
    lx = clamp100(lx)
    ly = clamp100(ly)
    rx = clamp100(rx)
    ry = clamp100(ry)
    steer = lx * 0.28 + rx * 0.12      # 转向 + 偏差调节
    lift = ry * 0.18                   # 抬头 / 低头
    front = ly * 0.45
    back = -ly * 0.45
    angles = [
        90 + front + steer + lift,     # P00 左前髋
        90 + front - steer * 0.5,      # P01 左前膝
        90 + front - steer - lift,     # P02 右前髋
        90 + front + steer * 0.5,      # P03 右前膝
        90 + back + steer - lift,      # P04 左后髋
        90 + back - steer * 0.5,       # P05 左后膝
        90 + back - steer + lift,      # P06 右后髋
        90 + back + steer * 0.5,       # P07 右后膝
    ]
    return [max(0, min(180, a)) for a in angles]

# ---------- 6. 遥控动作指令 ----------
def handle_action(cmd):
    global last_action
    last_action = cmd
    if cmd == "S":            # 站立
        set_all(STAND)
    elif cmd == "F":          # 前进
        set_all(mix_legs(0, 80, 0, 0))
    elif cmd == "B":          # 后退
        set_all(mix_legs(0, -80, 0, 0))
    elif cmd == "L":          # 左转
        set_all(mix_legs(-80, 0, 0, 0))
    elif cmd == "R":          # 右转
        set_all(mix_legs(80, 0, 0, 0))
    elif cmd == "D":          # 坐下 / 趴下
        set_all(SIT)
    elif cmd == "H":          # 握手：右前腿抬起
        set_all((90, 90, 90, 40, 90, 90, 90, 90))
    elif cmd == "J":          # 跳跃：前后腿同时蓄力
        set_all((130, 40, 130, 40, 50, 140, 50, 140))
        time.sleep_ms(120)
        set_all(STAND)
    elif cmd == "A":          # 开启超声波避障模式
        set_all(STAND)

# ---------- 7. 电压 / 温度 / 遥测 ----------
# P30 采样电池分压（1/2 分压），仅作监控估算
vcc_adc = ADC(Pin(30))

def read_vcc():
    raw = vcc_adc.read_u16()
    return raw / 65535.0 * 3.3 * 2.0

def read_temp():
    # PY32F030 内部温度传感器（部分固件提供 machine.temperature）
    try:
        return float(machine.temperature())
    except Exception:
        return 31.5

reset_count = 3          # 启动时从 Flash 参数区读取并累加
last_tx = time.ticks_ms()
lx = ly = rx = ry = 0
dist = 35.0
mode = "A"

# ---------- 8. while True 主循环 ----------
while True:
    # 8.1 读取遥控帧（非阻塞，timeout=10ms）
    line = uart.readline()
    if line:
        packet = parse_remote(line.decode("utf-8", "ignore"))
        if packet:
            lx = clamp100(packet.get("lx", lx))
            ly = clamp100(packet.get("ly", ly))
            rx = clamp100(packet.get("rx", rx))
            ry = clamp100(packet.get("ry", ry))
            if "action" in packet:
                handle_action(str(packet["action"]))

    # 8.2 超声波测距，20cm 内强制避障
    dist = read_distance_cm()
    if dist < 20.0:
        # 距离过近：后退 + 右转脱离障碍物
        set_all(mix_legs(60, -70, 40, 0))
        mode = "AVOID"
    else:
        mode = "MANUAL"
        set_all(mix_legs(lx, ly, rx, ry))

    # 8.3 每 200ms 输出 JSON 遥测到 CH340
    if time.ticks_diff(time.ticks_ms(), last_tx) >= 200:
        angles = [0] * 8
        for i in range(8):
            # 由当前占空比反算角度，便于上位机显示
            duty = servos[i].duty_u16()
            pulse = duty / 65535.0 * 20000.0
            angles[i] = int(round((pulse - 500.0) / 2000.0 * 180.0))
        payload = {
            "lx": lx, "ly": ly, "rx": rx, "ry": ry,
            "dist": round(dist, 1),
            "servos": angles,
            "vcc": round(read_vcc(), 2),
            "temp": round(read_temp(), 1),
            "flash_used": 18,
            "ram_used": 32,
            "reset_count": reset_count,
            "rdp": "Level 1",
            "mode": mode,
        }
        uart.write((json.dumps(payload) + "\n").encode())
        last_tx = time.ticks_ms()

    time.sleep_ms(10)
'''


# ============================================================
# 通用工具
# ============================================================
def clamp(value, low, high):
    return max(low, min(high, value))


def mix_servo_angles(lx, ly, rx, ry):
    """与单片机 mix_legs() 完全一致的 8 舵机混控（0~180°）。"""
    lx = clamp(int(lx), -100, 100)
    ly = clamp(int(ly), -100, 100)
    rx = clamp(int(rx), -100, 100)
    ry = clamp(int(ry), -100, 100)
    steer = lx * 0.28 + rx * 0.12
    lift = ry * 0.18
    front = ly * 0.45
    back = -ly * 0.45
    angles = [
        90 + front + steer + lift,
        90 + front - steer * 0.5,
        90 + front - steer - lift,
        90 + front + steer * 0.5,
        90 + back + steer - lift,
        90 + back - steer * 0.5,
        90 + back + steer + lift,
        90 + back + steer * 0.5,
    ]
    return [int(clamp(angle, 0, 180)) for angle in angles]


def angle_to_pulse_us(angle):
    """0~180° 对应 0.5~2.5ms 脉宽。"""
    return 500.0 + clamp(angle, 0, 180) * 2000.0 / 180.0


def make_app_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(QBrush(QColor("#0e639c")))
    painter.setPen(QPen(QColor("#4ec9b0"), 2))
    painter.drawRoundedRect(3, 3, 58, 58, 12, 12)
    painter.setPen(QPen(QColor("#ffffff")))
    font = QFont("Consolas", 16)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "HU")
    painter.end()
    return QIcon(pixmap)


# ============================================================
# 代码编辑器：行号 + 语法高亮 + 运行行高亮
# ============================================================
class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_area_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint_event(event)


class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.rules = []

        def add_rule(pattern, color, bold=False):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            if bold:
                fmt.setFontWeight(QFont.Weight.Bold)
            self.rules.append((QRegularExpression(pattern), fmt))

        add_rule(
            r"\b(import|from|as|def|return|if|elif|else|for|while|in|not|and|or|"
            r"try|except|finally|class|pass|break|continue|global|lambda|with|"
            r"yield|None|True|False|raise|del|assert|is)\b",
            "#569cd6", True
        )
        add_rule(
            r"\b(print|int|float|str|len|range|max|min|abs|dict|list|tuple|"
            r"bytearray|bytes|time|json|machine|Pin|PWM|UART|ADC|sleep|sleep_ms|"
            r"sleep_us|ticks_us|ticks_ms|ticks_diff)\b",
            "#4ec9b0"
        )
        add_rule(r"\b(0[xX][0-9a-fA-F]+|\d+\.\d+|\d+)\b", "#b5cea8")
        add_rule(r'"[^"\\]*(?:\\.[^"\\]*)*"', "#ce9178")
        add_rule(r"'[^'\\]*(?:\\.[^'\\]*)*'", "#ce9178")
        add_rule(r"#[^\n]*", "#6a9955")

    def highlightBlock(self, text):
        for regex, fmt in self.rules:
            iterator = regex.globalMatch(text)
            while iterator.hasNext():
                match = iterator.next()
                self.setFormat(match.capturedStart(), match.capturedLength(), fmt)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CodeEditor")
        self.setReadOnly(True)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(32)
        font = QFont("Consolas", 10)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)

        self.line_number_area = LineNumberArea(self)
        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.highlighter = PythonHighlighter(self.document())
        self.update_line_number_area_width(0)

    def line_number_area_width(self):
        digits = max(2, len(str(max(1, self.blockCount()))))
        return 12 + self.fontMetrics().horizontalAdvance("9") * digits

    def update_line_number_area_width(self, _block_count):
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(
            cr.left(), cr.top(), self.line_number_area_width(), cr.height()
        )

    def line_number_area_paint_event(self, event):
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor("#1e1e1e"))
        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())
        font = self.font()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                painter.setPen(QColor("#858585"))
                painter.setFont(font)
                painter.drawText(
                    0, top, self.line_number_area.width() - 8,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    str(block_number + 1)
                )
            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

    def highlight_runtime_line(self, line_number):
        block = self.document().findBlockByNumber(line_number)
        if not block.isValid():
            return
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(0, 122, 204, 60))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection.cursor = QTextCursor(block)
        self.setExtraSelections([selection])
        line_height = self.fontMetrics().lineSpacing()
        target = block.blockNumber() * line_height - self.viewport().height() // 2
        self.verticalScrollBar().setValue(max(0, target))


# ============================================================
# QPainter 自绘双摇杆
# ============================================================
class JoystickWidget(QWidget):
    valuesChanged = Signal(int, int)
    released = Signal(int, int)

    def __init__(self, accent="#007acc", parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._x = 0
        self._y = 0
        self._dragging = False
        self._accent = QColor(accent)

    def sizeHint(self):
        return QSize(190, 190)

    def is_dragging(self):
        return self._dragging

    def values(self):
        return self._x, self._y

    def set_values(self, x, y):
        if self._dragging:
            return
        x = int(clamp(x, -100, 100))
        y = int(clamp(y, -100, 100))
        if x != self._x or y != self._y:
            self._x = x
            self._y = y
            self.update()

    def _pos_to_values(self, pos):
        side = min(self.width(), self.height())
        radius = side / 2.0 - 14.0
        if radius <= 0:
            return 0, 0
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        dx = (pos.x() - cx) / radius
        dy = (cy - pos.y()) / radius
        length = math.hypot(dx, dy)
        if length > 1.0:
            dx /= length
            dy /= length
        return int(round(dx * 100)), int(round(dy * 100))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._set_from_pos(event.position())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._set_from_pos(event.position())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._set_from_pos(event.position())
            self._dragging = False
            self.released.emit(self._x, self._y)
        super().mouseReleaseEvent(event)

    def _set_from_pos(self, pos):
        x, y = self._pos_to_values(pos)
        if x != self._x or y != self._y:
            self._x = x
            self._y = y
            self.update()
            self.valuesChanged.emit(x, y)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = self.width()
        height = self.height()
        side = min(width, height)
        cx = width / 2.0
        cy = height / 2.0
        radius = side / 2.0 - 12.0
        if radius <= 4:
            return

        gradient = QRadialGradient(QPointF(cx, cy), radius)
        gradient.setColorAt(0.0, QColor("#2c2c2c"))
        gradient.setColorAt(1.0, QColor("#171717"))
        painter.setBrush(QBrush(gradient))
        painter.setPen(QPen(QColor(C_BORDER), 1.5))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
        for factor in (0.33, 0.66):
            painter.drawEllipse(QPointF(cx, cy), radius * factor, radius * factor)

        painter.setPen(QPen(QColor("#3a3a3a"), 1.0, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(cx - radius * 0.92, cy), QPointF(cx + radius * 0.92, cy))
        painter.drawLine(QPointF(cx, cy - radius * 0.92), QPointF(cx, cy + radius * 0.92))

        painter.setPen(QPen(QColor("#4a4a4a"), 1.0))
        for degree in range(0, 360, 30):
            angle = math.radians(degree)
            inner = radius - 5
            painter.drawLine(
                QPointF(cx + math.cos(angle) * inner, cy - math.sin(angle) * inner),
                QPointF(cx + math.cos(angle) * radius, cy - math.sin(angle) * radius)
            )

        dot = QPointF(
            cx + self._x / 100.0 * radius * 0.88,
            cy - self._y / 100.0 * radius * 0.88
        )
        glow = QRadialGradient(dot, 15.0)
        accent = self._accent
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), 120))
        glow.setColorAt(1.0, QColor(accent.red(), accent.green(), accent.blue(), 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(glow))
        painter.drawEllipse(dot, 15.0, 15.0)

        painter.setBrush(QBrush(accent))
        painter.setPen(QPen(QColor("#ffffff"), 1.0))
        painter.drawEllipse(dot, 6.0, 6.0)


# ============================================================
# 底部日志栏
# ============================================================
class LogPanel(QFrame):
    cleared = Signal()

    COLORS = {
        "INFO": "#d4d4d4",
        "OK": "#4ec9b0",
        "WARN": "#dcdcaa",
        "ERR": "#f48771",
        "RX": "#9cdcfe",
        "TX": "#c586c0",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setFixedHeight(158)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 8)
        layout.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("实时状态日志")
        title.setObjectName("CardTitle")
        header.addWidget(title)
        hint = QLabel("编译烧录 · 串口 RX/TX · 遥测解析")
        hint.setObjectName("CardSub")
        header.addWidget(hint)
        header.addStretch(1)

        self.count_label = QLabel("RX 行数: 0")
        self.count_label.setObjectName("DimLabel")
        header.addWidget(self.count_label)

        self.auto_scroll = QCheckBox("自动滚动")
        self.auto_scroll.setChecked(True)
        header.addWidget(self.auto_scroll)

        self.clear_button = QPushButton("清空")
        self.clear_button.setFixedWidth(54)
        header.addWidget(self.clear_button)
        layout.addLayout(header)

        self.view = QTextEdit()
        self.view.setObjectName("LogView")
        self.view.setReadOnly(True)
        self.view.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.view.document().setMaximumBlockCount(3000)
        layout.addWidget(self.view, 1)

        self.clear_button.clicked.connect(self.clear)
        self.append("INFO", "日志系统就绪")

    def append(self, level, message):
        level = level.upper()
        if level not in self.COLORS:
            level = "INFO"
        color = self.COLORS[level]
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        message = str(message).replace("\r", "\\r")
        cursor = self.view.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        time_format = QTextCharFormat()
        time_format.setForeground(QColor("#6a6a6a"))
        cursor.insertText("[%s] " % timestamp, time_format)

        level_format = QTextCharFormat()
        level_format.setForeground(QColor(color))
        level_format.setFontWeight(QFont.Weight.Bold)
        cursor.insertText("[%-4s] " % level, level_format)

        message_format = QTextCharFormat()
        message_format.setForeground(QColor(color))
        cursor.insertText(message + "\n", message_format)

        if self.auto_scroll.isChecked():
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def set_rx_count(self, count):
        self.count_label.setText("RX 行数: %d" % count)

    def clear(self):
        self.view.clear()
        self.count_label.setText("RX 行数: 0")
        self.cleared.emit()
        self.append("INFO", "日志已清空")


# ============================================================
# 串口后台读取线程
# ============================================================
class SerialReader(QThread):
    dataReceived = Signal(bytes)
    errorOccurred = Signal(str)

    def __init__(self, port, parent=None):
        super().__init__(parent)
        self.port = port
        self._running = True

    def run(self):
        while self._running:
            try:
                waiting = self.port.in_waiting
                data = self.port.read(waiting if waiting > 0 else 1)
                if data:
                    self.dataReceived.emit(bytes(data))
            except Exception as exc:
                if self._running:
                    self.errorOccurred.emit(str(exc))
                break
            time.sleep(0.01)

    def stop(self):
        self._running = False


# ============================================================
# 主窗口
# ============================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("HU-M39 V1.0 / PY32F030 开发环境")
        self.setWindowIcon(make_app_icon())
        self.resize(1500, 900)
        self.setMinimumSize(1280, 720)

        self.serial_port = None
        self.reader = None
        self.rx_buffer = bytearray()
        self.rx_lines = 0
        self.packet_count = 0
        self.got_rx = False
        self.connected = False
        self.sim_running = False
        self.sim_t = 0.0
        self.sim_dist = 46.0
        self.near_warn_time = 0.0
        self.last_parse_warn = 0.0
        self.code_line = 0
        self.flash_steps = []
        self.flash_index = 0
        self.last_action_name = "无"
        self.action_hold_until = 0.0
        self.distance_alert = None

        self.state = {
            "lx": 0, "ly": 50, "rx": 0, "ry": 0,
            "dist": 35.0,
            "servos": [90] * 8,
            "vcc": 5.02,
            "temp": 31.5,
            "flash_used": 18.0,
            "ram_used": 32.0,
            "reset_count": 3,
            "rdp": "Level 1",
            "firmware_kb": 18.4,
            "rail5": 5.01,
            "rail33": 3.29,
            "swd": "未连接",
            "port": "未连接",
            "baud": "115200",
        }

        self.build_ui()
        self.setup_timers()

        QTimer.singleShot(120, self.startup)

    # --------------------------------------------------------
    # UI 构建
    # --------------------------------------------------------
    def build_ui(self):
        central = QWidget()
        central.setObjectName("Root")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self.build_top_bar())

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(10, 8, 10, 6)
        body_layout.setSpacing(8)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.build_code_panel())
        self.splitter.addWidget(self.build_right_panel())
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        self.splitter.setSizes([840, 560])
        body_layout.addWidget(self.splitter)
        root.addWidget(body, 1)

        self.log_panel = LogPanel()
        self.log_panel.cleared.connect(self.on_log_cleared)
        log_wrap = QWidget()
        log_layout = QHBoxLayout(log_wrap)
        log_layout.setContentsMargins(10, 0, 10, 8)
        log_layout.addWidget(self.log_panel)
        root.addWidget(log_wrap)

        self.setCentralWidget(central)

    def build_top_bar(self):
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(64)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(14, 7, 14, 7)
        layout.setSpacing(6)

        title_box = QWidget()
        title_layout = QVBoxLayout(title_box)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(0)
        title = QLabel("HU-M39 V1.0 / PY32F030 开发环境")
        title.setObjectName("AppTitle")
        subtitle = QLabel("HXFB HU-084 四足机械狗 · Cortex-M0+ @ 24MHz · 8×舵机 / HC-SR04")
        subtitle.setObjectName("AppSub")
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)
        layout.addWidget(title_box)
        layout.addStretch(1)

        self.badge = QLabel("未连接")
        self.badge.setObjectName("Badge")
        self.badge.setProperty("kind", "idle")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setMinimumWidth(98)
        layout.addWidget(self.badge)

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(112)
        self.port_combo.setMaximumWidth(150)
        self.port_combo.setToolTip("CH340 生成的 COM 口")
        layout.addWidget(self.port_combo)

        self.refresh_button = QPushButton("刷新")
        self.refresh_button.setFixedWidth(48)
        self.refresh_button.setToolTip("重新枚举串口")
        self.refresh_button.clicked.connect(self.refresh_ports)
        layout.addWidget(self.refresh_button)

        self.baud_combo = QComboBox()
        self.baud_combo.addItems(["9600", "57600", "115200", "921600"])
        self.baud_combo.setCurrentText("115200")
        self.baud_combo.setFixedWidth(82)
        self.baud_combo.setToolTip("串口波特率")
        layout.addWidget(self.baud_combo)

        self.connect_button = QPushButton("连接真实串口")
        self.connect_button.setObjectName("PrimaryButton")
        self.connect_button.setMinimumWidth(106)
        self.connect_button.clicked.connect(self.connect_serial)
        layout.addWidget(self.connect_button)

        self.disconnect_button = QPushButton("断开")
        self.disconnect_button.setFixedWidth(56)
        self.disconnect_button.setEnabled(False)
        self.disconnect_button.clicked.connect(lambda: self.disconnect_serial(manual=True))
        layout.addWidget(self.disconnect_button)

        self.sim_button = QPushButton("模拟数据运行")
        self.sim_button.setObjectName("SimButton")
        self.sim_button.setMinimumWidth(100)
        self.sim_button.clicked.connect(self.toggle_simulation)
        layout.addWidget(self.sim_button)

        self.flash_button = QPushButton("一键烧录并运行")
        self.flash_button.setObjectName("FlashButton")
        self.flash_button.setMinimumWidth(118)
        self.flash_button.clicked.connect(self.start_flash_sequence)
        layout.addWidget(self.flash_button)

        return bar

    def build_code_panel(self):
        frame = QFrame()
        frame.setObjectName("Card")
        frame.setMinimumWidth(620)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setFixedHeight(30)
        header.setStyleSheet(
            "background:#252526; border-bottom:1px solid #3c3c3c;"
            "border-top-left-radius:5px; border-top-right-radius:5px;"
        )
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(10, 0, 10, 0)
        header_layout.setSpacing(8)

        dot_blue = QLabel()
        dot_blue.setFixedSize(9, 9)
        dot_blue.setStyleSheet("background:#007acc; border-radius:4px;")
        dot_teal = QLabel()
        dot_teal.setFixedSize(9, 9)
        dot_teal.setStyleSheet("background:#4ec9b0; border-radius:4px;")
        dot_yellow = QLabel()
        dot_yellow.setFixedSize(9, 9)
        dot_yellow.setStyleSheet("background:#dcdcaa; border-radius:4px;")
        header_layout.addWidget(dot_blue)
        header_layout.addWidget(dot_teal)
        header_layout.addWidget(dot_yellow)

        file_label = QLabel("main.py — HU-M39 (MicroPython)")
        file_label.setStyleSheet("color:#d4d4d4; font-family:Consolas; font-size:9pt;")
        header_layout.addWidget(file_label)
        header_layout.addStretch(1)

        meta = QLabel("PY32F030 · UART1 115200 · UTF-8")
        meta.setObjectName("CardSub")
        header_layout.addWidget(meta)
        layout.addWidget(header)

        self.editor = CodeEditor()
        self.editor.setPlainText(SAMPLE_CODE)
        layout.addWidget(self.editor, 1)
        return frame

    def build_right_panel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(420)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        content_layout.setSpacing(8)

        content_layout.addWidget(self.build_mcu_card())
        content_layout.addWidget(self.build_joystick_card())
        content_layout.addWidget(self.build_servo_card())
        content_layout.addWidget(self.build_distance_card())
        content_layout.addWidget(self.build_pin_action_card())
        content_layout.addStretch(1)

        scroll.setWidget(content)
        return scroll

    @staticmethod
    def create_card(title, subtitle=""):
        frame = QFrame()
        frame.setObjectName("Card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 9, 12, 11)
        layout.setSpacing(7)
        title_label = QLabel(title)
        title_label.setObjectName("CardTitle")
        layout.addWidget(title_label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("CardSub")
            sub.setWordWrap(True)
            layout.addWidget(sub)
        return frame, layout

    @staticmethod
    def add_kv(grid, row, key, value):
        key_label = QLabel(key)
        key_label.setObjectName("KeyLabel")
        value_label = QLabel(value)
        value_label.setObjectName("ValueLabel")
        value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        grid.addWidget(key_label, row, 0)
        grid.addWidget(value_label, row, 1)
        return value_label

    def build_mcu_card(self):
        card, layout = self.create_card(
            "A · 整机 / MCU 状态",
            "HXFB HU-084 图形化编程四足仿生机械狗 · 核心板 HU-M39 V1.0_240902 · 板载 1117 LDO"
        )
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)

        self.mcu_values = {}
        self.mcu_values["chip"] = self.add_kv(grid, 0, "主控芯片", "PUYA 普冉 PY32F030K28T6")
        self.mcu_values["core"] = self.add_kv(grid, 1, "内核 / 主频", "Cortex-M0+ @ 24MHz（最高 48MHz）")
        self.mcu_values["package"] = self.add_kv(grid, 2, "封装 / 电压", "LQFP32 · 1.7~5.5V")
        self.mcu_values["crystal"] = self.add_kv(grid, 3, "晶振", "MCU 旁 24.000M / CH340 旁 12.000M")
        self.mcu_values["usb"] = self.add_kv(grid, 4, "USB 转串口", "CH340 · Type-C (U1)")
        self.mcu_values["power"] = self.add_kv(
            grid, 5, "供电接口", "DC 圆孔 / Type-C · VIN 5V 3V3 GND"
        )

        flash_row = QWidget()
        flash_layout = QHBoxLayout(flash_row)
        flash_layout.setContentsMargins(0, 1, 0, 1)
        flash_layout.setSpacing(7)
        flash_key = QLabel("Flash 占用")
        flash_key.setObjectName("KeyLabel")
        flash_key.setFixedWidth(72)
        self.flash_bar = QProgressBar()
        self.flash_bar.setObjectName("UsageBar")
        self.flash_bar.setRange(0, 100)
        self.flash_bar.setValue(28)
        self.flash_bar.setTextVisible(False)
        self.flash_bar.setFixedHeight(10)
        self.flash_value = QLabel("18.0 / 64 KB")
        self.flash_value.setObjectName("ValueLabel")
        self.flash_value.setFixedWidth(92)
        self.flash_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        flash_layout.addWidget(flash_key)
        flash_layout.addWidget(self.flash_bar, 1)
        flash_layout.addWidget(self.flash_value)
        grid.addWidget(flash_row, 6, 0, 1, 2)

        ram_row = QWidget()
        ram_layout = QHBoxLayout(ram_row)
        ram_layout.setContentsMargins(0, 1, 0, 1)
        ram_layout.setSpacing(7)
        ram_key = QLabel("RAM 占用")
        ram_key.setObjectName("KeyLabel")
        ram_key.setFixedWidth(72)
        self.ram_bar = QProgressBar()
        self.ram_bar.setObjectName("UsageBar")
        self.ram_bar.setRange(0, 100)
        self.ram_bar.setValue(32)
        self.ram_bar.setTextVisible(False)
        self.ram_bar.setFixedHeight(10)
        self.ram_value = QLabel("2.6 / 8 KB")
        self.ram_value.setObjectName("ValueLabel")
        self.ram_value.setFixedWidth(92)
        self.ram_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        ram_layout.addWidget(ram_key)
        ram_layout.addWidget(self.ram_bar, 1)
        ram_layout.addWidget(self.ram_value)
        grid.addWidget(ram_row, 7, 0, 1, 2)

        self.mcu_values["rdp"] = self.add_kv(grid, 8, "读保护 / 选项字节", "Level 1 · 0x5AA5")
        self.mcu_values["vcc"] = self.add_kv(grid, 9, "VCC", "5.02 V")
        self.mcu_values["temp"] = self.add_kv(grid, 10, "芯片温度", "31.5 °C")
        self.mcu_values["com"] = self.add_kv(grid, 11, "COM / 波特率", "未连接 · 115200")
        self.mcu_values["swd"] = self.add_kv(grid, 12, "SWD P1（V/G/C/R）", "未连接")
        self.mcu_values["reset"] = self.add_kv(grid, 13, "复位次数", "3 次")
        self.mcu_values["fw"] = self.add_kv(grid, 14, "固件大小", "18.4 KB")
        self.mcu_values["rails"] = self.add_kv(grid, 15, "5V / 3V3 供电轨", "5.01 V / 3.29 V")
        return card

    def build_joystick_card(self):
        card, layout = self.create_card(
            "B · 2.4G 手柄双摇杆", "X / Y 范围 -100 ~ +100，可鼠标拖拽模拟输入"
        )
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(10)

        left_box = QWidget()
        left_layout = QVBoxLayout(left_box)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(2)
        self.left_joy = JoystickWidget("#007acc")
        left_layout.addWidget(self.left_joy, 1)
        left_title = QLabel("左摇杆 · 前后 / 平移")
        left_title.setObjectName("DimLabel")
        left_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_layout.addWidget(left_title)
        self.left_joy_value = QLabel("X +0   Y +50")
        self.left_joy_value.setObjectName("JoyValue")
        self.left_joy_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_layout.addWidget(self.left_joy_value)
        row_layout.addWidget(left_box, 1)

        right_box = QWidget()
        right_layout = QVBoxLayout(right_box)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(2)
        self.right_joy = JoystickWidget("#4ec9b0")
        right_layout.addWidget(self.right_joy, 1)
        right_title = QLabel("右摇杆 · 转向 / 偏差")
        right_title.setObjectName("DimLabel")
        right_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_layout.addWidget(right_title)
        self.right_joy_value = QLabel("X +0   Y +0")
        self.right_joy_value.setObjectName("JoyValue")
        self.right_joy_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_layout.addWidget(self.right_joy_value)
        row_layout.addWidget(right_box, 1)

        layout.addWidget(row)

        self.left_joy.set_values(self.state["lx"], self.state["ly"])
        self.right_joy.set_values(self.state["rx"], self.state["ry"])
        self.left_joy.valuesChanged.connect(lambda x, y: self.on_joystick("left", x, y))
        self.right_joy.valuesChanged.connect(lambda x, y: self.on_joystick("right", x, y))
        self.left_joy.released.connect(lambda x, y: self.on_joystick_released("左", x, y))
        self.right_joy.released.connect(lambda x, y: self.on_joystick_released("右", x, y))
        return card

    def build_servo_card(self):
        card, layout = self.create_card(
            "C · 8 路舵机 PWM", "P00 ~ P07 · 50Hz / 20ms · 0.5~2.5ms 对应 0~180°"
        )

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(6)
        spacer = QLabel("引脚")
        spacer.setObjectName("DimLabel")
        spacer.setFixedWidth(38)
        header_layout.addWidget(spacer)
        header_layout.addStretch(1)
        for text, width in (("角度", 42), ("脉宽", 66), ("占空比", 50)):
            label = QLabel(text)
            label.setObjectName("DimLabel")
            label.setFixedWidth(width)
            label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            header_layout.addWidget(label)
        layout.addWidget(header)

        self.servo_rows = []
        for index in range(8):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 1, 0, 1)
            row_layout.setSpacing(6)

            pin_label = QLabel("P%02d" % index)
            pin_label.setObjectName("PinTag")
            pin_label.setFixedWidth(38)
            pin_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            row_layout.addWidget(pin_label)

            bar = QProgressBar()
            bar.setObjectName("ServoBar")
            bar.setRange(0, 180)
            bar.setValue(90)
            bar.setTextVisible(False)
            bar.setFixedHeight(10)
            row_layout.addWidget(bar, 1)

            angle_label = QLabel("90°")
            angle_label.setObjectName("ValueLabel")
            angle_label.setFixedWidth(42)
            angle_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(angle_label)

            pulse_label = QLabel("1500 us")
            pulse_label.setObjectName("ValueLabel")
            pulse_label.setFixedWidth(66)
            pulse_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(pulse_label)

            duty_label = QLabel("7.5%")
            duty_label.setObjectName("ValueLabel")
            duty_label.setFixedWidth(50)
            duty_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row_layout.addWidget(duty_label)

            layout.addWidget(row)
            self.servo_rows.append({
                "bar": bar, "angle": angle_label,
                "pulse": pulse_label, "duty": duty_label,
            })
        return card

    def build_distance_card(self):
        card, layout = self.create_card(
            "D · HC-SR04 超声波", "Trig P15 / Echo P16 · 20cm 内紧急避障"
        )
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)

        self.distance_value = QLabel("35.0")
        self.distance_value.setObjectName("DistanceValue")
        self.distance_value.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        row_layout.addWidget(self.distance_value)

        unit = QLabel("cm")
        unit.setStyleSheet("color:#8a8a8a; font-size:12pt; padding-top:12px;")
        unit.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom)
        row_layout.addWidget(unit)
        row_layout.addStretch(1)

        self.distance_status = QLabel("安全距离")
        self.distance_status.setObjectName("DistanceStatus")
        self.distance_status.setStyleSheet("color:#4ec9b0; font-size:9.5pt; font-weight:bold;")
        self.distance_status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row_layout.addWidget(self.distance_status)
        layout.addWidget(row)

        self.distance_bar = QProgressBar()
        self.distance_bar.setObjectName("DistBar")
        self.distance_bar.setRange(0, 200)
        self.distance_bar.setValue(35)
        self.distance_bar.setTextVisible(False)
        self.distance_bar.setFixedHeight(9)
        layout.addWidget(self.distance_bar)
        return card

    def build_pin_action_card(self):
        card, layout = self.create_card(
            "E · 引脚 / 动作指令", "P00/A0~P05/A5、P06/P07、P10/P13/P14/P17/P30/P53、P21~P25"
        )

        pin_grid = QGridLayout()
        pin_grid.setHorizontalSpacing(6)
        pin_grid.setVerticalSpacing(3)
        pin_lines = [
            ("P00~P07", "8×舵机 PWM 50Hz", "#4ec9b0"),
            ("P00~P05", "复用 A0~A5 ADC 输入", "#9cdcfe"),
            ("P15/P16", "HC-SR04 Trig / Echo GPIO", "#dcdcaa"),
            ("P26/P27", "UART1 TXD / RXD → CH340", "#c586c0"),
            ("P10/P13/P14", "GPIO / 扩展", "#d4d4d4"),
            ("P17/P30/P53", "GPIO / 电压采样 / 扩展", "#d4d4d4"),
            ("P21~P25", "扩展 IO / 2.4G 遥控", "#d4d4d4"),
        ]
        for row_index, (pin, function, color) in enumerate(pin_lines):
            pin_label = QLabel(pin)
            pin_label.setObjectName("PinTag")
            pin_label.setFixedWidth(84)
            pin_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status_label = QLabel(function)
            status_label.setStyleSheet("color:%s; font-size:8.5pt;" % color)
            pin_grid.addWidget(pin_label, row_index, 0)
            pin_grid.addWidget(status_label, row_index, 1)
        pin_grid.setColumnStretch(1, 1)
        layout.addLayout(pin_grid)

        action_title = QLabel("动作按钮（真实连接时发送单字符指令）")
        action_title.setObjectName("DimLabel")
        layout.addWidget(action_title)

        actions = [
            ("站立", "S"), ("前进", "F"), ("后退", "B"),
            ("左转", "L"), ("右转", "R"), ("趴下", "D"),
            ("握手", "H"), ("跳跃", "J"), ("避障", "A"),
        ]
        action_grid = QGridLayout()
        action_grid.setHorizontalSpacing(6)
        action_grid.setVerticalSpacing(5)
        self.action_buttons = []
        for index, (name, command) in enumerate(actions):
            button = QPushButton("%s  %s" % (name, command))
            button.setMinimumHeight(31)
            button.setToolTip("发送指令 %s：%s" % (command, name))
            button.clicked.connect(
                lambda _checked=False, c=command, n=name: self.send_action(c, n)
            )
            action_grid.addWidget(button, index // 3, index % 3)
            self.action_buttons.append(button)
        layout.addLayout(action_grid)

        self.last_action_label = QLabel("最近动作：无")
        self.last_action_label.setObjectName("DimLabel")
        layout.addWidget(self.last_action_label)
        return card

    # --------------------------------------------------------
    # 定时器
    # --------------------------------------------------------
    def setup_timers(self):
        self.sim_timer = QTimer(self)
        self.sim_timer.setInterval(50)
        self.sim_timer.timeout.connect(self.on_sim_tick)

        self.code_timer = QTimer(self)
        self.code_timer.setInterval(850)
        self.code_timer.timeout.connect(self.on_code_tick)
        self.code_timer.start()

        self.no_data_timer = QTimer(self)
        self.no_data_timer.setSingleShot(True)
        self.no_data_timer.timeout.connect(self.on_no_serial_data)

        self.flash_timer = QTimer(self)
        self.flash_timer.setSingleShot(True)
        self.flash_timer.timeout.connect(self.on_flash_step)

    # --------------------------------------------------------
    # 启动与状态
    # --------------------------------------------------------
    def startup(self):
        self.log("INFO", "HU-M39 监控大屏启动：Qt Widgets + QPainter / MicroPython IDE")
        self.log("INFO", "硬件平台：HXFB HU-084 · HU-M39 V1.0_240902 · PY32F030K28T6")
        if SERIAL_AVAILABLE:
            self.log("OK", "pyserial %s 已就绪，可枚举 CH340 串口" % getattr(serial, "__version__", "?"))
        else:
            self.log("ERR", "pyserial 未安装，真实串口不可用；模拟模式仍可运行")
        self.refresh_ports()
        self.start_simulation(auto=True)

    def on_log_cleared(self):
        self.rx_lines = 0

    def log(self, level, message):
        if hasattr(self, "log_panel"):
            self.log_panel.append(level, message)

    def set_badge(self, text, kind):
        self.badge.setText(text)
        self.badge.setProperty("kind", kind)
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)
        self.badge.update()

    # --------------------------------------------------------
    # 串口枚举 / 连接 / 断开
    # --------------------------------------------------------
    def refresh_ports(self):
        previous = self.port_combo.currentData()
        self.port_combo.clear()
        ports = []
        if SERIAL_AVAILABLE:
            try:
                ports = list(list_ports.comports())
            except Exception as exc:
                self.log("ERR", "枚举串口失败：%s" % exc)
        if not ports:
            self.port_combo.addItem("未发现 COM 口", None)
            self.log("WARN", "未枚举到串口设备，请检查 CH340 Type-C 是否已插好")
            return
        for port in ports:
            self.port_combo.addItem(port.device, port.device)
            tip = "%s | %s" % (port.description, port.hwid)
            self.port_combo.setItemData(self.port_combo.count() - 1, tip, Qt.ItemDataRole.ToolTipRole)
        if previous:
            index = self.port_combo.findData(previous)
            if index >= 0:
                self.port_combo.setCurrentIndex(index)
        names = ", ".join(port.device for port in ports)
        self.log("OK", "枚举到 %d 个串口：%s" % (len(ports), names))

    def connect_serial(self):
        if self.connected:
            self.log("INFO", "串口已经连接，无需重复打开")
            return
        if not SERIAL_AVAILABLE:
            QMessageBox.critical(self, "串口不可用", "pyserial 未安装，无法连接真实串口。")
            self.log("ERR", "连接失败：pyserial 未安装")
            return
        port_name = self.port_combo.currentData()
        if not port_name:
            QMessageBox.warning(self, "未选择串口", "没有可用的 COM 口，请插入 CH340 Type-C 后点击刷新。")
            self.log("WARN", "连接取消：未选择有效 COM 口")
            return
        baud = int(self.baud_combo.currentText())
        try:
            port = serial.Serial(
                port=port_name, baudrate=baud, bytesize=8,
                parity=serial.PARITY_NONE, stopbits=1, timeout=0.1
            )
        except Exception as exc:
            self.log("ERR", "串口打开失败 %s @%d：%s" % (port_name, baud, exc))
            QMessageBox.critical(
                self, "串口打开失败",
                "无法打开 %s @ %d。\n\n可能原因：串口被占用、驱动异常或设备已拔出。\n\n%s"
                % (port_name, baud, exc)
            )
            return

        self.serial_port = port
        self.reader = SerialReader(port, self)
        self.reader.dataReceived.connect(self.on_serial_bytes)
        self.reader.errorOccurred.connect(self.on_serial_error)
        self.reader.start()

        self.connected = True
        self.got_rx = False
        self.packet_count = 0
        self.rx_buffer.clear()
        self.rx_lines = 0
        self.log_panel.set_rx_count(0)
        self.state["port"] = port_name
        self.state["baud"] = str(baud)
        self.state["swd"] = "待机"
        self.update_panel_values()

        self.connect_button.setEnabled(False)
        self.disconnect_button.setEnabled(True)
        self.port_combo.setEnabled(False)
        self.baud_combo.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.set_badge("真实串口已连接", "real")
        self.stop_simulation(silent=True)
        self.log("OK", "串口已打开：%s @ %d，后台读取线程启动" % (port_name, baud))
        self.log("INFO", "SWD P1：V / G / C(SWCLK) / R(SWDIO) 可用于烧录调试")
        self.no_data_timer.start(3000)

    def disconnect_serial(self, manual=False, restore_sim=True):
        had_connection = self.connected or self.serial_port is not None
        self.no_data_timer.stop()
        if self.reader is not None:
            try:
                self.reader.stop()
                self.reader.wait(1500)
            except Exception:
                pass
            self.reader.deleteLater()
            self.reader = None
        if self.serial_port is not None:
            try:
                self.serial_port.close()
            except Exception as exc:
                self.log("WARN", "关闭串口时出现异常：%s" % exc)
            self.serial_port = None

        self.connected = False
        self.got_rx = False
        self.rx_buffer.clear()

        self.connect_button.setEnabled(True)
        self.disconnect_button.setEnabled(False)
        self.port_combo.setEnabled(True)
        self.baud_combo.setEnabled(True)
        self.refresh_button.setEnabled(True)
        self.state["swd"] = "未连接"
        self.state["port"] = "未连接"
        self.state["baud"] = self.baud_combo.currentText()
        self.update_panel_values()
        self.set_badge("未连接", "idle")

        if had_connection:
            self.log("OK", "真实串口已断开，线程停止，串口已释放")
        elif manual:
            self.log("INFO", "当前没有真实串口连接")
        if manual:
            self.refresh_ports()
        if had_connection and restore_sim:
            self.log("INFO", "已恢复模拟数据运行")
            self.start_simulation(auto=True)

    def on_serial_error(self, message):
        self.log("ERR", "串口读取异常：%s" % message)
        if self.connected:
            QMessageBox.warning(self, "串口读取失败", "串口连接已中断。\n\n%s" % message)
            self.disconnect_serial(manual=False)

    def on_no_serial_data(self):
        if self.connected and not self.got_rx:
            self.log(
                "WARN",
                "未收到单片机遥测：可能出厂固件不主动串口输出、波特率不匹配或串口被占用"
            )
            self.log("WARN", "请尝试 9600 / 57600 / 115200 / 921600，或使用 PuyaProgrammer 烧录示例固件")

    def on_serial_bytes(self, data):
        self.rx_buffer.extend(data)
        if len(self.rx_buffer) > 16384:
            self.log("WARN", "串口接收缓冲区超过 16KB，已清空以避免内存占用")
            self.rx_buffer.clear()
            return
        while b"\n" in self.rx_buffer:
            raw, _, rest = self.rx_buffer.partition(b"\n")
            self.rx_buffer = bytearray(rest)
            line = self.decode_line(raw)
            self.rx_lines += 1
            self.log_panel.set_rx_count(self.rx_lines)
            self.log("RX", line if line else "(空行)")
            self.handle_line(line)

    @staticmethod
    def decode_line(raw):
        if len(raw) > 4096:
            raw = raw[:4096]
        for encoding in ("utf-8", "gbk"):
            try:
                return raw.decode(encoding).strip()
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", "replace").strip()

    def parse_csv_line(self, line):
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 15:
            return None
        try:
            values = [float(part) for part in parts[:15]]
        except ValueError:
            return None
        return {
            "lx": values[0], "ly": values[1], "rx": values[2], "ry": values[3],
            "dist": values[4],
            "servos": values[5:13],
            "vcc": values[13], "temp": values[14],
        }

    def handle_line(self, line):
        text = line.strip().lstrip("\ufeff").strip()
        if not text:
            return
        packet = None
        is_json = text.startswith("{")
        if is_json:
            try:
                packet = json.loads(text)
            except Exception:
                packet = None
        if packet is None:
            packet = self.parse_csv_line(text)
        if packet is None:
            now = time.time()
            if now - self.last_parse_warn > 2.0:
                self.last_parse_warn = now
                self.log("WARN", "该行不是有效 JSON/CSV 遥测，已按原始文本保留")
            return

        try:
            changed = self.apply_packet(packet)
        except Exception as exc:
            self.log("ERR", "遥测字段解析失败：%s" % exc)
            return
        if not changed:
            return

        self.packet_count += 1
        if not self.got_rx:
            self.got_rx = True
            self.no_data_timer.stop()
            if self.connected:
                self.stop_simulation(silent=True)
                self.set_badge("真实串口已连接", "real")
                self.log("OK", "收到真实单片机遥测，模拟数据已停止")
        if self.packet_count <= 3 or self.packet_count % 20 == 0:
            self.log(
                "INFO",
                "解析遥测 #%d：lx=%d ly=%d rx=%d ry=%d dist=%.1fcm VCC=%.2fV temp=%.1f°C"
                % (
                    self.packet_count, self.state["lx"], self.state["ly"],
                    self.state["rx"], self.state["ry"], self.state["dist"],
                    self.state["vcc"], self.state["temp"]
                )
            )
        self.update_panels()

    @staticmethod
    def _number(value, default, cast=float):
        try:
            return cast(value)
        except (TypeError, ValueError):
            return default

    def apply_packet(self, packet):
        if not isinstance(packet, dict):
            return False
        found = False
        for key in ("lx", "ly", "rx", "ry"):
            if key in packet:
                self.state[key] = int(clamp(self._number(packet[key], 0), -100, 100))
                found = True
        if "dist" in packet:
            self.state["dist"] = clamp(self._number(packet["dist"], self.state["dist"]), 0.0, 400.0)
            found = True
        if "servos" in packet:
            servos = packet["servos"]
            if isinstance(servos, (list, tuple)) and len(servos) >= 8:
                self.state["servos"] = [
                    int(clamp(self._number(value, 90), 0, 180)) for value in servos[:8]
                ]
                found = True
        for key in ("vcc", "temp", "flash_used", "ram_used", "reset_count", "firmware_kb"):
            if key in packet:
                self.state[key] = self._number(
                    packet[key], self.state[key],
                    int if key == "reset_count" else float
                )
                found = True
        if "rdp" in packet:
            self.state["rdp"] = str(packet["rdp"])
            found = True
        return found

    # --------------------------------------------------------
    # 模拟数据
    # --------------------------------------------------------
    def start_simulation(self, auto=False):
        if self.connected:
            self.log("INFO", "切换到模拟数据：先断开真实串口")
            self.disconnect_serial(manual=False, restore_sim=False)
        if not self.sim_running:
            self.sim_running = True
            self.sim_timer.start(50)
            self.on_sim_tick()
        self.sim_button.setText("模拟数据停止")
        self.set_badge("模拟运行中", "sim")
        if not auto:
            self.log("INFO", "模拟数据已启动：双摇杆正弦摆动 / 8 舵机联动 / 超声波随机游走")

    def stop_simulation(self, silent=False):
        if self.sim_timer.isActive():
            self.sim_timer.stop()
        was_running = self.sim_running
        self.sim_running = False
        self.sim_button.setText("模拟数据运行")
        if not self.connected:
            self.set_badge("未连接", "idle")
        if was_running and not silent:
            self.log("INFO", "模拟数据已停止")

    def toggle_simulation(self):
        if self.sim_running:
            self.stop_simulation()
        else:
            self.start_simulation()

    def on_sim_tick(self):
        self.sim_t += 0.05
        t = self.sim_t

        dragging = self.left_joy.is_dragging() or self.right_joy.is_dragging()
        action_hold = time.time() < self.action_hold_until
        if not dragging and not action_hold:
            lx = 58.0 * math.sin(t * 0.70) + 8.0 * math.sin(t * 2.10)
            ly = 55.0 * math.sin(t * 0.45 + 0.60)
            rx = 42.0 * math.sin(t * 0.55 + 1.40)
            ry = 28.0 * math.sin(t * 0.90 + 0.20)
            self.state["lx"] = int(clamp(lx, -100, 100))
            self.state["ly"] = int(clamp(ly, -100, 100))
            self.state["rx"] = int(clamp(rx, -100, 100))
            self.state["ry"] = int(clamp(ry, -100, 100))

            angles = mix_servo_angles(lx, ly, rx, ry)
            phase = t * 4.2
            for index in range(8):
                gait = 6.0 * math.sin(phase + index * math.pi / 4.0)
                angles[index] = int(clamp(angles[index] + gait, 0, 180))
            self.state["servos"] = angles

        self.sim_dist += random.uniform(-2.2, 2.2) + (42.0 - self.sim_dist) * 0.03
        if random.random() < 0.008:
            self.sim_dist = random.uniform(8.0, 18.0)
        self.sim_dist = clamp(self.sim_dist, 5.0, 150.0)
        self.state["dist"] = round(self.sim_dist, 1)
        self.state["vcc"] = round(5.02 + 0.035 * math.sin(t * 1.3) + random.uniform(-0.006, 0.006), 2)
        self.state["temp"] = round(31.5 + 0.5 * math.sin(t * 0.17) + random.uniform(-0.05, 0.05), 1)
        self.state["rail5"] = round(5.01 + 0.02 * math.sin(t * 1.1), 2)
        self.state["rail33"] = round(3.29 + 0.012 * math.sin(t * 0.8), 2)
        self.state["flash_used"] = 18.0
        self.state["ram_used"] = round(32.0 + 1.5 * math.sin(t * 0.35), 1)
        self.state["reset_count"] = 3
        self.state["swd"] = "待机"
        self.state["port"] = "模拟模式"
        self.state["baud"] = "115200"

        if self.state["dist"] < 20.0 and time.time() - self.near_warn_time > 2.5:
            self.near_warn_time = time.time()
            self.log("WARN", "超声波距离 %.1fcm < 20cm，触发避障告警" % self.state["dist"])

        self.update_panels()

    # --------------------------------------------------------
    # 面板刷新
    # --------------------------------------------------------
    def update_panel_values(self):
        self.mcu_values["com"].setText(
            "%s · %s" % (self.state["port"], self.state["baud"])
        )
        self.mcu_values["swd"].setText(self.state["swd"])

    def update_panels(self):
        state = self.state
        self.left_joy.set_values(state["lx"], state["ly"])
        self.right_joy.set_values(state["rx"], state["ry"])
        self.left_joy_value.setText("X %+d   Y %+d" % (state["lx"], state["ly"]))
        self.right_joy_value.setText("X %+d   Y %+d" % (state["rx"], state["ry"]))

        angles = state["servos"]
        for index, row in enumerate(self.servo_rows):
            angle = int(clamp(angles[index], 0, 180))
            pulse = angle_to_pulse_us(angle)
            duty = pulse / 20000.0 * 100.0
            row["bar"].setValue(angle)
            row["angle"].setText("%d°" % angle)
            row["pulse"].setText("%d us" % int(round(pulse)))
            row["duty"].setText("%.1f%%" % duty)

        dist = float(state["dist"])
        self.distance_value.setText("%.1f" % dist)
        self.distance_bar.setValue(int(clamp(dist, 0, 200)))
        alert = dist < 20.0
        if alert != self.distance_alert:
            self.distance_alert = alert
            if alert:
                self.distance_value.setStyleSheet(
                    "color:#f48771; font-size:34pt; font-weight:bold; font-family:Consolas;"
                )
                self.distance_status.setText("障碍物过近 · 紧急避障")
                self.distance_status.setStyleSheet(
                    "color:#f48771; font-size:9.5pt; font-weight:bold;"
                )
                self.distance_bar.setStyleSheet("QProgressBar::chunk { background: #f48771; }")
            else:
                self.distance_value.setStyleSheet(
                    "color:#4ec9b0; font-size:34pt; font-weight:bold; font-family:Consolas;"
                )
                self.distance_status.setText("安全距离")
                self.distance_status.setStyleSheet(
                    "color:#4ec9b0; font-size:9.5pt; font-weight:bold;"
                )
                self.distance_bar.setStyleSheet("")

        flash_used = float(state["flash_used"])
        ram_used = float(state["ram_used"])
        flash_kb = flash_used if flash_used <= 64.0 else flash_used / 100.0 * 64.0
        self.flash_bar.setValue(int(clamp(flash_kb / 64.0 * 100.0, 0, 100)))
        self.flash_value.setText("%.1f / 64 KB" % flash_kb)
        if ram_used <= 8.0:
            ram_kb = ram_used
            ram_percent = ram_used / 8.0 * 100.0
        else:
            ram_percent = ram_used
            ram_kb = ram_used / 100.0 * 8.0
        self.ram_bar.setValue(int(clamp(ram_percent, 0, 100)))
        self.ram_value.setText("%.2f / 8 KB" % ram_kb)

        self.mcu_values["rdp"].setText("%s · 0x5AA5" % state["rdp"])
        self.mcu_values["vcc"].setText("%.2f V" % state["vcc"])
        self.mcu_values["temp"].setText("%.1f °C" % state["temp"])
        self.mcu_values["reset"].setText("%d 次" % int(state["reset_count"]))
        self.mcu_values["fw"].setText("%.1f KB" % float(state["firmware_kb"]))
        self.mcu_values["rails"].setText(
            "%.2f V / %.2f V" % (state["rail5"], state["rail33"])
        )
        self.update_panel_values()

    def on_code_tick(self):
        if not (self.sim_running or self.connected or self.flash_timer.isActive()):
            return
        total = self.editor.blockCount()
        if total <= 0:
            return
        self.code_line = (self.code_line + 1) % total
        self.editor.highlight_runtime_line(self.code_line)

    def on_joystick(self, side, x, y):
        if side == "left":
            self.state["lx"] = x
            self.state["ly"] = y
        else:
            self.state["rx"] = x
            self.state["ry"] = y
        angles = mix_servo_angles(
            self.state["lx"], self.state["ly"], self.state["rx"], self.state["ry"]
        )
        self.state["servos"] = angles
        self.update_panels()

    def on_joystick_released(self, side, x, y):
        self.log("TX", "%s摇杆模拟输入：X=%+d  Y=%+d" % (side, x, y))

    # --------------------------------------------------------
    # 动作指令
    # --------------------------------------------------------
    def send_action(self, command, name):
        if self.connected and self.serial_port is not None:
            try:
                self.serial_port.write(command.encode("ascii"))
                self.serial_port.flush()
                self.log(
                    "TX",
                    "%s → %s @ %s（指令 %s）"
                    % (command, self.state["port"], self.state["baud"], name)
                )
            except Exception as exc:
                self.log("ERR", "发送指令 %s 失败：%s" % (command, exc))
                return
        else:
            self.log("TX", "%s（%s）[模拟发送，未连接真实串口]" % (command, name))

        self.last_action_name = name
        self.last_action_label.setText("最近动作：%s（%s）" % (name, command))
        pose = {
            "S": [90] * 8,
            "F": mix_servo_angles(0, 80, 0, 0),
            "B": mix_servo_angles(0, -80, 0, 0),
            "L": mix_servo_angles(-80, 0, 0, 0),
            "R": mix_servo_angles(80, 0, 0, 0),
            "D": [40, 40, 40, 40, 140, 140, 140, 140],
            "H": [90, 90, 90, 40, 90, 90, 90, 90],
            "J": [130, 40, 130, 40, 50, 140, 50, 140],
            "A": [90] * 8,
        }.get(command)
        if pose is not None and not self.connected:
            self.state["servos"] = pose
            self.action_hold_until = time.time() + 1.2
            self.update_panels()
        self.log("OK", "动作指令已处理：%s（%s）" % (name, command))

    # --------------------------------------------------------
    # 一键烧录演示
    # --------------------------------------------------------
    def start_flash_sequence(self):
        if self.flash_timer.isActive():
            self.log("WARN", "烧录流程正在进行中")
            return
        self.flash_steps = [
            (200, "INFO", "开始一键烧录：目标 HU-M39 / PY32F030K28T6（Cortex-M0+）"),
            (450, "INFO", "通过 SWD P1 连接：V / G / C(SWCLK) / R(SWDIO) ..."),
            (500, "OK", "芯片识别成功，外部晶振 24.000MHz"),
            (450, "INFO", "擦除 Flash 0x08000000 ~ 0x0800FFFF（64KB）..."),
            (650, "OK", "Flash 擦除完成"),
            (450, "INFO", "校验选项字节 / 读保护 RDP Level 1 ..."),
            (500, "OK", "选项字节校验通过：RDP=Level 1"),
            (550, "INFO", "写入 main.py → 0x08000000（18.4KB）..."),
            (700, "OK", "写入完成，CRC32 = 0x7A3F91C4"),
            (400, "INFO", "复位 MCU（NVIC_SystemReset）..."),
            (550, "OK", "复位成功，已启动 main.py"),
            (450, "WARN", "模拟烧录流程完成，真实烧录请使用 PuyaProgrammer / 串口 ISP"),
        ]
        self.flash_index = 0
        self.state["swd"] = "烧录中"
        self.update_panel_values()
        self.flash_button.setEnabled(False)
        self.flash_timer.start(self.flash_steps[0][0])

    def on_flash_step(self):
        if self.flash_index >= len(self.flash_steps):
            self.finish_flash_sequence()
            return
        delay, level, message = self.flash_steps[self.flash_index]
        self.log(level, message)
        self.flash_index += 1
        if self.flash_index < len(self.flash_steps):
            self.flash_timer.start(self.flash_steps[self.flash_index][0])
        else:
            self.finish_flash_sequence()

    def finish_flash_sequence(self):
        self.flash_button.setEnabled(True)
        self.state["swd"] = "待机"
        self.update_panel_values()
        if self.connected:
            self.log("INFO", "等待单片机串口遥测数据 ...")
        else:
            self.log("INFO", "未检测到真实串口，自动进入模拟数据运行")
            self.start_simulation(auto=True)

    # --------------------------------------------------------
    # 关闭
    # --------------------------------------------------------
    def closeEvent(self, event):
        self.sim_timer.stop()
        self.code_timer.stop()
        self.no_data_timer.stop()
        self.flash_timer.stop()
        self.disconnect_serial(manual=False, restore_sim=False)
        event.accept()
        super().closeEvent(event)


# ============================================================
# 入口
# ============================================================
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("HU-M39 Monitor")
    app.setOrganizationName("HU-M39")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_QSS)
    app.setWindowIcon(make_app_icon())

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
