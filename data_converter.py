"""
数据转换模块
将三元组数据转换为JSON-LD格式
"""

import json
from collections import defaultdict


def create_jsonld_context():
    """
    创建JSON-LD上下文定义

    Returns:
        dict: JSON-LD上下文
    """
    return {
        "@vocab": "http://www.wikidata.org/entity/",
        "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "wd": "http://www.wikidata.org/entity/",
        "wdt": "http://www.wikidata.org/prop/direct/",
        "property": {
            "@type": "@id"
        },
        "value": {
            "@type": "@id"
        },
        "subject": {
            "@type": "@id"
        },
        "object": {
            "@type": "@id"
        }
    }


def convert_to_jsonld(raw_data):
    """
    将原始三元组数据转换为JSON-LD格式

    Args:
        raw_data: fetch_turing_data返回的原始数据字典

    Returns:
        dict: JSON-LD格式的知识图谱
    """
    triples = raw_data["triples"]
    subject = raw_data["subject"]
    subject_label = raw_data["subjectLabel"]

    # 1. 创建主体节点（图灵实体）
    subject_node = {
        "@id": subject,
        "@type": "wd:Q5",  # 人类
        "rdfs:label": subject_label,
        "name": subject_label,
        "description": "Alan Turing - British mathematician, computer scientist, and cryptanalyst"
    }

    # 2. 从三元组中提取唯一的属性和类别
    properties_seen = set()
    categories_data = defaultdict(list)

    for triple in triples:
        prop = triple["predicate"]
        prop_label = triple["predicateLabel"]
        value = triple["object"]
        value_label = triple["objectLabel"]
        category = triple["category"]

        properties_seen.add(prop)

        # 按类别分组
        categories_data[category].append({
            "property": prop,
            "propertyLabel": prop_label or prop,
            "value": value,
            "valueLabel": value_label or value
        })

    # 3. 构建图（@graph）
    graph = [subject_node]

    # 3.1 添加按类别组织的边节点
    for category, edges in categories_data.items():
        category_node = {
            "@id": f"#{category}",
            "@type": "Collection",
            "rdfs:label": format_category_label(category),
            "description": f"Triples in category: {category}",
            "member": []
        }

        for edge in edges:
            edge_node = {
                "@id": f"#{category}_{len(category_node['member'])}",
                "subject": subject,
                "property": edge["property"],
                "propertyLabel": edge["propertyLabel"],
                "object": edge["value"],
                "objectLabel": edge["valueLabel"]
            }
            category_node["member"].append(edge_node)
            graph.append(edge_node)

        graph.append(category_node)

    # 4. 构建JSON-LD文档
    jsonld_doc = {
        "@context": create_jsonld_context(),
        "@graph": graph,
        "@metadata": {
            "subject": subject,
            "subjectLabel": subject_label,
            "totalTriples": len(triples),
            "uniqueProperties": len(properties_seen),
            "categories": list(categories_data.keys()),
            "categoryStats": {k: len(v) for k, v in categories_data.items()},
            "generated": "2025"  # 可替换为实际生成时间
        }
    }

    return jsonld_doc


def convert_to_simple_json(raw_data):
    """
    将原始三元组数据转换为简化的JSON格式（非JSON-LD）

    Args:
        raw_data: fetch_turing_data返回的原始数据字典

    Returns:
        dict: 简化的JSON格式
    """
    triples = raw_data["triples"]
    subject = raw_data["subject"]
    subject_label = raw_data["subjectLabel"]

    # 按属性分组
    properties_dict = defaultdict(list)

    for triple in triples:
        prop = triple["predicate"]
        prop_label = triple["predicateLabel"] or prop
        value = triple["object"]
        value_label = triple["objectLabel"] or value
        category = triple["category"]

        properties_dict[prop].append({
            "property": prop,
            "propertyLabel": prop_label,
            "value": value,
            "valueLabel": value_label,
            "category": category
        })

    return {
        "metadata": {
            "subject": subject,
            "subjectLabel": subject_label,
            "totalTriples": len(triples),
            "uniqueProperties": len(properties_dict),
            "categories": list(set(t["category"] for t in triples)),
            "categoryStats": raw_data["category_stats"]
        },
        "properties": dict(properties_dict)
    }


def format_category_label(category):
    """
    格式化类别标签，使其更易读

    Args:
        category: 类别名称字符串（如 'basic_info'）

    Returns:
        str: 格式化的标签
    """
    # 蛇形命名转标题格式
    words = category.split("_")
    return " ".join(word.capitalize() for word in words)


def extract_unique_entities(triples):
    """
    从三元组中提取唯一的实体

    Args:
        triples: 三元组列表

    Returns:
        dict: {entity_qid: entity_label} 字典
    """
    entities = {}

    for triple in triples:
        # 提取属性（P开头的是Wikidata属性）
        prop = triple["predicate"]
        if prop and prop.startswith("P"):
            entities[prop] = triple["predicateLabel"] or prop

        # 提取值实体（Q开头的是Wikidata实体）
        value = triple["object"]
        if value:
            # 提取QID（从URI中提取）
            if "/entity/" in value:
                qid = value.split("/entity/")[-1]
                if qid.startswith("Q"):
                    entities[qid] = triple["objectLabel"] or qid
            elif value.startswith("Q"):
                entities[value] = triple["objectLabel"] or value

    return entities


if __name__ == "__main__":
    # 测试转换功能
    from fetch_turing_data import fetch_all_turing_data

    print("测试数据转换:")
    raw_data = fetch_all_turing_data()
    print(f"获取到 {raw_data['total_triples']} 个三元组")

    jsonld = convert_to_jsonld(raw_data)
    print(f"\nJSON-LD图包含 {len(jsonld['@graph'])} 个节点")
    print(f"元数据: {jsonld['@metadata']}")

    simple_json = convert_to_simple_json(raw_data)
    print(f"\n简化JSON包含 {simple_json['metadata']['uniqueProperties']} 个唯一属性")

    entities = extract_unique_entities(raw_data["triples"])
    print(f"\n提取到 {len(entities)} 个唯一实体（包括属性和对象实体）")
