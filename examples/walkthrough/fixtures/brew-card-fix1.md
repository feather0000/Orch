# 派活单：冲煮卡片返工

类型：简单

交付文件：`brew_card.py`

水温与单位间加空格。配方名为空时显示「请选择配方」。

```python
def brew_card(recipe, temperature):
    if not recipe.strip():
        return "请选择配方"
    return f"{recipe} · {temperature} °C"
```

<!-- demo: ok -->
