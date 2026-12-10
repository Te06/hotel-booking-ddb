"""Interactive diagrams built from the core's actual graph structures."""
import textwrap
from html import escape

import plotly.graph_objects as go

SITE_COLORS = {1: "#C9DFF5", 2: "#C8E8D9", 3: "#FBE6BA"}
NAVY = "#173761"


def graph(nodes, edges, height, name):
    figure = go.Figure()
    for parent, child, label in edges:
        px, py, *_ = nodes[parent]
        cx, cy, *_ = nodes[child]
        figure.add_annotation(x=cx, y=cy, ax=px, ay=py, xref="x", yref="y",
                              axref="x", ayref="y", text="", showarrow=True,
                              arrowhead=2, standoff=28, startstandoff=28, arrowcolor="#59708B")
        if label:
            figure.add_annotation(x=(px + cx) / 2, y=(py + cy) / 2,
                                  text=escape(label), showarrow=False, bgcolor="white")
    figure.add_trace(go.Scatter(
        x=[node[0] for node in nodes.values()], y=[node[1] for node in nodes.values()],
        mode="markers", marker={"size": 54, "opacity": 0}, showlegend=False,
        text=[escape(node[2]).replace("\n", "<br>") for node in nodes.values()],
        hovertemplate="%{text}<extra></extra>",
    ))
    for x, y, text, site in nodes.values():
        wrapped = [part for line in text.splitlines() for part in textwrap.wrap(line, 30)]
        figure.add_annotation(x=x, y=y, text="<br>".join(escape(line) for line in wrapped[:4]),
                              showarrow=False, bgcolor=SITE_COLORS.get(site, "#EFF3F9"),
                              bordercolor=NAVY, borderpad=5, font={"size": 12, "color": NAVY})
    figure.update_layout(height=height, dragmode="pan", plot_bgcolor="white",
                         margin=dict(l=25, r=25, t=34, b=24),
                         xaxis=dict(visible=False, range=[min(n[0] for n in nodes.values()) - 0.65,
                                                          max(n[0] for n in nodes.values()) + 0.65]),
                         yaxis=dict(visible=False, range=[min(n[1] for n in nodes.values()) - 0.65,
                                                          max(n[1] for n in nodes.values()) + 0.65]),
                         meta=name)
    return figure


def tree_layout(tree):
    nodes, edges, details = {}, [], []
    leaf = 0

    def visit(node, path, depth):
        nonlocal leaf
        fields = {key: value for key, value in node.items() if key not in ("type", "children")}
        label = "\n".join([node["type"], *(f"{key}: {value}" for key, value in fields.items())])
        details.append({"Path": path, "Operation": node["type"], "Details": "; ".join(
            f"{key}: {value}" for key, value in fields.items()
        )})
        positions = []
        for index, child in enumerate(node.get("children", []), start=1):
            child_path = f"{path}.{index}"
            edges.append((path, child_path, str(index)))
            positions.append(visit(child, child_path, depth + 1))
        if positions:
            x = (positions[0] + positions[-1]) / 2
        else:
            x = leaf
            leaf += 1
        nodes[path] = (x, -depth, label, node.get("site_id"))
        return x

    visit(tree, "1", 0)
    return nodes, edges, details


def tree_figure(tree, name):
    nodes, edges, details = tree_layout(tree)
    height = min(950, max(430, (1 - min(n[1] for n in nodes.values())) * 112))
    return graph(nodes, edges, height, name), details
