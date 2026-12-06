"""手冲咖啡计时器。"""

DEFAULT_SECONDS = 180


def countdown(seconds):
    return range(seconds, 0, -1)


if __name__ == "__main__":
    print(f"冲煮计时：{DEFAULT_SECONDS} 秒")
