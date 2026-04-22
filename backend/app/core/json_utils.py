"""
NaN / Infinity 를 표준 JSON 으로 직렬화 가능한 값(None)으로 바꾸는 유틸.
evaluate_performance 가 일부 지표를 NaN 으로 돌려주는데, 표준 json 은 이를
"NaN" 같은 비-표준 토큰으로 출력하여 브라우저 JSON.parse 가 거부한다.
"""

import math
from typing import Any


def sanitize_json(value: Any) -> Any:
    """재귀적으로 NaN / ±Inf 를 None 으로 치환."""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, dict):
        return {k: sanitize_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_json(v) for v in value]
    return value
