import json
import pandas as pd
import math
from pathlib import Path
from typing import List, Dict, Set
from collections import defaultdict

from pyvis.network import Network
from kg_builder.utils.logger import get_logger

logger = get_logger(__name__)

# 实体类型 → 颜色映射 (暗色系配色)
_TYPE_COLORS = {
    'PERSON': '#E94560',  # 亮红
    'ORG': '#00D2FC',     # 天蓝
    'GPE': '#F8A5C2',     # 粉色
    'LOC': '#636E72',     # 灰色
    'EVENT': '#F9D835',   # 明黄
    'WORK': '#55E6C1',    # 青色
    'FAC': '#AC1AF5',     # 紫色
    'DATE': '#FEA47F',    # 橘色
    'UNKNOWN': '#95A5A6',
}

def _build_graph(triples: List[Dict]) -> Dict[str, Set[str]]:
    g = defaultdict(set)
    for t in triples:
        s, o = str(t.get('subject', '')), str(t.get('object', ''))
        if s and o:
            g[s].add(o)
            g[o].add(s)
    return dict(g)

def _bfs_neighbors(center: str, graph: Dict[str, Set[str]], max_hops: int) -> Set[str]:
    if center not in graph: return {center}
    visited, frontier = {center}, {center}
    for _ in range(max_hops):
        next_frontier = set()
        for node in frontier:
            for neighbor in graph.get(node, []):
                if neighbor not in visited:
                    next_frontier.add(neighbor)
                    visited.add(neighbor)
        frontier = next_frontier
        if not frontier: break
    return visited

def _infer_entity_type(entity_id: str) -> str:
    if entity_id.startswith('Q') or entity_id.startswith('wd:'): return 'WORK'
    if entity_id and (entity_id[0].isdigit() or entity_id.startswith('+')): return 'DATE'
    return 'PERSON'

def _inject_enhanced_ui(html_content, entity_id_map, entity_type_map, node_count, edge_count, max_hops, hop_datasets):
    entities_by_type = defaultdict(list)
    for name in entity_id_map:
        etype = entity_type_map.get(name, 'UNKNOWN')
        entities_by_type[etype].append(name)

    entity_list_html = ''
    for etype in sorted(entities_by_type.keys()):
        for name in sorted(entities_by_type.get(etype, [])):
            color = _TYPE_COLORS.get(etype, '#999')
            entity_list_html += f'''
            <div class="entity-item" data-name="{name}" data-type="{etype}" onclick="focusNode(this)">
                <div class="entity-dot" style="background:{color}"></div>
                <div class="entity-name" title="{name}">{name}</div>
            </div>'''

    legend_html = ''.join([f'<div class="legend-item"><div class="legend-dot" style="background:{_TYPE_COLORS.get(e, "#999")}"></div>{e}</div>' for e in entities_by_type.keys()])

    sidebar_html = f'''
    <div id="sidebar">
        <div id="sidebar-header"><h2>TURING GRAPH</h2><p>KG Discovery Engine</p></div>
        <div id="search-box"><input type="text" id="search-input" placeholder="搜索实体..." oninput="filterEntities(this.value)"></div>
        <div class="hop-slider"><label>关联深度：<span id="hop-label">1</span> 跳</label>
        <input type="range" id="hop-range" min="1" max="{max_hops}" value="1" oninput="applyHop(this.value)"></div>
        <div class="legend">{legend_html}</div>
        <div id="entity-list">{entity_list_html}</div>
        <div class="stats-bar"><span id="stat-nodes">{node_count}</span> 节点 | <span id="stat-edges">{edge_count}</span> 关系</div>
    </div>'''

    css = '''
    <style>
        body { display: flex; margin: 0; background: #1a1a2e; color: #eee; font-family: sans-serif; overflow: hidden; }
        #sidebar { width: 280px; background: rgba(22, 33, 62, 0.95); border-right: 1px solid #16213e; display: flex; flex-direction: column; height: 100vh; z-index: 10; }
        #sidebar-header { padding: 15px; border-bottom: 1px solid #0f3460; }
        #sidebar-header h2 { margin: 0; color: #e94560; font-size: 18px; }
        #search-box { padding: 10px; }
        #search-input { width: 100%; padding: 8px; border-radius: 4px; border: none; background: #16213e; color: #fff; }
        .hop-slider { padding: 10px; border-bottom: 1px solid #0f3460; font-size: 12px; }
        #entity-list { flex: 1; overflow-y: auto; padding: 5px; }
        .entity-item { display: flex; align-items: center; gap: 8px; padding: 6px; cursor: pointer; border-radius: 4px; transition: 0.2s; }
        .entity-item:hover { background: #0f3460; }
        .entity-dot { width: 8px; height: 8px; border-radius: 50%; }
        .entity-name { font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .legend { padding: 10px; display: flex; flex-wrap: wrap; gap: 5px; font-size: 9px; }
        .stats-bar { padding: 8px; font-size: 10px; background: #0f3460; text-align: center; }
        #graph-wrapper { flex: 1; height: 100vh; position: relative; }
    </style>'''

    js = f'''
    <script>
    var entityIdMap = {json.dumps(entity_id_map)};
    var hopDatasets = {json.dumps(hop_datasets)};
    
    function focusNode(el) {{
        var nid = entityIdMap[el.dataset.name];
        if(nid && window.network) {{ 
            window.network.focus(nid, {{scale: 1.2, animation: true}}); 
            window.network.selectNodes([nid]); 
        }}
    }}
    
    function applyHop(h) {{
        h = parseInt(h); 
        document.getElementById('hop-label').textContent = h;
        if(window.network && hopDatasets[h]) {{
            // 解决卡死关键：setData 时禁用稳定化，让节点“飞”到位置而不是在后台计算完再显示
            window.network.setData(hopDatasets[h]);
            window.network.setOptions({{ physics: {{ stabilization: {{ enabled: false }} }} }});
            
            document.getElementById('stat-nodes').textContent = hopDatasets[h].nodes.length;
            document.getElementById('stat-edges').textContent = hopDatasets[h].edges.length;
        }}
    }}
    
    function filterEntities(q) {{
        q = q.toLowerCase();
        document.querySelectorAll('.entity-item').forEach(el => {{ 
            el.style.display = el.dataset.name.toLowerCase().includes(q) ? '' : 'none'; 
        }});
    }}
    </script>'''

    html_content = html_content.replace('var network = new vis.Network(', 'window.network = new vis.Network(')
    return html_content.replace('</head>', css + '</head>').replace('<body>', '<body>' + sidebar_html + '<div id="graph-wrapper">').replace('</body>', '</div>' + js + '</body>')

class GraphVisualizer:
    def __init__(self, config=None):
        self.config = config

    def create_network(self, triples: List[Dict], output_path: str = "knowledge_graph.html"):
        node_degrees = defaultdict(int)
        for t in triples:
            node_degrees[str(t.get('subject', ''))] += 1
            node_degrees[str(t.get('object', ''))] += 1

        entity_id_map, entity_type_map, all_nodes_data, all_edges_data = {}, {}, [], []
        processed_nodes = set()

        for t in triples:
            for side in ('subject', 'object'):
                name = str(t.get(side, ''))
                if name and name not in processed_nodes:
                    etype = str(t.get(f'{side}_type', _infer_entity_type(name)))
                    size = 15 + (math.log(node_degrees[name] + 1) * 7)
                    all_nodes_data.append({
                        'id': name, 'label': name, 'size': size,
                        'color': _TYPE_COLORS.get(etype, '#95A5A6'),
                        'title': f"Entity: {name}<br>Type: {etype}",
                        'font': {'size': 12, 'color': '#ffffff'}
                    })
                    entity_id_map[name], entity_type_map[name] = name, etype
                    processed_nodes.add(name)

            all_edges_data.append({
                'from': str(t.get('subject')), 'to': str(t.get('object')),
                'label': str(t.get('predicate', '')),
                'color': {'color': '#444', 'opacity': 0.4}, 'arrows': 'to'
            })

        graph = _build_graph(triples)
        hop_datasets, max_hops = {}, 3
        center = "Alan Turing" if "Alan Turing" in graph else (triples[0]['subject'] if triples else "")

        for h in range(1, max_hops + 1):
            v = _bfs_neighbors(center, graph, h)
            hop_datasets[h] = {
                'nodes': [n for n in all_nodes_data if n['id'] in v],
                'edges': [e for e in all_edges_data if e['from'] in v and e['to'] in v]
            }

        net = Network(height="100vh", width="100%", bgcolor="#1a1a2e", font_color="#eee", directed=True)
        init_data = hop_datasets.get(1, {'nodes': all_nodes_data, 'edges': all_edges_data})
        
        for n in init_data['nodes']:
            d = n.copy(); nid = d.pop('id'); net.add_node(nid, **d)
        for e in init_data['edges']:
            d = e.copy(); u = d.pop('from'); v = d.pop('to'); net.add_edge(u, v, **d)

        # 修改优化：关闭默认稳定化加载进度条，或缩短稳定化时间
        net.set_options("""
        {
          "physics": {
            "forceAtlas2Based": {
              "gravitationalConstant": -150,
              "centralGravity": 0.005,
              "springLength": 250,
              "avoidOverlap": 1
            },
            "solver": "forceAtlas2Based",
            "stabilization": {
              "enabled": true,
              "iterations": 100,
              "updateInterval": 25,
              "onlyDynamicEdges": false,
              "fit": true
            }
          },
          "edges": {"smooth": {"type": "curvedCW"}},
          "interaction": {"hover": true, "navigationButtons": true}
        }
        """)

        final_html = _inject_enhanced_ui(net.generate_html(), entity_id_map, entity_type_map, len(all_nodes_data), len(all_edges_data), max_hops, hop_datasets)
        
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f: f.write(final_html)
        return True

    def create_visualizations(self, triples: List[Dict], base_output_name: str = "knowledge_graph") -> List[str]:
        path = f"{base_output_name}.html"
        return [path] if self.create_network(triples, output_path=path) else []

def visualize_triples(triples: List[Dict], output_path: str = "knowledge_graph.html") -> bool:
    return GraphVisualizer().create_network(triples, output_path=output_path)