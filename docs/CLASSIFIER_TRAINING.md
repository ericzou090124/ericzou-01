# 文档分类模型：数据、训练、验收与更新

本页记录 `document_classifier_v1` 的完整流程。它解决的是**文件类型**（kind），并附带一个只供核验的**领域**（domain）预测头。学科（subject）仍是规则判断，不在这版模型的训练范围内。

## 当前采用的方式

运行时不调用 Codex，也不依赖显卡、scikit-learn 或 numpy。训练阶段把字符 TF-IDF 向量和逻辑回归权重导出为一个 gzip JSON；`lib/document_classifier.py` 用 Python 标准库加载并推理，1626 条约需 1–2 秒。

分类顺序：

1. 模型分别预测 `kind` 和 `domain`。输入只来自群内文件夹与文件名，不伪造正文。
2. `kind` 最高概率达到 `0.50` 时采用模型结果，`engine=hybrid-model-v1`，`confidence` 是模型概率。
3. 低于阈值时保留收紧后的明确短语规则，`engine=rules-fallback`。模型与规则一致时保留模型概率；模型首选不同于规则时 `confidence=0`，提示该条仍需复核。
4. `domain` 目前准确率不足，不覆盖现有领域；模型预测保存在 `reason.model_domain_advisory` 供分析，配置为 `apply_domain=false`。

每个文件每个维度仍只有一个主值。模型替换类型时会移除旧类型标签，避免搜索里留下错误证据；条目数、id、下载状态及树计数由重分类门禁检查。

## 初始教学集

- `training/classification/v1/train.jsonl`：800 条由 Codex 教师编写的合成元数据，17 个通用文件类型均衡覆盖；教育学习约 20%，其余覆盖财经、法务、人事、采购、项目、产品、医疗、公共事务、生活文化等场景。训练/测试使用不同措辞模板。
- `real_kind_train.jsonl`：217 条来自真实目录的明确证据样例，由教师按文件夹和文件名判断；其中含第一轮模型暴露的难例，如“模拟电子技术 PPT”不能因为“模拟”归试卷。
- `real_kind_test.jsonl`：95 条真实目录样例，按整个 QQ 文件夹隔离，不参加训练。它不是随机样本，也不是人工金标准；只纳入名称证据明确的行，领域只包含 8 个常见类型。
- `test.jsonl`：200 条封存的独立措辞，不用于训练或阈值拟合。

构建命令：

```powershell
python tools/build_classification_seed.py
python tools/build_real_classification_review.py
```

这两个脚本会重建 `training/classification/v1`；真实样例脚本需要本机已有目录，其他电脑可只复现固定版本的发布模型，不需要重新标注。

## 训练与导出

训练依赖只在重建模型时需要：

```powershell
python -m pip install -r requirements-training.txt
python tools/train_document_classifier.py --update-config
```

算法为字符 1–3 gram 的 TF-IDF 加多类逻辑回归（`C=4`，类别平衡），kind 用 800 条合成加真实教师样例训练，domain 只用 800 条合成样例。固定时间戳与 gzip mtime，同一环境和数据重复训练应得到同一个 SHA256；`--update-config` 把新哈希与阈值写入 `config.json`。

产物：

- `models/document_classifier_v1.json.gz`：运行时模型；
- `reports/classification_v1/training_report.md`：训练留出结果和阈值扫描；
- `reports/classification_v1/evaluation.md`：导出模型纯标准库复算结果；
- `reports/classification_v1/catalog_predictions.jsonl`：真实目录逐条规则、模型候选、最终值和来源；
- `config.json → classification.document_classifier`：路径、SHA256、`kind_threshold`、领域不自动应用。

隐私边界：真实目录难例、整文件夹隔离验收、逐条预测和目录审计均可能包含群文件名，已由 `.gitignore` 排除，只留在本机。导出模型的特征字典也为每个字符 n-gram 保存 SHA256，而不是原始字符串；公开模型权重不包含可读的群文件名。合成种子可入库；其他电脑没有本机真实难例时仍可用 800 条合成种子重建公开基线，但哈希/指标可能与这台机器不同。

## 当前验收结果

以下为模型 v1 最终导出的结果，**不是所有真实流量的准确率承诺**：

| 验收集 | 任务 | 总体准确率 | 自动接受覆盖 | 接受项准确率 |
|---|---|---:|---:|---:|
| 200 条独立措辞 | 文件类型 kind | 91.0% | 51.5% | 99.0%（102/103） |
| 200 条独立措辞 | 领域 domain（仅建议） | 78.0% | 39.0% | 92.3%（72/78） |
| 95 条真实目录、整文件夹隔离 | 文件类型 kind | 92.6%（88/95） | 62.1%（59/95） | 100%（59/59） |

真实目录只读审计和重分类得到 **680 条**由模型接受、**946 条**显式规则回退；其中 181 条最终类型与收紧后的规则不同。典型改进：“大物实验讲义”→实验资料，“工热-习题2”→习题作业，“模拟电子技术PPT.zip”→课件资源，“工图习题册答案”→习题作业。销售报表与 CET 等模型低置信的样本继续采用明确规则。

领域头 78% 的原因包括“医学课程属于教育学习还是医疗健康”等标签边界本身重叠，所以不启用自动覆盖。后续应先单独明确领域口径、增加真实样例，不能因为导出成功就把建议值写入目录。

## 每次更新如何验收

```powershell
python tools/evaluate_document_classifier.py
python tools/test_document_classifier.py
python tools/reclassify.py --dry-run
python tools/reclassify.py
python tools/smoke_test.py
python tools/test_v3.py
```

`tools/test_document_classifier.py` 会检查模型哈希、独立集最低准确率、自动接受精度、典型错分回归、旧类型标签是否清除、单值目录完整性与三维度树计数。任何新数据或阈值修改都必须同时报告总体准确率、自动覆盖、接受项精度和分类型表现；不能用总体准确率掩盖业务类别退化。

阈值 `0.50` 是当前偏准确率的选择。降低阈值会提高自动覆盖率，也让更多边界争议进入自动结果；真实目录尚未人工逐条核对，不能仅根据合成集把阈值继续降低。遇到新领域、异常文件名或低置信预测，先进入待确认/难例池，再按错误类型补充教学样例，不把所有见到的名称直接灌进训练集。
