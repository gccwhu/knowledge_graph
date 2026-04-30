# Knowledge Graph Builder

通过 NLP 与 LLM 关系抽取，从 Wikipedia 文本构建 RDF 知识图谱，并与现有 Wikidata 三元组融合。

**主题：** Alan Turing 及相关人物（Church、Newman、Bletchley Park 等）

---

## 架构：8 阶段流水线

```
Phase 1: 爬取       → WikipediaCrawler         [data/raw_wikipedia/]
Phase 2: 预处理     → TextProcessor            [data/processed_text/]
Phase 3: NER        → NERProcessor (spaCy)     [data/nlp_processed/]
Phase 4: 共指消解   → EntityMerger (fastcoref)  [data/nlp_processed/]
Phase 5: 关系抽取   → RelationExtractor (LLM)   [data/extracted_triples/]
Phase 6: 融合       → KGMerger (SPARQL 合并)   [data/kg_triples/]
Phase 7: 去重       → TripleDeduplicator       [data/kg_triples/]
Phase 8: 可视化     → GraphVisualizer (pyvis)   [knowledge_graph.html]
```

每阶段将中间结果以 JSON 形式写入磁盘；若已存在则自动跳过（可恢复执行）。可用 `--refresh` 强制重新运行指定阶段。

---

## 数据流与格式

### Phase 1 — 爬取（WikipediaCrawler）

**工具：** `wikipedia` Python 包

**输入：** `config.py` 中 `WIKIPEDIA_PAGES` 列表（Wikipedia 词条标题）

**输出：** `data/raw_wikipedia/pages_metadata.json` + 每页单独 `.json` 文件

```json
{
  "title": "Alan Turing",
  "url": "https://en.wikipedia.org/wiki/Alan_Turing",
  "content": "全文内容...",
  "summary": "简短摘要...",
  "links": ["Alonzo Church", "Turing machine", ...],
  "references": [...],
  "categories": [...],
  "crawled_at": "2024-04-08 19:24:00"
}
```

### Phase 2 — 预处理（TextProcessor）

**方法：** 正则去除 Wiki 标记（`==`、`{{}}`、`<ref>`、`[[]]`、`'''`、HTML 标签）+ 按句子边界分块（重叠）

**输入：** `data/raw_wikipedia/pages_metadata.json`

**输出：** `data/processed_text/processed_documents.json`

```json
{
  "title": "Alan Turing",
  "url": "https://...",
  "total_chunks": 5,
  "total_chars": 15000,
  "chunks": [
    { "chunk_id": 0, "text": "Alan Turing was born in London..." },
    { "chunk_id": 1, "text": "He studied at King's College, Cambridge..." }
  ]
}
```

### Phase 3 — NER（NERProcessor）

**工具：** spaCy `en_core_web_lg`（需单独下载）

**输入：** `data/processed_text/processed_documents.json`

**输出：** `data/nlp_processed/all_ner_results.json`

每个文本块输出：

```json
{
  "doc_title": "Alan Turing",
  "chunk_id": 0,
  "original_text": "...",
  "sentences": [{"text": "...", "start_char": 0, "end_char": 50}],
  "entities": [
    {"text": "Alan Turing", "label": "PERSON", "start": 0, "end": 11, "kb_id": null},
    {"text": "London", "label": "GPE", "start": 30, "end": 36, "kb_id": null}
  ],
  "tokens": [{"text": "Alan", "lemma": "Alan", "pos": "PROPN", ...}]
}
```

**实体标签：** PERSON、ORG、GPE、LOC、FAC、DATE、EVENT、WORK 等。

### Phase 4 — 共指消解（EntityMerger）

**工具：** fastcoref + spaCy

**方法：** 将分块文本拼回全文 → 运行共指聚类 → 将重叠的 NER 实体映射到规范指称（最长指称词为规范名）

**输入：** `data/nlp_processed/all_ner_results.json`

**输出：** `data/nlp_processed/all_merged_entities.json`

```json
{
  "title": "Alan Turing",
  "entities": [
    {
      "id": "ent_a1b2c3",
      "name": "Alan Turing",
      "mentions": [
        { "text": "Alan Turing", "start": 0, "end": 11 },
        { "text": "he", "start": 100, "end": 102 }
      ],
      "type": "PERSON",
      "source_doc": "Alan Turing",
      "cluster_size": 2
    }
  ],
  "coref_clusters": 12,
  "total_mentions": 30,
  "unique_entities": 18
}
```

### Phase 5 — 关系抽取（RelationExtractor）

**工具：** LLM（通过 OpenRouter 兼容 API 调用，`openai` 包），默认模型 `MiniMax-M2.7`

**方法：** 系统提示词指导 LLM 从文本块中抽取 `(subject, predicate, object)` 三元组；谓词通过 `config.py` 中 `PREDICATE_MAPPING` 映射为 Wikidata P-ID；出错自动重试（最多 3 次）。

**输入：** `data/processed_text/processed_documents.json`（分块文本）

**输出：** `data/extracted_triples/all_llm_triples.json`

```json
{
  "subject": "Alan Turing",
  "predicate": "bornOn",
  "predicate_mapped": "P569",
  "object": "1912-06-23",
  "subject_type": "PERSON",
  "object_type": "DATE",
  "confidence": 0.95,
  "source_doc": "Alan Turing",
  "source_chunk": 0
}
```

### Phase 6 — 融合（KGMerger）

**合并数据源：**

1. **LLM 三元组** — 来自 Phase 5，来源标记 `source='llm'`，置信度由 LLM 返回
2. **SPARQL 三元组** — 来自 `turing_triples.csv`（Wikidata CSV），来源标记 `source='sparql'`，置信度固定为 `1.0`

**谓词映射：** 两数据源均通过 `PREDICATE_MAPPING` 将自然语言谓词对齐到 Wikidata P-ID（如 `bornOn → P569`）

**输入：** `data/extracted_triples/all_llm_triples.json` + `turing_triples.csv`

**输出：** `data/kg_triples/merged_triples.json`

### Phase 7 — 去重（TripleDeduplicator）

**方法：** 对 subject / predicate / object 做文本规范化（小写、去首尾空格、合并空白、去除末尾标点）后去重，保留首次出现的三元组。

**输入：** `data/kg_triples/merged_triples.json`

**输出：** `data/kg_triples/final_triples.json`

### Phase 8 — 可视化（GraphVisualizer）

**工具：** pyvis（生成交互式 HTML）

**功能：**

- 节点大小按度数对数缩放
- 按实体类型着色（PERSON=红、ORG=蓝、GPE=粉、LOC=灰 等）
- 基于 BFS 的跳数过滤（1–3 跳，以"Alan Turing"为中心）
- 暗色主题侧边栏：搜索、跳数滑块、实体列表、图例、统计

**输出：** `knowledge_graph.html`

---

## 输出文件

| 文件                          | 格式    | 说明                                                               |
| ----------------------------- | ------- | ------------------------------------------------------------------ |
| `knowledge_graph.jsonld`      | JSON-LD | 完整 KG，含 RDF/RDFS/Wikidata 命名空间                             |
| `knowledge_graph_triples.csv` | CSV     | 三元组表格：subject、predicate、object、source、confidence 等 8 列 |
| `knowledge_graph.html`        | HTML    | pyvis 交互式可视化                                                 |
| `knowledge_graph_report.txt`  | 文本    | 可读统计报告                                                       |

**JSON-LD 结构：**

```json
{
  "@context": {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "wd": "http://www.wikidata.org/entity/",
    "wdt": "http://www.wikidata.org/prop/direct/"
  },
  "@graph": [
    { "@id": "Alan Turing", "@type": "kg:Entity", "rdfs:label": "Alan Turing" },
    {
      "@id": "Alan Turing",
      "wdt:P569": "1912-06-23",
      "rdfs:label": "Alan Turing"
    }
  ]
}
```

**CSV 列：** `subject, predicate, object, subject_label, object_label, raw_predicate, source, confidence`

---

## 配置参数

所有配置集中在 `config.py`：

| 参数                | 默认值                        | 说明                                            |
| ------------------- | ----------------------------- | ----------------------------------------------- |
| `api_key`           | —                             | OpenRouter API 密钥                             |
| `LLM_MODEL`         | `MiniMax-M2.7`                | 关系抽取用 LLM 模型                             |
| `request_uRL`       | `https://api.minimax.chat/v1` | OpenRouter API 地址                             |
| `WIKIPEDIA_PAGES`   | Alan Turing 等 8 个词条       | 需爬取的 Wikipedia 词条列表                     |
| `CHUNK_SIZE`        | 3000                          | LLM 单次处理的最大字符数                        |
| `CHUNK_OVERLAP`     | 200                           | 块间重叠字符数                                  |
| `CRAWL_DELAY`       | 5.0 秒                        | 两次 Wikipedia 请求间隔（礼貌爬取）             |
| `PREDICATE_MAPPING` | 35+ 条映射                    | 自然语言谓词 → Wikidata P-ID                    |
| `SPARQL_DATA_FILE`  | `turing_triples.csv`          | Wikidata 三元组 CSV（设为 `None` 跳过融合阶段） |

---

## 运行方式

```bash
# 安装依赖
pip install -r requirements.txt
python -m spacy download en_core_web_lg

# 恢复执行（跳过已有 artifact 的阶段）
python main.py

# 从头完整重跑
python main.py --refresh

# 仅重跑指定阶段（避免重复消耗 LLM 调用）
python main.py --refresh relation

# 预演模式 — 仅显示将执行的阶段，不实际运行
python main.py --dry-run
```

**快速测试：** 将 `config.py` 中 `WIKIPEDIA_PAGES` 减少到 1 个词条。

---

## 关键依赖

| 工具                   | 用途                            |
| ---------------------- | ------------------------------- |
| spaCy `en_core_web_lg` | NER 与分词（需单独下载）        |
| fastcoref              | 共指消解                        |
| `openai` 包            | OpenRouter 兼容 LLM 客户端      |
| SPARQLWrapper + rdflib | Wikidata SPARQL 查询与 RDF 处理 |
| pyvis                  | 交互式 HTML 图谱可视化          |
| `wikipedia` 包         | Wikipedia API 客户端            |
