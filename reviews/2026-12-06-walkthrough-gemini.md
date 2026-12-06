整体来看，演习的文案克制、无空话黑话、无感叹号，颜文字严格控制在开场和落幕各一次（且主动剥离了子进程输出里的颜文字），`fixtures/` 与 `mock_agent.py` 的文本质量也很高。主要问题集中在**旁白与 `orch` 原始输出的视觉混排**、**个别幕次剧情断档**、**流程步数标注失准**以及**几处交互提示/标点细节**。

### 对照 `review-checklist.md`（文案与终端相关项）
- **A. 总体**：核心意象清晰 ✓；工作层（`orch` 原始日志）与氛围/导播层（演习旁白）未做非颜色隔离 ✗；颜色与停顿各有用途 ✓。
- **B. 排版**：中西文混排基本合规，但存在 1 处汉字间多余空格、1 处英文使用全角方括号 ✗。
- **C. 界面/终端交互**：状态与旁白在 `NO_COLOR` 下无法与 `orch` 输出区分 ✗；个别报错缺下一步、真跑空选择顺序反了 ✗。
- **G. 文案**：首句即结论、无空洞形容词 ✓；颜文字位置合规 ✓；术语存在少量不统一（如「演员」与「模拟 agent」、「流程第 0/5/7 步」与「准备/日常」）✗。

---

### 必须改

1. **旁白与 `orch` 原始输出混排，无法分辨，且多处粘连、重复**
   - **位置**：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L137-L142)、[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L168-L170)、[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L403)；[2026-12-06-walkthrough-transcript.txt](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L55-L57)、[L133-L137](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L133-L137)、[L165-L166](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L165-L166)、[L169](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L169)、[L210-L211](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L210-L211)、[L295-L299](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L295-L299)
   - **原文**：
     - `orch` 输出与旁白都顶格且共用相同符号（`✓`、`↪`、`↷`、`↩`、`■`），例如 `transcript:165-166`：
       `✓ 已清除 codex 的额度记录`
       `✓ 已清除 Codex 额度冷却标记。`
     - `transcript:169`：`这张单标了「档位：轻」，低档跑不动就自动换高一档重跑。`（连符号和颜色都没有）
     - `transcript:134-135`：`✓ DeepSeek 按接手说明完成交付……` 紧接 `↷ Codex 额度冷却中，跳过。`（无空行分隔，易误以为属于上一张单）
     - `transcript:210-211`：`status` 表格末行直接紧贴 `■ 已停止 1206-172939-709，状态为 stopped。`
   - **建议改为**：
     - 给子进程原始输出加轻量非颜色前缀（例如每行前加 `  │ ` 或两格缩进），让演习旁白顶格并在前后留空行，保证在 `NO_COLOR` 下也能一眼区分「命令日志」和「导播旁白」。
     - 第 4 幕开场旁白（`run_demo.py:403`）统一走旁白样式（如 `▸ 这张单标了「档位：轻」，低档跑不动就自动换高一档重跑。`）。
     - 在第 2、3、6 幕的各子步骤之间加空行；把与 `orch` 原样重复的旁白改为补充关键信息（例如 `run_demo.py:471` 改为 `✓ 已归档 {len(before)} 条运行记录（交付物 plans/、receipts/、reviews/ 原样保留）。`）。

2. **开场直接倾倒 9 行内部 `git` 初始化输出，打断开场节奏**
   - **位置**：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L220-L224)；[2026-12-06-walkthrough-transcript.txt](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L3-L11)
   - **原文**：在 `沙盒目录 ...` 后、`序幕` 前直接输出 `$ git init -b main --template=` 到 `create mode 100644 brew.py` 共 9 行。
   - **建议改为**：`setup()` 中的沙盒建仓与初始提交改为静默执行（仅失败时报错并输出详情），开场信息结束后直接进入 `序幕`。

3. **部分幕次关键剧情断档或暴露内部剧本标记，单看终端难以理解**
   - **位置**：
     - 第 6 幕：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L445-L448) / [transcript:236-237](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L236-L237)
     - 第 3 幕：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L382-L383) / [transcript:135-136](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L135-L136)
     - 第 5 幕：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L416) / [transcript:183](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L183)
     - 第 5 幕：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L427) / [transcript:192-194](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L192-L194)
   - **原文**：
     - 第 6 幕第 1 轮 `REQUEST_CHANGES` 后未作说明即运行 `review --working` 并 `APPROVE`。
     - 第 3 幕 `roast-notes.md` 前仅输出 `↷ Codex 额度冷却中，跳过。`，未交代这是一张「类型：调研」的派活单。
     - 第 5 幕回显：`... run deepseek "扫描全部历史配方 <!-- demo: slow -->" --title 扫描全部历史配方 --bg --no-skills`（把模拟脚本的 `<!-- demo: slow -->` 暴露给了观众，易误以为是 `orch` 语法）。
     - 第 5 幕 `wait ... --timeout 2` 超时返回退出码 3 后无旁白，直接 `stop`。
   - **建议改为**：
     - 第 6 幕修改 `brew.py` 后补一句旁白：`▸ 已修正工作区里的 brew.py（拒绝 0 秒），用 --working 复查未提交改动。`
     - 第 3 幕调研单前空一行，改为：`↷ 调研单（类型：调研）：Codex 额度冷却中，跳过并交给 Gemini 与 DeepSeek 并行。`
     - 第 5 幕命令回显隐藏 `<!-- demo: slow -->`（或通过 fixture 文件 `-f` 传给 `run`），并在 `wait --timeout 2` 后补一句：`▸ 等待超时（退出码 3），任务仍在运行，下面手动喊停。`

4. **幕次标题中的「流程第 N 步」标注与定稿和工作流定义不符**
   - **位置**：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L24-L33)、[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L506-L509)；[transcript:13](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L13)、[L182](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L182)、[L275](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L275)
   - **原文**：
     - `── 序幕 · 通电与试音 · 流程第 0 步（准备） ──`
     - `── 第 5 幕 · 跟踪日志与中途喊停 · 流程第 5 步（日常） ──`
     - `── 第 7 幕 · 清空归档与恢复 · 流程第 7 步（日常收尾） ──`
     - 真跑第 2 幕：`── 第 2 幕 · 派出极简任务 · 流程第 4–6 步 ──`
   - **建议改为**：不要硬套 `流程第 {step}`，按定稿第 3 节区分流程步骤与准备/日常：
     - 序幕：`── 序幕 · 通电与试音 · 准备 ──`
     - 第 5 幕：`── 第 5 幕 · 跟踪日志与中途喊停 · 日常 ──`
     - 第 7 幕：`── 第 7 幕 · 清空归档与恢复 · 日常 ──`
     - 真跑第 2 幕：`── 第 2 幕 · 派出极简任务 · 流程第 4–5 步 ──`

5. **交互确认与报错里的标点、空格和顺序问题**
   - **位置**：[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L108)、[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L599-L608)、[run_demo.py](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L636)
   - **原文**：
     - `run_demo.py:603`：`ask("确认继续？［y/N］")`（英文用了全角方括号 `［ ］` 且缺尾空格，与第 514 行 `[Enter]` 不统一）
     - `run_demo.py:599-608`：`--mode live --only 3,4,5` 时，先打印「预计发起 0 次真实 agent 调用……」并问 `确认继续？`，输入 `y` 后才报 `所选幕次没有真跑内容。`（且缺下一步）
     - `run_demo.py:108`：`f"演示端口 {requested or '8766 起'} 不可用。请通过 --port 指定空端口。"`（未指定端口时拼出 `8766 起 不可用`，汉字间多出空格）
     - `run_demo.py:636`：`f"✗ 第 {demo.act} 幕清理失败：{error}。请检查沙盒是否仍被占用。"`（`{error}` 已带句号时会拼出 `。。`）
   - **建议改为**：
     - `run_demo.py:603`：`ask("确认继续？[y/N] ")`
     - 将 `if not selected:` 移至第 599 行之前，提示改为：`所选幕次没有真跑内容。真跑模式只支持第 0、1、2、6、7 幕，请调整 --only 或改用 --mode mock。`
     - `run_demo.py:108`：区分有/无指定端口，无指定时写 `8766 起没有可用演示端口。请通过 --port 指定空端口。`
     - `run_demo.py:636`：对 `{error}` 去掉末尾句号后再拼接（`{str(error).rstrip('。')}。`）。

---

### 建议改

1. **几处旁白与 `◈ 看板` 提示可更准确、更有引导性**
   - [run_demo.py:344](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L344)（[transcript:95](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L95)）：`✓ Gemini 找到 2 处问题：水温单位缺空格，空配方缺提示。` → 建议改用 `↩` 并写明退回：`↩ Gemini 退回第 1 版，指出 2 处问题：水温单位缺空格，空配方缺提示。`
   - [run_demo.py:411](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L411)（[transcript:180](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L180)）：`✓ 轻档受阻，中档重跑后交付。` → 建议点明触发原因：`✓ 轻档回执 blocked，自动升到中档重跑后交付。`
   - [run_demo.py:461](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L461)（[transcript:273](file:///D:/OrchProj/reviews/2026-12-06-walkthrough-transcript.txt#L273)）：第 3 轮建议体现 `--force`：`✓ 使用 --force 放行第 3 轮，审查结论为 APPROVE。`
   - [run_demo.py:335](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L335)、[L355](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L355)、[L531-L533](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L531-L533)：`◈ 看板` 提示可补上位置指引（`右侧可点开方案全文`、`左上角切到「按任务」`）；落幕看板停留提示前加空行，顺手给出 2 个可点的看点（任务线、回执标签页）。

2. **用词与报错细节统一**
   - [run_demo.py:76](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L76)：`沙盒不能经由符号链接或目录联接：{path}` → 补下一步：`沙盒不能经由符号链接或目录联接：{path}。请通过 --workdir 指定实体目录。`
   - [run_demo.py:217](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L217)：`请运行 orch doctor 查看安装提示` → 改为 `请运行 python orch.py doctor 查看安装提示`，与仓库实际命令一致。
   - [run_demo.py:412](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L412)：`两条运行记录` → 改为 `2 条运行记录`，与同文件其他数字（`2 处`、`4 步`、`1 份`、`2 轮`）统一。
   - [run_demo.py:525](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L525) 与 [L616](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L616)：开场写 `模拟模式` / `真跑模式`，落幕写 `mock` / `live`，建议统一为 `模拟（mock · 0 费用）` / `真跑（live · 真实额度）`。
   - [run_demo.py:536](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L536)、[L614](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L614)：启动前校验失败（614 行）建议写 `✗ 启动失败：{error}`，序幕失败（`act == 0`）写 `✗ 序幕失败：{error}`，避免出现「第 0 幕」。
   - [run_demo.py:576-588](file:///D:/OrchProj/examples/walkthrough/run_demo.py#L576-L588)：`--help` 的 `description` 为英文，且 8 个参数里只有 2 个写了 `help`，建议统一补齐中文说明。

3. **README 作为一页速查的补强**
   - [README.md:5-9](file:///D:/OrchProj/examples/walkthrough/README.md#L5-L9)：3 条示例命令建议加简短行尾注释（如 `# 剧场模式 + 看板`、`# 无头快速冒烟`、`# 只跑第 6 幕并逐幕暂停`），方便扫读复制。
   - [README.md:11](file:///D:/OrchProj/examples/walkthrough/README.md#L11)：补一句怎么看看板（例如「看板里可切到『按任务』看返工线与并行线，点卡片看『回执』和『输出』；演习结束按 Enter 关闭看板」）。
   - [README.md:27](file:///D:/OrchProj/examples/walkthrough/README.md#L27)：`演员逐行停 0.35 秒，4 处停 2 秒。` 中的「演员」是内部设计用语，与第 3 行「模拟 agent」不统一，建议改为 `模拟 agent 逐行停 0.35 秒，4 处关键节点停 2 秒。`

VERDICT: REQUEST_CHANGES
