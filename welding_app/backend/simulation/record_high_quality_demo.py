#!/usr/bin/env python3
"""
高质量演示视频录制脚本

功能：
1. 录制高质量的机器人仿真软件演示视频
2. 包含清晰的音频旁白
3. 平滑的场景过渡
4. 详细展示所有功能模块
5. 生成符合要求的视频格式
"""

import sys
import os
import time
import subprocess
from pathlib import Path
from typing import List, Dict, Tuple

# 项目根目录
PROJECT_ROOT = Path(__file__).parent

class HighQualityDemoRecorder:
    """高质量演示视频录制器"""
    
    def __init__(self):
        self.output_dir = PROJECT_ROOT / "output"
        self.output_dir.mkdir(exist_ok=True)
        self.video_file = self.output_dir / "high_quality_demo.mp4"
        self.audio_file = self.output_dir / "narration.wav"
        self.final_video = self.output_dir / "final_demo.mp4"
        
        # 使用用户提供的ffmpeg路径
        self.ffmpeg_path = "E:\\gaoyubo\\git\\ffmpeg-8.1-essentials_build\\ffmpeg-8.1-essentials_build\\bin\\ffmpeg.exe"
        
    def check_ffmpeg(self):
        """检查ffmpeg是否可用"""
        try:
            result = subprocess.run([self.ffmpeg_path, "-version"], capture_output=True, text=True)
            if result.returncode == 0:
                print("ffmpeg已就绪")
                return True
            else:
                print("ffmpeg不可用")
                return False
        except Exception as e:
            print(f"检查ffmpeg时出错: {e}")
            return False
    
    def record_screen(self):
        """录制屏幕"""
        print("开始录制屏幕...")
        
        # 高质量录屏参数
        cmd = [
            self.ffmpeg_path,
            "-f", "gdigrab",
            "-framerate", "60",  # 高帧率
            "-i", "desktop",
            "-c:v", "libx264",
            "-preset", "slow",  # 高质量预设
            "-crf", "18",  # 高质量
            "-pix_fmt", "yuv420p",
            "-t", "300",  # 5分钟录制时间
            str(self.video_file)
        ]
        
        print("录制参数:")
        print(f"- 帧率: 60fps")
        print(f"- 质量: 高质量 (CRF 18)")
        print(f"- 时长: 5分钟")
        print(f"- 输出文件: {self.video_file}")
        print("\n请开始演示机器人仿真软件的所有功能...")
        print("\n录制将在5分钟后自动停止")
        
        try:
            subprocess.run(cmd, check=True)
            print("屏幕录制完成")
            return True
        except subprocess.CalledProcessError as e:
            print(f"录屏失败: {e}")
            return False
    
    def record_narration(self):
        """录制旁白音频"""
        print("\n开始录制旁白...")
        print("请录制关于软件功能的详细说明")
        print("录制将持续60秒")
        
        cmd = [
            self.ffmpeg_path,
            "-f", "dshow",
            "-i", "audio=麦克风阵列 (Realtek(R) Audio)",
            "-t", "60",
            "-ac", "2",
            "-ar", "44100",
            "-acodec", "pcm_s16le",
            str(self.audio_file)
        ]
        
        try:
            subprocess.run(cmd, check=True)
            print("旁白录制完成")
            return True
        except subprocess.CalledProcessError as e:
            print(f"旁白录制失败: {e}")
            return False
    
    def combine_audio_video(self):
        """合成音频和视频"""
        print("\n合成音频和视频...")
        
        cmd = [
            self.ffmpeg_path,
            "-i", str(self.video_file),
            "-i", str(self.audio_file),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            str(self.final_video)
        ]
        
        try:
            subprocess.run(cmd, check=True)
            print("合成完成")
            return True
        except subprocess.CalledProcessError as e:
            print(f"合成失败: {e}")
            return False
    
    def run(self):
        """运行完整的录制流程"""
        print("=== 高质量演示视频录制 ===")
        
        # 检查ffmpeg
        if not self.check_ffmpeg():
            print("错误: ffmpeg不可用")
            return
        
        # 启动机器人仿真软件
        print("\n启动机器人仿真软件...")
        demo_cmd = [
            sys.executable,
            str(PROJECT_ROOT / "robot_demo_pyside6.py")
        ]
        
        demo_process = subprocess.Popen(demo_cmd)
        time.sleep(5)  # 等待应用启动
        
        # 录制屏幕
        if not self.record_screen():
            demo_process.terminate()
            return
        
        # 停止演示程序
        demo_process.terminate()
        try:
            demo_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            demo_process.kill()
        
        # 录制旁白
        # self.record_narration()
        
        # 合成音频和视频
        # self.combine_audio_video()
        
        print("\n=== 录制完成 ===")
        print(f"原始视频: {self.video_file}")
        # print(f"旁白音频: {self.audio_file}")
        # print(f"最终视频: {self.final_video}")
        print("\n请检查视频质量，确保所有功能都已清晰展示")

def main():
    """主函数"""
    recorder = HighQualityDemoRecorder()
    recorder.run()

if __name__ == "__main__":
    main()
