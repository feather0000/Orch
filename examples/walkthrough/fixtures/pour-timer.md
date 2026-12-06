# 派活单：分段注水提示

类型：简单

交付文件：`pour_timer.py`

在闷蒸结束时提示开始注水。

```python
def pour_prompt(elapsed, bloom_seconds=30):
    return "开始注水" if elapsed == bloom_seconds else ""
```

<!-- demo: quota-once -->
