from collections import defaultdict
import networkx as nx

def build_graph(tables):
    graph=nx.MultiGraph(); joins=nx.Graph(); lookup={t.table_id:i for i,t in enumerate(tables)}
    graph.add_nodes_from(range(len(tables))); joins.add_nodes_from(range(len(tables)))
    groups=defaultdict(list)
    for i,t in enumerate(tables):
        for fk in t.foreign_keys:
            if fk['table'] not in lookup:continue
            j=lookup[fk['table']]
            if not any(c.physical_column_name==fk['column'] for c in t.columns):continue
            if not any(c.physical_column_name==fk['reference_column'] and c.is_primary_key for c in tables[j].columns):continue
            graph.add_edge(i,j,kind='fk',weight=1.,confidence=fk.get('confidence',1));joins.add_edge(i,j,**fk)
        for tid in t.upstream_tables:
            if tid in lookup:graph.add_edge(i,lookup[tid],kind='lineage',weight=.6,confidence=.7)
        groups[t.table_family].append(i)
    # Sparse stars avoid quadratic edge growth for large same-family groups.
    for ids in groups.values():
        for j in ids[1:]:graph.add_edge(ids[0],j,kind='family',weight=.2,confidence=.3)
    return graph,joins

def expand(ids,intent,tables,join_graph,allowed,depth=1,limit=8):
    needed=set(intent.entity);out=list(ids);extra=[];allowed=set(allowed)
    if not needed or depth==0:return out,extra
    for seed in ids:
        for j,d in nx.single_source_shortest_path_length(join_graph,seed,cutoff=depth).items():
            if j in out or j not in allowed or len(extra)>=limit:continue
            if any(any(e in c.semantic_type for c in tables[j].columns) for e in needed):
                path=nx.shortest_path(join_graph,seed,j)
                if all(x in allowed for x in path):
                    for x in path:
                        if x not in out and len(extra)<limit:out.append(x);extra.append(x)
    return out,extra
