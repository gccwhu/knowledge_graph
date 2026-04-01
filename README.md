# 图灵知识图谱构建项目

## 项目简介
本项目通过SPARQL查询Wikidata，获取Alan Turing（艾伦·图灵）的实体关系数据，构建结构化的知识图谱，并以JSON-LD格式保存。

## 数据源
- **Wikidata SPARQL端点**: https://query.wikidata.org/sparql
- **图灵实体ID**: Q7251

## 安装依赖

```bash
cd D:\code\py\knowledge_graph
pip install -r requirements.txt
```

或单独安装：
```bash
pip install SPARQLWrapper requests rdflib
```

## 项目结构

```
knowledge_graph/
├── requirements.txt        # 依赖列表
├── README.md              # 项目说明
├── sparql_queries.py      # SPARQL查询模板定义
├── fetch_turing_data.py   # Wikidata数据获取模块
├── data_converter.py      # 数据转换模块（三元组转JSON-LD）
├── save_data.py           # 数据保存模块
├── main.py                # 主程序入口
└── turing_knowledge_graph.json  # 生成的图灵知识图谱
```

## 使用方法

1. 确保已安装Python 3.8+
2. 安装依赖包
3. 运行主程序：

```bash
python main.py
```

## 输出说明

程序将生成 `turing_knowledge_graph.json` 文件，包含：
- 图灵实体的完整描述（姓名、出生日期、国籍等）
- 三元组数据（主体-谓词-客体）
- JSON-LD格式，便于知识图谱处理

## 数据类别

项目查询图灵的以下类别的信息：
- **基本信息**: 姓名、出生日期/地点、国籍、职业
- **学术成就**: 图灵机、图灵测试、计算理论、博士导师、毕业院校
- **历史事件**: 二战密码学工作、布莱切利园、盟军服役
- **个人经历**: 教育背景、家庭成员、性取向、化学阉割、去世
- **荣誉与纪念**: 勋章、荣誉学位、纪念设施

## 技术栈

- Python 3.8+
- SPARQLWrapper: 用于连接SPARQL端点
- rdflib: 用于RDF数据处理（可选）
- requests: HTTP请求库

## 注意事项

- Wikidata SPARQL端点有查询频率限制，建议添加延迟
- 网络连接正常时数据获取通常需要10-30秒
- 如果查询失败，请检查网络连接或稍后重试

## 参考资源

- [Wikidata SPARQL查询服务](https://query.wikidata.org/)
- [SPARQLWrapper文档](https://rdflib.github.io/sparqlwrapper/)
- [JSON-LD规范](https://www.w3.org/TR/json-ld/)
