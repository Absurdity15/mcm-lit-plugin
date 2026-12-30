# mcm-lit 美赛文献检索插件

纯技能型插件（`SKILL.md` 为核心，**不依赖任何 MCP 服务**），跨平台支持 **Kimi Work**、**DeepSeek Harness（dsh）** 与 Claude 系环境，专门检索我们美赛资料库 `mcm-2027` 的 `index.md` 文献索引。

## 一句话使用示例

对 AI 说：**「查论文 微分方程」**（或直接输入 **`/mcm-lit 遗传算法`**）。

## 队友只需收藏这一个链接

- **插件仓库（本仓库）**：<https://github.com/Absurdity15/mcm-lit-plugin>
- **数据仓库 mcm-2027（索引所在）**：<https://github.com/Absurdity15/mcm-2027>
  - 注意：数据仓库是**私有仓库**，你的 GitHub 账号需先由管理员邀请为 Collaborator 才能 clone。
  - 首次使用前先把数据仓库克隆到本机任意目录：`git clone https://github.com/Absurdity15/mcm-2027.git`
  - 论文本体不在 git 仓库里：按检索结果给出的“来源压缩包 + 包内路径”，到下面的网盘分享**定点下载**对应文件即可。
- **网盘原始分享（论文与数据包出处）**：<https://pan.baidu.com/s/1rVzpX7-6rR7IHIw3dmryJQ?pwd=2027>　提取码：**`2027`**

---

## 各平台安装说明

### 1. Kimi Work

**方式 A：个人市场安装（本机维护者已登记）**
维护者本机的 Kimi Work「插件」页 →「个人」页签中可直接看到 `mcm-lit` 并点击 ＋ 安装；已安装后直接对话使用。

**方式 B：导入仓库链接安装（推荐给队友，跨机器通用）**
1. 在 Kimi Work「插件」页的个人市场 / Plugin Builder 导入入口，选择**“导入仓库链接”**，粘贴本仓库地址：
   `https://github.com/Absurdity15/mcm-lit-plugin`
2. 识别为纯技能型插件 `mcm-lit` 后确认安装（无需配置 MCP，安装后当前会话即可用，无需重启客户端）。
3. 触发方式：直接说 **“查论文 微分方程”**，或输入 **`/mcm-lit 微分方程`**（若客户端将插件技能显示为带命名空间的形式，按技能面板提示选择 `mcm-lit` 即可）。

### 2. DeepSeek Harness（dsh）

 dsh 的技能目录规范可能随版本变化，**这里给出保守方案**：

1. 下载或 clone 本仓库后，把文件夹名称改为 **`mcm-lit`**（确保目录内直接包含 `SKILL.md`，即 `mcm-lit/SKILL.md`，不要多套一层嵌套文件夹）。
2. **整个 `mcm-lit` 文件夹放入 dsh 的技能目录**中，然后重开 dsh 会话或重载技能。
3. **目录路径以 dsh 文档为准**（常见为 dsh 配置的 skills 目录或 `~/.claude/skills/` 一类路径，请以你安装的 dsh 版本官方文档说明为准）。
4. 本包同时带有 `.claude-plugin/plugin.json`：如果你的 dsh 版本支持按 Claude 系插件清单识别插件目录，也可以直接把整个 `mcm-lit` 目录作为插件加载；遇到识别差异时统一回到上面的“整个文件夹放入技能目录”保守方案。
5. 唤起方式：`/mcm-lit <关键词>` 或直接说 **“查论文 <关键词>”**。

### 3. Claude Code / Claude 系环境

- 方式一（技能目录）：把本仓库内容放进名为 `mcm-lit` 的文件夹，放入技能目录（如 `~/.claude/skills/mcm-lit/`）。
- 方式二（插件目录）：整个目录包含 `.claude-plugin/plugin.json`，可作为 Claude 插件目录加载。

---

## 首次使用与后续体验

- **首次使用**：技能会读取用户主目录下 `.mcm-lit/config.json`。若没有记录，会**询问你本机 `mcm-2027` 克隆仓库的路径**（例如你刚 clone 下来的文件夹位置）。你提供后它会校验 `index.md` 并把路径写入该配置文件**记住**，下次不再问（想换路径直接告诉它新路径即可）。
- **检索与展示**：按题型（连续/离散/大数据/运筹/环境/政策）或方法/关键词检索，选出最相关 **2~3 篇**，展示标题、年份、题型、核心方法、亮点、来源压缩包及包内路径，并给出每篇的可用点（模型结构、数据处理技巧、图表做法，注明来源）。依据不足的字段会如实标 `不确定` 或 `待人工确认`。
- **原文精读（需确认）**：如果本机已有论文文件，会在征得你确认后只精读摘要、假设、方法相关章节（单次最多 3 篇，只读相关章节）；如果论文只在网盘，会提示你按包内路径去网盘定点下载，**不会擅自下载大文件**。
- **长期记忆**：每次结论会连同出处（来源压缩包、包内路径、相对路径）写入长期记忆（平台记忆 + 本机 `.mcm-lit/memory.md` 兜底）；遇到同类问题会先调用历史记忆再核对 `index.md`。

## 目录结构与清单一致性

```text
mcm-lit/
├── SKILL.md                     # 核心规则（跨平台通用，无写死绝对路径）
├── kimi.plugin.json             # Kimi 平台清单（根 SKILL.md 原生回退加载）
├── .claude-plugin/plugin.json   # Claude / dsh 系平台清单
└── README.md                    # 本文件（单入口说明）
```

- `SKILL.md` frontmatter、`kimi.plugin.json`、`.claude-plugin/plugin.json` 三处的 `name`（`mcm-lit`）与 `description` 完全一致。
- 入口统一指向插件根目录的 **`SKILL.md`**：Kimi 清单不声明 `skills` 子目录而采用根 `SKILL.md` 原生入口；Claude 清单的 `skills` 指向插件根目录 `./`。
