# 派活单：电子秤归零

类型：简单
档位：轻
档位理由：要写的代码已经写在单子里，照抄再跑测试就行。

交付文件：`scale_check.py`

添加归零检查，允许默认 ±0.1 克的读数误差。

```python
def is_zero(grams, tolerance=0.1):
    return abs(grams) <= tolerance
```

<!-- demo: blocked-low -->
