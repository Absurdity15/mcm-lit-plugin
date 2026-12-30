# 建模与模型训练工作流细则（供 SKILL.md 引用）

本细则供 agent 在用户要求“建模 / 模型训练 / 预测 / 优化求解 / 仿真”时使用。核心原则：**数据先定位、先小样本检查再建模、指标必须来自真实运行并写入 `results/metrics.json`、不擅自安装大库或下载网盘大文件。**

## 0. 定位脚本路径（跨平台）

设 `SKILL_DIR` 为本插件根目录（即 `SKILL.md` 所在目录），检索脚本为：
`<SKILL_DIR>/scripts/mcm_store.py`（下文简写为 `SCRIPT`）。
- 在 Kimi Work 中：从 Skill 工具返回的 `<skill-loaded ... dir="...">` 属性或已安装技能路径直接得到 `SKILL_DIR`。
- 在 dsh / Claude 中：`SKILL_DIR` 就是包含 `SKILL.md` 的那个 `mcm-lit` 文件夹路径。
- 用本机可用的 Python 解释器调用（Windows 通常 `python`，macOS/Linux 通常 `python3`；先确认哪个可用）。所有命令用 JSON 输出，读取 JSON 字段判断成功与下一步动作，不要解析自然语言文本。

## 1. 项目初始化与状态持久化

在用户指定的建模工作目录（不要写死到某个固定盘符；默认放在用户当前项目工作区的子目录，先征得同意或用当前目录下新子目录）运行：

```
python <SCRIPT> init-project --project-dir <PROJECT_DIR> --topic "<题目简述>" --problem "<A/B/C/D/E/F或留空>"
```

初始化后生成：
- `project_state.json`：记录选题、假设 `assumptions`、数据源 `data_sources`、参考论文 `literature`、模型清单 `models`、AI 使用记录 `ai_usage_log`。
- `results/metrics.json`：初始 `{"models": {}, "datasets": {}, "notes": []}`。
- `paper/citations.json`：初始 `{"references": [], "ai_usage": []}`。
- 目录：`data/`（本项目清洗/抽取后的数据副本）、`code/`（训练与绘图脚本）、`results/`、`figures/`、`paper/`。

每完成一个阶段，把关键决策（选用的数据文件路径与来源出处、假设条件、变量定义、训练随机种子 seed）更新进 `project_state.json`，保证多轮对话或中断恢复后状态一致。

## 2. 查论文与查数据（先查后用）

1. **查方法参考**：`python <SCRIPT> search-papers "<模型/主题关键词>" --type "<题型或留空>" --limit 3`
   - 默认返回前 3 篇（含标题、年份、题型、方法、亮点、来源压缩包、包内路径、`local_exists`）。
   - 若 `local_exists` 为 `true` 且**用户已明确确认精读原文**，才允许按摘要/假设/方法相关章节读原文（精读论文仍受单次最多 3 篇、只读相关章节限制）；否则只根据索引设计模型结构并标注依据来自索引。
2. **查数据表**：`python <SCRIPT> search-data "<指标/主题词，如 各省 GDP、碳排放、人口出生率>" --limit 8`
   - 默认优先返回已经落在本地 `papers/` 的 CSV/XLSX（`on_local_disk: true`），并附带目录中已有的 `columns_preview`（列名预览）。
   - 若结果少或需要特定年份年鉴 `.xls`，加 `--all-sources` 同时检索原始压缩包内未落地的 `.xls/.dta/.sav`（`on_local_disk: false`，给出 `source_archive`、`inner_path` 和 `pan_url`/`pan_code`）。
   - 想找数据口径说明/年鉴指标解释时，运行 `python <SCRIPT> search-notes "<关键词>" --limit 5` 查 `notes/` 摘要索引（注意 `notes/` 原文本体在维护者本机才有，队友 clone 后本机可能无 notes 原件）。

## 3. 数据落盘与预检（inspect-data）

对准备用的每一个数据文件，先运行 `inspect-data`（只读、流式抽样，不修改原文件）：

```
python <SCRIPT> inspect-data "<数据文件路径>" --max-rows 3000
```

关注返回字段：
- `header_row_index_zero_based`：中文年鉴表常第 0 行是合并大标题、第 1 行才是列名；训练脚本读取时应跳过表头标题行（如 pandas `pd.read_csv(..., skiprows=header_row_index)` 并按实际列名 `usecols`/重命名），不要把标题行当数据。
- `columns`：每列 `kind`（numeric/text）、`missing_rate`、`min/max/mean` 或样例值。检查单位（万元/亿元、千克/吨、% 或小数）与量纲一致性。
- 多表合并：确认连接键（年份列 `year`、省份/城市代码或名称、国家代码），省级名称可能有空格或后缀差异（如“北京市”与“北京”），连接前先统一名称映射并报告连接成功率；不要把不同口径数据直接相加。

若数据不在本机：
- **本地有原始压缩包**（`config.json` 中已配置 `source_root` 且压缩包存在）：先告知用户将抽取哪个包的哪个成员、大小多少、放到哪个目录，**获得明确同意后**执行：
  `python <SCRIPT> extract-one --archive "<来源压缩包相对路径或绝对路径>" --inner "<包内路径>" --out-dir "<PROJECT_DIR>/data" --max-mb 200 --confirm`
  （不加 `--confirm` 脚本会拒绝执行；单次超过 `--max-mb` 也会拒绝。）
- **本地无压缩包（只有网盘）**：**不要自动下载**。向用户给出 `pan_url`（提取码 `pan_code`）、`source_archive` 和 `inner_path`，请用户只下载该单个文件或最小必需分卷，放到 `<PROJECT_DIR>/data/` 后告知路径再继续。
- **`.xls` 读取报缺少 xlrd/pandas**：不擅自 `pip install`。优先换用本地 CSV/XLSX 表，或请用户用 Excel/WPS 把该 `.xls` 另存为 `.xlsx`/`.csv` 后放入 `data/`（有权限确认且已装 LibreOffice 时才可命令行转换）。

## 4. 环境自检（不擅自装大库）

建模前运行只读检测并报告可用库：

```python
import importlib.util, shutil
libs = ['numpy', 'pandas', 'scipy', 'sklearn', 'statsmodels', 'matplotlib', 'openpyxl', 'pypdf', 'xlrd', 'xgboost', 'torch']
print({m: importlib.util.find_spec(m) is not None for m in libs})
for exe in ['xelatex', 'pdflatex', 'latexmk']:
    print(exe, shutil.which(exe))
```

- 缺失 `xgboost/lightgbm/torch` 时**不要自行 pip install**，改用已装的 sklearn 梯度提升/线性/核方法/自回归模型或纯 numpy/scipy 实现。
- 若连 `numpy/pandas/scipy/sklearn` 都没装：用 Python 标准库（`math/statistics/random` 线性最小二乘闭式解、移动平均/线性趋势基线）做演示级模型并明确告知用户规模与限制；正式比赛用环境建议用户自行安装科学计算环境（可参考资料库《赛前装机清单.md》）。

## 5. 训练与验证规范（可连续自动跑完多轮）

1. **数据清洗与划分**：记录清洗规则（缺失插补方法、异常值处理、是否标准化——标准化只在训练集 fit 再 transform 验证集，防数据泄漏）。时间序列必须按时间先后切分（滚动/前向验证），禁止随机打乱未来预测过去。
2. **基线 + 改进模型**：至少 2 个模型对比（如 ARIMA/线性趋势基线 vs 随机森林/梯度提升/灰色 GM(1,1)；评价模型本身可用机理模型 vs 半经验模型）。
3. **指标与落盘**：每个模型跑完立即调用：
   `python <SCRIPT> record-metric --project-dir <PROJECT_DIR> --model "<模型ID>" --metrics '{"rmse": ..., "mae": ..., "r2": ...}'`
   指标名统一小写下划线（`rmse, mae, mape, r2, accuracy, f1` 等，误差类越小越好要注明）。
4. **灵敏度与稳健性**：至少做 1 组参数扰动/权重扰动/数据扰动（±5%~±20% 扰动 3~5 次取区间）并记录到 `results/metrics.json` 的对应模型字段下（如 `"sensitivity": {"param_alpha": [0.9,1.0,1.1], "rmse": [...]}`），可用 `record-metric` 合并或写小脚本合并 JSON。
5. **图表输出**：matplotlib 出图存 `<PROJECT_DIR>/figures/`（PNG，dpi=300，同时可存 PDF 矢量版），图内坐标轴与图例清晰、避免中文乱码（检测系统字体如 SimHei/Microsoft YaHei/Noto Sans CJK，找不到时图内标签用英文并在正文图题写中文）。图表文件命名用 ASCII 下划线（如 `fig1_pred_vs_true.png`、`fig2_sensitivity.png`），方便 LaTeX/Word 引用。保存至少：预测值 vs 真实值/基准对比图 1 张、残差或误差图、灵敏度/稳健性图各 1 张。
6. **复现**：随机种子固定（如 `seed=42`）写入 `project_state.json`；训练代码保存在 `<PROJECT_DIR>/code/` 且能用同一命令重复运行得到相同指标。

## 6. 训练完成后的交接

向用户汇总：选用的数据表（文件名 + 出处/本地路径）、模型列表与真实指标表（从 `results/metrics.json` 读取，不要凭记忆写数）、生成的图表文件路径、灵敏度结论一句话、局限与失败模型如实说明，并询问是否进入“按模板生成论文草稿”阶段。
