# 🚀 TuringGraph Builder: 知识图谱构建

> **本项目旨在展示如何通过多阶段流水线（Pipeline），将混乱的 Wikipedia 文本转化为结构化的、支持语义查询的知识图谱（Knowledge Graph）。**

---

## 🏗️ 核心知识图谱构建流程

系统严格遵循知识图谱工程的标准流程，将处理链条分为以下四个核心环节：

### 1. 命名实体识别 (Named Entity Recognition, NER)
**解决问题：** 在海量文本中定位“谁”和“什么”。
* **技术实现**：集成 `spaCy` 的 `en_core_web_lg` 模型。
* **识别维度**：支持 18 种实体类型（包括 PERSON, ORG, GPE, DATE, WORK_OF_ART 等）。
* **工程细节**：由于文本过长（Wikipedia 全文），系统采用**句子对齐分块技术**，确保实体不会在单词中间被截断，并记录每个实体在原文中的偏移量（Offsets），为后续追溯提供证据。



### 2. 共指消解与代词对齐 (Coreference Resolution)
**解决问题：** 识别文中不同的词是否指向同一个实体（消除“他/她/它”的模糊性）。
* **技术实现**：使用基于 Transformer 的 `fastcoref` 库。
* **逻辑流程**：
    1.  **聚类识别**：识别出文中所有的提及簇（Clusters）。例如：`{"Alan Turing", "he", "the British mathematician", "him"}` 被聚类为同一实体。
    2.  **规范化映射**：将所有的指代（Mentions）统一映射到该聚类中最具代表性的名称（Canonical Name）。
    * *示例*："He was born in London" 转换为三元组时，主语会自动对齐为 "Alan Turing"。

### 3. 基于 LLM 的关系抽取 (Relation Extraction)
**解决问题：** 理解实体间的语义联系，提取三元组 $(S, P, O)$。
* **技术实现**：利用大型语言模型（LLM）的零样本（Zero-shot）推理能力。
* **提示词工程 (Prompt Engineering)**：
    * **限制谓词集**：强制模型优先映射到预定义的属性集（如 `bornIn`, `educatedAt`, `influencedBy`）。
    * **上下文增强**：将经过共指消解后的文本块喂给模型，极大降低了模型在提取“He/She”关系时的幻觉（Hallucination）。
* **置信度评分**：模型对每个抽取的三元组给出 $0.0-1.0$ 的评分，系统自动过滤低质量数据。



### 4. 实体消歧与知识融合 (Entity Resolution & Fusion)
**解决问题：** 合并不同来源的重复知识，确保图谱的唯一性。
* **去重策略**：
    * **字符串对齐**：通过基于 Levenshtein 距离的模糊匹配处理近义实体（如 "Turing" 与 "Alan Turing"）。
    * **外部融合**：支持将抽取的三元组与从 Wikidata 爬取的 `SPARQL` 结构化数据进行合并。
* **本体映射**：将自然语言谓词（如 "was born in"）自动映射为标准本体 ID（如 Wikidata 的 `P19`）。

---

## 📊 知识图谱的可视化攻关

针对知识图谱常见的“毛球效应”（中心节点连接过多导致无法查看），本项目实现了**交互式动态加载**：

1.  **动态节点缩放**：
    利用对数公式 $Size = 15 + 7 \cdot \ln(Degree + 1)$ 自动调整节点大小，既突出中心节点，又不至于遮盖邻居。
2.  **多级跳数过滤 (Hop Filtering)**：
    默认仅显示中心实体的 1 跳（直接）关系，用户可通过侧边栏滑块动态加载 2 跳、3 跳关系，保证浏览器渲染流畅。
3.  **物理引擎优化**：
    采用 `ForceAtlas2` 物理布局，增加中心节点的斥力（Gravitational Constant），强行散开密集的边线，使复杂关系网络清晰可见。

---

## 🚀 快速开始

### 安装依赖
```bash
pip install -r requirements.txt
python -m spacy download en_core_web_lg
```

### 运行流水线
```bash
# 自动执行从抓取到可视化的全部 8 个阶段
python main.py
```

### 产物查看
* **三元组数据**：`data/kg_triples/final_triples.json` (或 .csv)
* **交互式图谱**：`knowledge_graph.html`

---

## 🛠️ 技术栈
* **NLP 核心**：spaCy, fastcoref
* **推理引擎**：Mimo-V2-Pro (via OpenRouter API)
* **图处理**：Pandas, NetworkX
* **可视化**：Pyvis (vis.js), HTML5/CSS3
