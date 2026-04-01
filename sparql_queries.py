"""
SPARQL查询模板定义
针对Alan Turing (Q7251)设计的多维度查询
"""

# Wikidata SPARQL端点
WIKIDATA_SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

# Alan Turing的Wikidata ID
ALAN_TURING_QID = "Q7251"


def query_basic_info():
    """
    查询图灵的基本信息
    包括：姓名、出生日期、出生地点、国籍、职业、性别等
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      wd:{ALAN_TURING_QID} ?property ?value .
      FILTER(?property IN (wdt:P31, wdt:P21, wdt:P569, wdt:P19, wdt:P27, wdt:P106, wdt:P1477))
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_academic_achievements():
    """
    查询图灵的学术成就
    包括：图灵机、图灵测试、计算理论、博士导师、毕业院校、学术奖项等
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          FILTER(?property IN (wdt:P101, wdt:P1066, wdt:P69, wdt:P184, wdt:P166, wdt:P512, wdt:P1412))
        }}
      }}
      UNION
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          ?property rdfs:label ?propertyLabel .
          FILTER(LANG(?propertyLabel) = "en")
          FILTER(CONTAINS(LCASE(?propertyLabel), "turing") || CONTAINS(LCASE(?propertyLabel), "computation"))
        }}
      }}
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_historical_events():
    """
    查询与图灵相关的历史事件
    包括：二战、密码学工作、布莱切利园、军事服役等
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          FILTER(?property IN (wdt:P607, wdt:P1365, wdt:P138, wdt:P793, wdt:P618))
        }}
      }}
      UNION
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          ?property rdfs:label ?propertyLabel .
          FILTER(LANG(?propertyLabel) = "en")
          FILTER(CONTAINS(LCASE(?propertyLabel), "war") || CONTAINS(LCASE(?propertyLabel), "crypt") || CONTAINS(LCASE(?propertyLabel), "bletchley") || CONTAINS(LCASE(?propertyLabel), "military"))
        }}
      }}
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_personal_life():
    """
    查询图灵的个人生活
    包括：教育背景、家庭成员、性取向、化学阉割、去世情况等
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          FILTER(?property IN (wdt:P69, wdt:P22, wdt:P25, wdt:P26, wdt:P40, wdt:P571, wdt:P570, wdt:P1196, wdt:P140))
        }}
      }}
      UNION
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          ?property rdfs:label ?propertyLabel .
          FILTER(LANG(?propertyLabel) = "en")
          FILTER(CONTAINS(LCASE(?propertyLabel), "education") || CONTAINS(LCASE(?propertyLabel), "family") || CONTAINS(LCASE(?propertyLabel), "sexual") || CONTAINS(LCASE(?propertyLabel), "castration") || CONTAINS(LCASE(?propertyLabel), "death"))
        }}
      }}
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_honors():
    """
    查询图灵获得的荣誉与纪念
    包括：勋章、奖项、荣誉学位、纪念设施、以他命名的事物等
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          FILTER(?property IN (wdt:P166, wdt:P512, wdt:P1411, wdt:P138, wdt:P149))
        }}
      }}
      UNION
      {{
        SELECT ?property ?value WHERE {{
          wd:{ALAN_TURING_QID} ?property ?value .
          ?property rdfs:label ?propertyLabel .
          FILTER(LANG(?propertyLabel) = "en")
          FILTER(CONTAINS(LCASE(?propertyLabel), "honor") || CONTAINS(LCASE(?propertyLabel), "award") || CONTAINS(LCASE(?propertyLabel), "memorial") || CONTAINS(LCASE(?propertyLabel), "named after"))
        }}
      }}
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_all_direct_relations():
    """
    查询图灵的所有直接关系（不分类别，用于补充数据）
    获取所有以图灵为主语的三元组
    """
    return f"""
    SELECT ?property ?propertyLabel ?value ?valueLabel WHERE {{
      wd:{ALAN_TURING_QID} ?property ?value .
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?value rdfs:label ?valueLabel .
        FILTER(LANG(?valueLabel) = "en")
      }}
    }}
    ORDER BY ?property
    """


def query_reverse_relations():
    """
    查询以图灵为客体的关系
    例如：谁受到了图灵的影响、哪些概念以图灵命名等
    """
    return f"""
    SELECT ?subject ?subjectLabel ?property ?propertyLabel WHERE {{
      ?subject ?property wd:{ALAN_TURING_QID} .
      OPTIONAL {{
        ?property rdfs:label ?propertyLabel .
        FILTER(LANG(?propertyLabel) = "en")
      }}
      OPTIONAL {{
        ?subject rdfs:label ?subjectLabel .
        FILTER(LANG(?subjectLabel) = "en")
      }}
    }}
    ORDER BY ?property
    LIMIT 100
    """


def get_all_queries():
    """
    获取所有查询函数，按执行顺序返回
    """
    return [
        ("basic_info", query_basic_info()),
        ("academic_achievements", query_academic_achievements()),
        ("historical_events", query_historical_events()),
        ("personal_life", query_personal_life()),
        ("honors", query_honors()),
        ("all_relations", query_all_direct_relations()),
        ("reverse_relations", query_reverse_relations())
    ]
