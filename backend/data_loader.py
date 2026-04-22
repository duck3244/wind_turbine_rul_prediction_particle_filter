"""
Wind Turbine Data Loader Module
풍력 터빈 센서 데이터 시뮬레이션 및 건강 지수 계산
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from typing import Tuple, Dict, Any
import warnings

from utils import set_global_seed
from config import DegradationConfig

warnings.filterwarnings('ignore')


class WindTurbineDataLoader:
    """
    Wind Turbine 데이터 로더 클래스
    실제 센서 데이터를 시뮬레이션하거나 로드하는 기능을 제공
    """
    
    def __init__(self, turbine_id: int = 1, data_length: int = 1000):
        """
        데이터 로더 초기화
        
        Args:
            turbine_id: 터빈 식별번호
            data_length: 생성할 데이터 길이
        """
        self.turbine_id = turbine_id
        self.data_length = data_length
        self.features = ['temperature', 'vibration', 'current', 'voltage', 'power_output']
        
        # 센서 정상 운전 범위 정의
        self.normal_ranges = {
            'temperature': {'min': 50, 'max': 70, 'critical': 90},
            'vibration': {'min': 0.3, 'max': 0.7, 'critical': 3.0},
            'current': {'min': 80, 'max': 120, 'critical': 150},
            'voltage': {'min': 380, 'max': 420, 'critical': 350},
            'power_output': {'min': 1200, 'max': 1800, 'critical': 1000}
        }
        
    def simulate_sensor_data(self, seed: int = 42) -> pd.DataFrame:
        """
        풍력 터빈 센서 데이터 시뮬레이션
        
        Args:
            seed: 랜덤 시드
            
        Returns:
            시뮬레이션된 센서 데이터 DataFrame
        """
        set_global_seed(seed)
        time_steps = np.arange(self.data_length)
        
        # 정상 운전 시 기본 값들 (주기적 변동 포함)
        base_temp = 60 + 10 * np.sin(time_steps * 0.01) + np.random.normal(0, 2, self.data_length)
        base_vibration = 0.5 + 0.2 * np.sin(time_steps * 0.02) + np.random.normal(0, 0.1, self.data_length)
        base_current = 100 + 20 * np.sin(time_steps * 0.015) + np.random.normal(0, 5, self.data_length)
        base_voltage = 400 + 10 * np.sin(time_steps * 0.01) + np.random.normal(0, 3, self.data_length)
        base_power = 1500 + 300 * np.sin(time_steps * 0.01) + np.random.normal(0, 50, self.data_length)
        
        # 시간에 따른 degradation 추가 (RUL과 반비례)
        degradation_factor = np.linspace(0, 1, self.data_length)
        
        # 각 센서별 degradation 패턴 적용
        temperature = self._apply_temperature_degradation(base_temp, degradation_factor)
        vibration = self._apply_vibration_degradation(base_vibration, degradation_factor)
        current = self._apply_current_degradation(base_current, degradation_factor)
        voltage = self._apply_voltage_degradation(base_voltage, degradation_factor)
        power_output = self._apply_power_degradation(base_power, degradation_factor)
        
        # RUL 계산 (남은 운전 시간, 단위: 시간)
        max_rul = DegradationConfig().max_rul
        rul = max_rul * (1 - degradation_factor)
        
        data = pd.DataFrame({
            'timestamp': time_steps,
            'temperature': temperature,
            'vibration': vibration,
            'current': current,
            'voltage': voltage,
            'power_output': power_output,
            'rul': rul,
            'degradation_factor': degradation_factor
        })
        
        return data
    
    def _apply_temperature_degradation(self, base_temp: np.ndarray, degradation: np.ndarray) -> np.ndarray:
        """베어링 마모로 인한 온도 상승"""
        return base_temp + degradation * 20 + degradation**2 * 10
    
    def _apply_vibration_degradation(self, base_vibration: np.ndarray, degradation: np.ndarray) -> np.ndarray:
        """구조적 문제로 인한 진동 증가"""
        return base_vibration + degradation * 2 + degradation**3 * 1
    
    def _apply_current_degradation(self, base_current: np.ndarray, degradation: np.ndarray) -> np.ndarray:
        """전기적 문제로 인한 전류 변동 증가"""
        noise_factor = 1 + degradation * 2
        return base_current + degradation * np.random.normal(0, 10 * noise_factor, len(base_current))
    
    def _apply_voltage_degradation(self, base_voltage: np.ndarray, degradation: np.ndarray) -> np.ndarray:
        """전압 안정성 감소"""
        return base_voltage - degradation * 20 - degradation**2 * 10
    
    def _apply_power_degradation(self, base_power: np.ndarray, degradation: np.ndarray) -> np.ndarray:
        """전력 출력 감소"""
        return base_power - degradation * 500 - degradation**2 * 200
    
    def get_health_index(self, data: pd.DataFrame) -> np.ndarray:
        """
        센서 데이터로부터 건강 지수 계산
        
        Args:
            data: 센서 데이터 DataFrame
            
        Returns:
            건강 지수 배열 (0: 건강, 1: 위험)
        """
        # 각 센서별 정규화 (0: 정상, 1: 위험)
        temp_norm = self._normalize_sensor(data['temperature'], 60, 40)
        vib_norm = self._normalize_sensor(data['vibration'], 0.5, 2.5)
        current_norm = self._normalize_current(data['current'])
        voltage_norm = self._normalize_voltage(data['voltage'])
        power_norm = self._normalize_power(data['power_output'])
        
        # 가중 평균으로 건강 지수 계산
        weights = {
            'temperature': 0.25,
            'vibration': 0.25,
            'current': 0.20,
            'voltage': 0.15,
            'power': 0.15
        }
        
        health_index = (weights['temperature'] * temp_norm +
                       weights['vibration'] * vib_norm +
                       weights['current'] * current_norm +
                       weights['voltage'] * voltage_norm +
                       weights['power'] * power_norm)
        
        return np.clip(health_index, 0, 1)
    
    def _normalize_sensor(self, values: np.ndarray, normal_value: float, scale: float) -> np.ndarray:
        """센서 값 정규화 (정상값 기준)"""
        return np.abs(values - normal_value) / scale
    
    def _normalize_current(self, current: np.ndarray) -> np.ndarray:
        """전류 정규화 (변동성 기준)"""
        return np.abs(current - 100) / 50
    
    def _normalize_voltage(self, voltage: np.ndarray) -> np.ndarray:
        """전압 정규화 (정상 범위 기준)"""
        return np.maximum(0, (400 - voltage) / 50)  # 전압 하락을 문제로 간주
    
    def _normalize_power(self, power: np.ndarray) -> np.ndarray:
        """전력 정규화 (출력 감소 기준)"""
        return np.maximum(0, (1500 - power) / 1000)  # 출력 감소를 문제로 간주
    
    def get_sensor_statistics(self, data: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        """
        센서 데이터 통계 정보 계산
        
        Args:
            data: 센서 데이터 DataFrame
            
        Returns:
            센서별 통계 정보 딕셔너리
        """
        stats = {}
        for feature in self.features:
            stats[feature] = {
                'mean': data[feature].mean(),
                'std': data[feature].std(),
                'min': data[feature].min(),
                'max': data[feature].max(),
                'current': data[feature].iloc[-1]  # 현재값
            }
        return stats
    
    def detect_anomalies(self, data: pd.DataFrame, threshold: float = 2.0) -> Dict[str, np.ndarray]:
        """
        이상치 탐지 (Z-score 기반)
        
        Args:
            data: 센서 데이터 DataFrame
            threshold: 이상치 판단 임계값
            
        Returns:
            센서별 이상치 인덱스 딕셔너리
        """
        anomalies = {}
        for feature in self.features:
            z_scores = np.abs((data[feature] - data[feature].mean()) / data[feature].std())
            anomalies[feature] = np.where(z_scores > threshold)[0]
        return anomalies
    
    def visualize_sensor_data(self, data: pd.DataFrame, save_path: str = None):
        """
        센서 데이터 시각화
        
        Args:
            data: 센서 데이터 DataFrame
            save_path: 저장 경로 (옵션)
        """
        fig, axes = plt.subplots(3, 2, figsize=(15, 12))
        fig.suptitle(f'Wind Turbine {self.turbine_id} - Sensor Data Analysis', fontsize=16)
        
        # 온도
        axes[0, 0].plot(data['timestamp'], data['temperature'], 'r-', linewidth=2)
        axes[0, 0].axhline(y=self.normal_ranges['temperature']['critical'], 
                          color='red', linestyle='--', alpha=0.7, label='Critical')
        axes[0, 0].set_title('Temperature')
        axes[0, 0].set_ylabel('°C')
        axes[0, 0].grid(True)
        axes[0, 0].legend()
        
        # 진동
        axes[0, 1].plot(data['timestamp'], data['vibration'], 'orange', linewidth=2)
        axes[0, 1].axhline(y=self.normal_ranges['vibration']['critical'], 
                          color='red', linestyle='--', alpha=0.7, label='Critical')
        axes[0, 1].set_title('Vibration')
        axes[0, 1].set_ylabel('mm/s')
        axes[0, 1].grid(True)
        axes[0, 1].legend()
        
        # 전류
        axes[1, 0].plot(data['timestamp'], data['current'], 'b-', linewidth=2)
        axes[1, 0].axhline(y=self.normal_ranges['current']['critical'], 
                          color='red', linestyle='--', alpha=0.7, label='Critical')
        axes[1, 0].set_title('Current')
        axes[1, 0].set_ylabel('A')
        axes[1, 0].grid(True)
        axes[1, 0].legend()
        
        # 전압
        axes[1, 1].plot(data['timestamp'], data['voltage'], 'g-', linewidth=2)
        axes[1, 1].axhline(y=self.normal_ranges['voltage']['critical'], 
                          color='red', linestyle='--', alpha=0.7, label='Critical')
        axes[1, 1].set_title('Voltage')
        axes[1, 1].set_ylabel('V')
        axes[1, 1].grid(True)
        axes[1, 1].legend()
        
        # 전력 출력
        axes[2, 0].plot(data['timestamp'], data['power_output'], 'purple', linewidth=2)
        axes[2, 0].axhline(y=self.normal_ranges['power_output']['critical'], 
                          color='red', linestyle='--', alpha=0.7, label='Critical')
        axes[2, 0].set_title('Power Output')
        axes[2, 0].set_ylabel('kW')
        axes[2, 0].grid(True)
        axes[2, 0].legend()
        
        # 건강 지수
        health_index = self.get_health_index(data)
        axes[2, 1].plot(data['timestamp'], health_index, 'k-', linewidth=2)
        axes[2, 1].axhline(y=0.8, color='red', linestyle='--', alpha=0.7, label='Warning')
        axes[2, 1].set_title('Health Index')
        axes[2, 1].set_ylabel('Index (0-1)')
        axes[2, 1].set_xlabel('Time Steps')
        axes[2, 1].grid(True)
        axes[2, 1].legend()
        
        for ax in axes.flat:
            ax.set_xlabel('Time Steps')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
        
        plt.show()


def load_real_data(file_path: str) -> pd.DataFrame:
    """
    실제 데이터 파일 로드 (CSV, Excel 등)
    
    Args:
        file_path: 데이터 파일 경로
        
    Returns:
        로드된 데이터 DataFrame
    """
    try:
        if file_path.endswith('.csv'):
            data = pd.read_csv(file_path)
        elif file_path.endswith(('.xlsx', '.xls')):
            data = pd.read_excel(file_path)
        else:
            raise ValueError("지원되지 않는 파일 형식입니다.")
        
        return data
    except Exception as e:
        print(f"데이터 로드 오류: {e}")
        return None


if __name__ == "__main__":
    # 테스트 코드
    print("=== 데이터 로더 테스트 ===")
    
    # 데이터 로더 초기화
    loader = WindTurbineDataLoader(turbine_id=1, data_length=200)
    
    # 센서 데이터 시뮬레이션
    sensor_data = loader.simulate_sensor_data()
    print(f"생성된 데이터 shape: {sensor_data.shape}")
    
    # 건강 지수 계산
    health_index = loader.get_health_index(sensor_data)
    print(f"평균 건강 지수: {health_index.mean():.3f}")
    
    # 통계 정보
    stats = loader.get_sensor_statistics(sensor_data)
    print("\n센서 통계:")
    for sensor, stat in stats.items():
        print(f"{sensor}: 평균={stat['mean']:.2f}, 표준편차={stat['std']:.2f}")
    
    # 이상치 탐지
    anomalies = loader.detect_anomalies(sensor_data)
    print(f"\n이상치 개수: {sum(len(v) for v in anomalies.values())}")
    
    # 데이터 시각화
    loader.visualize_sensor_data(sensor_data)
