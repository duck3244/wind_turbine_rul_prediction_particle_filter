"""
Main Execution Script
풍력 터빈 RUL 예측 프로젝트 메인 실행 스크립트
"""

import argparse
import logging
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# 모듈 임포트
from data_loader import WindTurbineDataLoader
from particle_filter import ParticleFilterRUL, AdaptiveParticleFilter, MultiModelParticleFilter
from rul_predictor import RULPredictor, run_comparative_analysis
from evaluation import PerformanceEvaluator, ComparativeAnalyzer

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('rul_prediction.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def setup_directories():
    """결과 저장을 위한 디렉터리 설정"""
    directories = ['results', 'models', 'reports', 'figures']
    for directory in directories:
        if not os.path.exists(directory):
            os.makedirs(directory)
            logger.info(f"디렉터리 생성: {directory}")


def parse_arguments():
    """명령행 인자 파싱"""
    parser = argparse.ArgumentParser(description='Wind Turbine RUL Prediction with Particle Filter')
    
    # 기본 설정
    parser.add_argument('--mode', type=str, default='single', 
                       choices=['single', 'comparison', 'analysis', 'demo'],
                       help='실행 모드 선택')
    
    # 데이터 설정
    parser.add_argument('--data-source', type=str, default='simulation',
                       choices=['simulation', 'file'],
                       help='데이터 소스')
    parser.add_argument('--data-file', type=str, default=None,
                       help='데이터 파일 경로 (data-source=file인 경우)')
    parser.add_argument('--data-length', type=int, default=200,
                       help='시뮬레이션 데이터 길이')
    
    # 터빈 설정
    parser.add_argument('--turbine-id', type=int, default=1,
                       help='터빈 식별번호')
    parser.add_argument('--turbine-ids', type=int, nargs='+', default=[1, 2, 3],
                       help='비교 분석용 터빈 ID 목록')
    
    # 필터 설정
    parser.add_argument('--filter-type', type=str, default='basic',
                       choices=['basic', 'adaptive', 'multi_model'],
                       help='필터 타입')
    parser.add_argument('--n-particles', type=int, default=1000,
                       help='파티클 개수')
    parser.add_argument('--process-noise', type=float, default=5.0,
                       help='프로세스 노이즈')
    parser.add_argument('--measurement-noise', type=float, default=0.1,
                       help='측정 노이즈')
    
    # 출력 설정
    parser.add_argument('--save-results', action='store_true', default=True,
                       help='결과 저장 여부')
    parser.add_argument('--save-figures', action='store_true', default=True,
                       help='그래프 저장 여부')
    parser.add_argument('--show-plots', action='store_true', default=True,
                       help='그래프 표시 여부')
    parser.add_argument('--output-dir', type=str, default='results',
                       help='출력 디렉터리')
    
    # 고급 설정
    parser.add_argument('--initial-rul-min', type=float, default=400,
                       help='초기 RUL 최소값')
    parser.add_argument('--initial-rul-max', type=float, default=500,
                       help='초기 RUL 최대값')
    parser.add_argument('--degradation-model', type=str, default='linear',
                       choices=['linear', 'exponential', 'weibull'],
                       help='Degradation 모델')
    parser.add_argument('--observation-model', type=str, default='linear',
                       choices=['linear', 'exponential'],
                       help='관측 모델')
    
    return parser.parse_args()


def run_single_prediction(args):
    """단일 RUL 예측 실행"""
    logger.info("=== 단일 RUL 예측 실행 ===")
    
    # 필터별 파라미터 설정
    if args.filter_type == 'basic':
        filter_params = {
            'n_particles': args.n_particles,
            'process_noise': args.process_noise,
            'measurement_noise': args.measurement_noise
        }
    elif args.filter_type == 'adaptive':
        filter_params = {
            'initial_particles': args.n_particles,
            'min_particles': args.n_particles // 4,
            'max_particles': args.n_particles * 2,
            'process_noise': args.process_noise,
            'measurement_noise': args.measurement_noise
        }
    elif args.filter_type == 'multi_model':
        filter_params = {
            'models': ['linear', 'exponential'],
            'n_particles_per_model': args.n_particles // 2,
            'process_noise': args.process_noise,
            'measurement_noise': args.measurement_noise
        }
    else:
        raise ValueError(f"지원되지 않는 필터 타입: {args.filter_type}")

    # 예측기 초기화
    predictor = RULPredictor(
        turbine_id=args.turbine_id,
        filter_type=args.filter_type,
        filter_params=filter_params
    )

    # 데이터 로딩
    if args.data_source == 'simulation':
        sensor_data = predictor.load_data(data_length=args.data_length)
    else:
        sensor_data = predictor.load_data(data_source='file', file_path=args.data_file)

    logger.info(f"데이터 로딩 완료: {len(sensor_data)} samples")

    # 전처리
    predictor.preprocess_data()

    # RUL 예측
    initial_rul_range = (args.initial_rul_min, args.initial_rul_max)
    rul_predictions, uncertainties = predictor.predict_rul(
        initial_rul_range=initial_rul_range,
        degradation_model=args.degradation_model,
        observation_model=args.observation_model
    )

    logger.info(f"예측 완료: 최종 RUL = {rul_predictions[-1]:.1f} ± {uncertainties[-1]:.1f}")

    # 성능 평가
    performance = predictor.evaluate_performance()
    logger.info(f"성능 평가 - MAE: {performance['mae']:.2f}, 정확도(25h): {performance['accuracy_25h']:.1f}%")

    # 시각화
    if args.show_plots:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        save_path = f"{args.output_dir}/single_prediction_{args.turbine_id}_{timestamp}.png" if args.save_figures else None
        predictor.visualize_results(save_path=save_path)

    # 결과 저장
    if args.save_results:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # 결과 내보내기
        results_file = f"{args.output_dir}/rul_results_{args.turbine_id}_{timestamp}.csv"
        predictor.export_results(results_file, format='csv')

        # 모델 저장
        model_file = f"models/rul_model_{args.turbine_id}_{timestamp}.pkl"
        predictor.save_model(model_file)

        # 리포트 생성
        report = predictor.generate_report()
        report_file = f"reports/rul_report_{args.turbine_id}_{timestamp}.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)

        logger.info(f"결과 저장 완료: {args.output_dir}")

    return predictor, performance


def run_comparison_analysis(args):
    """모델 비교 분석 실행"""
    logger.info("=== 모델 비교 분석 실행 ===")

    # 비교할 필터 타입들
    filter_types = ['basic', 'adaptive', 'multi_model']
    results = {}
    predictors = {}

    for filter_type in filter_types:
        logger.info(f"필터 분석 중: {filter_type}")

        # 필터별 파라미터 설정
        if filter_type == 'multi_model':
            filter_params = {'n_particles_per_model': args.n_particles // 2}
        else:
            filter_params = {
                'n_particles': args.n_particles,
                'process_noise': args.process_noise,
                'measurement_noise': args.measurement_noise
            }

        # 예측기 실행
        predictor = RULPredictor(
            turbine_id=args.turbine_id,
            filter_type=filter_type,
            filter_params=filter_params
        )

        # 동일한 데이터 사용
        if args.data_source == 'simulation':
            sensor_data = predictor.load_data(data_length=args.data_length)
        else:
            sensor_data = predictor.load_data(data_source='file', file_path=args.data_file)

        predictor.preprocess_data()

        # 예측 실행
        initial_rul_range = (args.initial_rul_min, args.initial_rul_max)
        rul_pred, uncertainties = predictor.predict_rul(
            initial_rul_range=initial_rul_range,
            degradation_model=args.degradation_model
        )

        # 성능 평가
        performance = predictor.evaluate_performance()

        results[filter_type] = performance
        predictors[filter_type] = predictor

        logger.info(f"{filter_type} - MAE: {performance['mae']:.2f}, Score: {performance['overall_score']:.1f}")

    # 비교 분석 수행
    analyzer = ComparativeAnalyzer()

    # 데이터 준비
    models_data = {}
    for filter_type, predictor in predictors.items():
        true_vals = predictor.true_rul
        pred_vals = predictor.rul_predictions
        uncertainties = predictor.uncertainties
        models_data[filter_type] = (true_vals, pred_vals, uncertainties)

    # 비교 연구 실행
    comparison_results = analyzer.run_comparative_study(models_data, save_results=args.save_results)

    # 결과 출력
    print("\n=== 모델 비교 결과 ===")
    comparison_df = comparison_results['comparison_table']
    print(comparison_df[['mae', 'rmse', 'accuracy_25h', 'overall_score']].round(2))

    # 최고 성능 모델 식별
    best_model = comparison_df['overall_score'].idxmax()
    print(f"\n최고 성능 모델: {best_model}")
    print(f"성능 점수: {comparison_df.loc[best_model, 'overall_score']:.1f}/100")

    return comparison_results, predictors


def run_parameter_analysis(args):
    """파라미터 분석 실행"""
    logger.info("=== 파라미터 분석 실행 ===")

    # 분석할 파라미터 범위
    particle_counts = [100, 500, 1000, 2000]
    process_noises = [1.0, 3.0, 5.0, 10.0]

    results_matrix = {}

    # 동일한 데이터 사용을 위해 미리 생성
    data_loader = WindTurbineDataLoader(turbine_id=args.turbine_id, data_length=args.data_length)
    sensor_data = data_loader.simulate_sensor_data()
    health_indices = data_loader.get_health_index(sensor_data)
    true_rul = sensor_data['rul'].values

    logger.info("파라미터 조합 분석 시작...")

    for n_particles in particle_counts:
        for process_noise in process_noises:
            combo_name = f"P{n_particles}_N{process_noise}"
            logger.info(f"분석 중: {combo_name}")

            # 필터 생성 및 실행
            pf = ParticleFilterRUL(
                n_particles=n_particles,
                process_noise=process_noise,
                measurement_noise=args.measurement_noise
            )

            pf.initialize_particles((args.initial_rul_min, args.initial_rul_max))
            rul_pred, uncertainties = pf.run_filter(health_indices)

            # 성능 평가
            evaluator = PerformanceEvaluator()
            metrics = evaluator.comprehensive_evaluation(true_rul, rul_pred, uncertainties)

            results_matrix[combo_name] = {
                'n_particles': n_particles,
                'process_noise': process_noise,
                'mae': metrics['mae'],
                'rmse': metrics['rmse'],
                'accuracy_25h': metrics['accuracy_25h'],
                'overall_score': metrics['overall_score']
            }

    # 결과 시각화
    _visualize_parameter_analysis(results_matrix, particle_counts, process_noises, args)

    # 최적 파라미터 찾기
    best_combo = max(results_matrix.keys(), key=lambda x: results_matrix[x]['overall_score'])
    best_result = results_matrix[best_combo]

    print(f"\n=== 최적 파라미터 ===")
    print(f"파티클 수: {best_result['n_particles']}")
    print(f"프로세스 노이즈: {best_result['process_noise']}")
    print(f"성능 점수: {best_result['overall_score']:.1f}/100")

    return results_matrix, best_result


def _visualize_parameter_analysis(results_matrix, particle_counts, process_noises, args):
    """파라미터 분석 결과 시각화"""

    # 결과를 매트릭스 형태로 변환
    mae_matrix = np.zeros((len(particle_counts), len(process_noises)))
    score_matrix = np.zeros((len(particle_counts), len(process_noises)))

    for i, n_particles in enumerate(particle_counts):
        for j, process_noise in enumerate(process_noises):
            combo_name = f"P{n_particles}_N{process_noise}"
            mae_matrix[i, j] = results_matrix[combo_name]['mae']
            score_matrix[i, j] = results_matrix[combo_name]['overall_score']

    # 히트맵 생성
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))

    # MAE 히트맵
    im1 = axes[0].imshow(mae_matrix, cmap='RdYlBu_r', aspect='auto')
    axes[0].set_title('Mean Absolute Error')
    axes[0].set_xlabel('Process Noise')
    axes[0].set_ylabel('Number of Particles')
    axes[0].set_xticks(range(len(process_noises)))
    axes[0].set_xticklabels(process_noises)
    axes[0].set_yticks(range(len(particle_counts)))
    axes[0].set_yticklabels(particle_counts)

    # 값 표시
    for i in range(len(particle_counts)):
        for j in range(len(process_noises)):
            axes[0].text(j, i, f'{mae_matrix[i, j]:.1f}',
                        ha='center', va='center', color='white', fontweight='bold')

    plt.colorbar(im1, ax=axes[0])

    # 종합 점수 히트맵
    im2 = axes[1].imshow(score_matrix, cmap='RdYlGn', aspect='auto')
    axes[1].set_title('Overall Performance Score')
    axes[1].set_xlabel('Process Noise')
    axes[1].set_ylabel('Number of Particles')
    axes[1].set_xticks(range(len(process_noises)))
    axes[1].set_xticklabels(process_noises)
    axes[1].set_yticks(range(len(particle_counts)))
    axes[1].set_yticklabels(particle_counts)

    # 값 표시
    for i in range(len(particle_counts)):
        for j in range(len(process_noises)):
            axes[1].text(j, i, f'{score_matrix[i, j]:.1f}',
                        ha='center', va='center', color='white', fontweight='bold')

    plt.colorbar(im2, ax=axes[1])

    plt.tight_layout()

    if args.save_figures:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        plt.savefig(f"{args.output_dir}/parameter_analysis_{timestamp}.png", dpi=300, bbox_inches='tight')

    if args.show_plots:
        plt.show()


def run_demo():
    """데모 실행"""
    logger.info("=== RUL 예측 데모 실행 ===")

    print("""
    ===============================================
    풍력 터빈 RUL 예측 데모
    ===============================================
    
    이 데모는 Particle Filter를 사용한 풍력 터빈의
    잔여 수명(RUL) 예측 시스템을 보여줍니다.
    
    단계:
    1. 센서 데이터 시뮬레이션
    2. 건강 지수 계산
    3. Particle Filter 기반 RUL 예측
    4. 성능 평가 및 시각화
    """)

    # 기본 설정으로 예측 실행
    predictor = RULPredictor(
        turbine_id=1,
        filter_type='basic',
        filter_params={'n_particles': 1000, 'process_noise': 5.0}
    )

    print("1. 센서 데이터 시뮬레이션...")
    sensor_data = predictor.load_data(data_length=150)
    print(f"   - 생성된 데이터: {len(sensor_data)} samples")

    print("2. 데이터 전처리...")
    predictor.preprocess_data()
    print("   - 이상치 제거 및 평활화 완료")

    print("3. RUL 예측 실행...")
    rul_pred, uncertainties = predictor.predict_rul()
    print(f"   - 최종 예측 RUL: {rul_pred[-1]:.1f} ± {uncertainties[-1]:.1f} 시간")

    print("4. 성능 평가...")
    try:
        performance = predictor.evaluate_performance()
        print(f"   - 평균 절대 오차: {performance['mae']:.2f} 시간")
        print(f"   - 25시간 이내 정확도: {performance['accuracy_25h']:.1f}%")
        print(f"   - 종합 성능 점수: {performance.get('overall_score', 'N/A')}/100")
    except Exception as e:
        logger.warning(f"성능 평가 중 경고: {e}")
        # 간단한 성능 지표만 계산
        mae = np.mean(np.abs(rul_pred - predictor.true_rul))
        accuracy_25h = np.mean(np.abs(rul_pred - predictor.true_rul) <= 25) * 100
        print(f"   - 평균 절대 오차: {mae:.2f} 시간")
        print(f"   - 25시간 이내 정확도: {accuracy_25h:.1f}%")
        performance = {'mae': mae, 'accuracy_25h': accuracy_25h}

    print("5. 결과 시각화...")
    try:
        predictor.visualize_results()
    except Exception as e:
        logger.warning(f"시각화 중 경고: {e}")
        print("   - 시각화를 건너뜁니다.")

    # 리포트 출력
    print("\n6. 요약 리포트:")
    try:
        report = predictor.generate_report()
        print(report)
    except Exception as e:
        logger.warning(f"리포트 생성 중 경고: {e}")
        print(f"""
        ================================
        간단 성능 요약
        ================================
        
        터빈 ID: 1
        데이터 길이: {len(sensor_data)} samples
        최종 예측 RUL: {rul_pred[-1]:.1f} ± {uncertainties[-1]:.1f} 시간
        평균 절대 오차: {performance.get('mae', 'N/A'):.2f} 시간
        25시간 이내 정확도: {performance.get('accuracy_25h', 'N/A'):.1f}%
        
        ================================
        """)

    print("데모 완료!")
    return predictor


def main():
    """메인 함수"""
    # 디렉터리 설정
    setup_directories()

    # 인자 파싱
    args = parse_arguments()

    logger.info(f"RUL 예측 시스템 시작 - 모드: {args.mode}")

    try:
        if args.mode == 'single':
            predictor, performance = run_single_prediction(args)

        elif args.mode == 'comparison':
            comparison_results, predictors = run_comparison_analysis(args)

        elif args.mode == 'analysis':
            results_matrix, best_result = run_parameter_analysis(args)

        elif args.mode == 'demo':
            predictor = run_demo()

        else:
            raise ValueError(f"지원되지 않는 모드: {args.mode}")

        logger.info("실행 완료")

    except Exception as e:
        logger.error(f"실행 중 오류 발생: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()