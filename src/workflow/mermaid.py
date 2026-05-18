from src.workflow.graph import (
    ErrorsExplainer,
    lua_graph,
    IntentClassification,
)


def main() -> str:
    return lua_graph.mermaid_code(
        title="FastLua Agents Graph",
        start_node=IntentClassification,
        highlighted_nodes=ErrorsExplainer,
    )


if __name__ == "__main__":
    print(main())
