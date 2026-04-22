"""
Utility helpers shared across modules.
"""

import os
import random
import numpy as np


def set_global_seed(seed: int) -> None:
    """
    재현 가능한 실험을 위해 python / numpy 난수 생성기 시드를 일괄 설정.
    PYTHONHASHSEED도 함께 설정해 set/dict 해시 순서까지 고정한다.
    """
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
