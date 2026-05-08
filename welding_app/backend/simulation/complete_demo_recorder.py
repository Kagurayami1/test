#!/usr/bin/env python3
"""
完整的高质量软件功能演示视频录制系统

功能：
1. 自动全屏显示软件界面
2. 同时录制屏幕画面和音频解说
3. 生成详细的字幕文件
4. 合并生成最终视频
"""

import sys
import os
import time
import subprocess
import threading
from pathlib import Path
from typing import List, Dict, Tuple

# 项目根目录
PROJECT_ROOT = Path(__file__).parent

class CompleteDemoRecorder:
    """完整的演示录制系统"""

    def __init__(self):
        self.output_dir = PROJECT_ROOT / "output"
        self.output_dir.mkdir(exist_ok=True)

        # 使用用户提供的ffmpeg路径
        self.ffmpeg_path = "E:\\gaoyubo\\git\\ffmpeg-8.1-essentials_build\\ffmpeg-8.1-essentials_build\\bin\\ffmpeg.exe"

        # 视频和音频文件
        self.video_file = self.output_dir / "demo_video.mp4"
        self.audio_file = self.output_dir / "demo_audio.wav"
        self.final_video = self.output_dir / "demo_final.mp4"
        self.subtitle_file = self.output_dir / "demo_subtitles.srt"

        # 录制状态
        self.is_recording = False
        self.recording_thread = None
        self.audio_thread = None

    def check_prerequisites(self):
        """检查前置条件"""
        print("检查环境...")

        # 检查ffmpeg
        try:
            subprocess.run([self.ffmpeg_path, "-version"], capture_output=True, check=True)
            print("✓ ffmpeg已就绪")
        except Exception as e:
            print(f"✗ ffmpeg检查失败: {e}")
            return False

        return True

    def get_audio_device(self):
        """获取可用的音频输入设备"""
        try:
            result = subprocess.run(
                [self.ffmpeg_path, "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore'
            )

            # 查找音频设备
            lines = result.stderr.split('\n')
            for line in lines:
                if 'audio' in line.lower() and 'cam' not in line.lower() and 'virtual' not in line.lower():
                    # 提取设备名称
                    if '"' in line:
                        start = line.find('"') + 1
                        end = line.find('"', start)
                        if start > 0 and end > start:
                            device_name = line[start:end]
                            print(f"找到音频设备: {device_name}")
                            return device_name

            # 默认设备
            print("使用默认麦克风设备")
            return "麦克风"
        except Exception as e:
            print(f"获取音频设备失败: {e}")
            return None

    def generate_subtitles(self):
        """生成详细的字幕文件"""
        print("生成字幕文件...")

        # 详细的字幕内容，包含时间戳和功能说明
        subtitles = [
            ("00:00:00,000", "00:00:05,000",
             "欢迎使用机器人仿真软件演示视频。\n本视频将详细介绍软件的所有功能模块和操作方法。"),

            ("00:00:05,000", "00:00:10,000",
             "【模型切换功能】\n在右侧面板的模型选择区域，您可以切换不同的机器人模型。\n支持：Simple Arm、UR5e、Panda、KUKA IIWA、Go2、Spot。"),

            ("00:00:10,000", "00:00:15,000",
             "【场景切换功能】\n在演示模式菜单中，可以切换不同的演示场景：\n手动控制模式、轨迹演示模式、抓取放置模式。"),

            ("00:00:15,000", "00:00:20,000",
             "【关节控制】\n使用右侧面板的滑块控制各个关节的运动。\n每个滑块对应一个关节，可以独立调节。"),

            ("00:00:20,000", "00:00:25,000",
             "【键盘快捷键】\n数字键1-6：快速调节各个关节\n空格键：暂停/继续仿真\nR键：重置仿真状态"),

            ("00:00:25,000", "00:00:30,000",
             "【视图控制】\n鼠标左键：旋转视角\n鼠标右键：缩放视图\n鼠标中键：平移视角"),

            ("00:00:30,000", "00:00:35,000",
             "【路径规划】\n在路径规划面板中，设置起点和终点位置。\n使用TCP拖拽功能精确定义机械臂末端位置。"),

            ("00:00:35,000", "00:00:40,000",
             "【障碍物管理】\n通过工具菜单打开障碍物管理窗口。\n可以添加、删除障碍物，设置位置和尺寸。"),

            ("00:00:40,000", "00:00:45,000",
             "【速度控制】\n调节仿真速度滑块，可以改变机械臂运动速度。\n支持从0.1倍到2倍的速度调节。"),

            ("00:00:45,000", "00:00:50,000",
             "【帮助信息】\n通过帮助菜单可以查看完整的操作说明。\n包含所有功能的详细解释和使用方法。"),

            ("00:00:50,000", "00:00:55,000",
             "【模型特性】\n机器狗模型(Go2/Spot)：支持四肢运动控制\n机械臂模型：支持完整的6轴联动控制"),

            ("00:00:55,000", "00:01:00,000",
             "演示结束。\n感谢观看！\n如有问题，请查阅帮助文档。")
        ]

        # 生成SRT格式字幕
        srt_content = []
        for i, (start, end, text) in enumerate(subtitles, 1):
            # 转换换行符为SRT格式
            text_lines = text.replace('\n', '\n')
            srt_content.append(f"{i}")
            srt_content.append(f"{start} --> {end}")
            srt_content.append(text_lines)
            srt_content.append("")

        with open(self.subtitle_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(srt_content))

        print(f"字幕文件已生成: {self.subtitle_file}")
        return True

    def start_fullscreen_recording(self):
        """开始全屏录制"""
        print("\n" + "="*60)
        print("开始高质量演示视频录制")
        print("="*60)

        print("\n录制说明：")
        print("1. 机器人仿真软件将自动启动并全屏显示")
        print("2. 请演示所有功能模块的操作")
        print("3. 可以使用麦克风进行实时解说")
        print("4. 录制时长：5分钟")
        print("5. 按 Ctrl+C 可提前停止录制")
        print("\n准备开始录制...")

        # 启动机器人仿真软件
        print("\n启动机器人仿真软件...")
        demo_cmd = [sys.executable, str(PROJECT_ROOT / "robot_demo_pyside6.py")]
        demo_process = subprocess.Popen(demo_cmd)

        # 等待应用启动
        print("等待应用启动...")
        time.sleep(8)

        # 全屏化窗口（使用PowerShell）
        print("全屏化窗口...")
        try:
            subprocess.run([
                "powershell", "-Command",
                "Add-Type -AssemblyName Microsoft.VisualBasic; "
                "$w = [Microsoft.VisualBasic.Interaction]::AppActivate('MuJoCo Robot Simulation'); "
                "if ($w) { [Microsoft.VisualBasic.Screen]::PrimaryScreen } "
            ], capture_output=True)
        except Exception as e:
            print(f"全屏化失败: {e}")

        # 获取音频设备
        audio_device = self.get_audio_device()

        # 构建录制命令（屏幕+音频）
        print("\n开始录制...")

        # 视频录制命令
        video_cmd = [
            self.ffmpeg_path,
            "-f", "gdigrab",
            "-framerate", "60",
            "-i", "desktop",
            "-c:v", "libx264",
            "-preset", "slow",
            "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-t", "300",
            "-r", "60",
            str(self.video_file)
        ]

        # 如果有音频设备，同时录制音频
        if audio_device:
            print(f"使用音频设备: {audio_device}")
            audio_cmd = [
                self.ffmpeg_path,
                "-f", "dshow",
                "-i", f"audio={audio_device}",
                "-t", "300",
                "-acodec", "pcm_s16le",
                "-ar", "44100",
                "-ac", "2",
                str(self.audio_file)
            ]

            # 同时启动视频和音频录制
            video_proc = subprocess.Popen(video_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            audio_proc = subprocess.Popen(audio_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

            print("正在录制（5分钟）...")
            print("请开始演示软件功能！")

            # 等待录制完成
            try:
                video_proc.wait()
                audio_proc.wait()
            except KeyboardInterrupt:
                print("\n用户中断录制...")
                video_proc.terminate()
                audio_proc.terminate()
        else:
            # 仅视频录制
            video_proc = subprocess.Popen(video_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            print("正在录制（5分钟）...")
            print("请开始演示软件功能！")
            try:
                video_proc.wait()
            except KeyboardInterrupt:
                print("\n用户中断录制...")
                video_proc.terminate()

        # 停止演示程序
        print("\n停止演示程序...")
        demo_process.terminate()
        try:
            demo_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            demo_process.kill()

        print("录制完成！")

    def process_video(self):
        """处理视频：添加字幕等"""
        print("\n处理视频...")

        # 检查视频文件是否存在
        if not self.video_file.exists():
            print("错误: 视频文件不存在")
            return False

        # 生成字幕
        self.generate_subtitles()

        # 如果有音频，合成最终视频
        if self.audio_file.exists():
            print("合成音频和字幕...")
            cmd = [
                self.ffmpeg_path,
                "-i", str(self.video_file),
                "-i", str(self.audio_file),
                "-vf", f"subtitles={self.subtitle_file}",
                "-c:v", "libx264",
                "-preset", "slow",
                "-crf", "18",
                "-c:a", "aac",
                "-b:a", "128k",
                str(self.final_video)
            ]
        else:
            # 仅添加字幕
            print("添加字幕...")
            cmd = [
                self.ffmpeg_path,
                "-i", str(self.video_file),
                "-vf", f"subtitles={self.subtitle_file}",
                "-c:v", "libx264",
                "-preset", "slow",
                "-crf", "18",
                str(self.final_video)
            ]

        try:
            subprocess.run(cmd, check=True)
            print(f"最终视频已生成: {self.final_video}")
            return True
        except subprocess.CalledProcessError as e:
            print(f"处理视频失败: {e}")
            return False

    def run(self):
        """运行完整的录制流程"""
        print("="*60)
        print("  机器人仿真软件 - 高质量演示视频录制系统")
        print("="*60)

        # 检查前置条件
        if not self.check_prerequisites():
            print("前置条件检查失败，录制取消。")
            return

        # 开始录制
        self.start_fullscreen_recording()

        # 处理视频
        self.process_video()

        # 清理临时文件
        if self.audio_file.exists() and self.final_video.exists():
            print("\n清理临时文件...")
            try:
                self.audio_file.unlink()
            except:
                pass

        print("\n" + "="*60)
        print("  录制完成！")
        print("="*60)
        print(f"最终视频: {self.final_video}")
        print("请检查视频质量和内容完整性。")

def main():
    """主函数"""
    recorder = CompleteDemoRecorder()
    recorder.run()

if __name__ == "__main__":
    main()