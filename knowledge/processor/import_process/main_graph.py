"""
    导入 流程 主图
    使用LangGraph构建文档导入工作流
"""
import json

from langgraph.graph.state import CompiledStateGraph, StateGraph

from knowledge.processor.import_process.nodes.bge_embedding import BgeEmbeddingChunksNode
from knowledge.processor.import_process.nodes.document_split import DocumentSplitNode
from knowledge.processor.import_process.nodes.entry import EntryNode
from knowledge.processor.import_process.nodes.item_name_recognition import ItemNameRecognitionNode
from knowledge.processor.import_process.nodes.md_img import MarkDownImageNode
from knowledge.processor.import_process.nodes.pdf_to_md import PdfToMdNode
from knowledge.processor.import_process.state import ImportGraphState, create_default_state
from knowledge.processor.import_process.nodes.import_milvus import ImportMilvusNode
from langgraph.graph import END

def load_file_route(state:ImportGraphState):
    """根据上传的文件走不同的路由"""
    if state["is_pdf_read_enabled"]:
        return "pdf_to_md_node"
    elif state["is_md_read_enabled"]:
        return "md_img_node"
    else:
        return "END"

    return
def create_import_graph() -> CompiledStateGraph:
    """创建导入流程图"""
    #1.定义状态 state.py
    nodes = {
        "entry_node": EntryNode(),
        "pdf_to_md_node": PdfToMdNode(),
        "md_img_node": MarkDownImageNode(),
        "document_split_node": DocumentSplitNode(),
        "item_name_rec_node": ItemNameRecognitionNode(),
        "bge_embedding_node": BgeEmbeddingChunksNode(),
        "import_milvus_node": ImportMilvusNode(),
    }
    #2.定义节点   看节点文件

    #3.创建 图实例
    import_graph = StateGraph(ImportGraphState)
    for key,node in nodes.items():
        import_graph.add_node(key,node)

    #添加边
    import_graph.set_entry_point("entry_node")
    import_graph.add_conditional_edges(
        "entry_node",
        load_file_route,
        {
            "pdf_to_md_node": "pdf_to_md_node",
            "md_img_node":"md_img_node",
            "END":END

        }
    )
    import_graph.add_edge("pdf_to_md_node","md_img_node")
    import_graph.add_edge("md_img_node", "document_split_node")
    import_graph.add_edge("document_split_node", "item_name_rec_node")
    import_graph.add_edge("item_name_rec_node", "bge_embedding_node")
    import_graph.add_edge("bge_embedding_node", "import_milvus_node")
    import_graph.add_edge("import_milvus_node", END)

    #编译节点
    compiled_graph=import_graph.compile()
    return  compiled_graph

kb_import_process_graph = create_import_graph()

def run_import_graph(inputState: ImportGraphState):
    #获取编译图对象

    #创建 图输入state
    init_state = create_default_state(**inputState)
    final_state = None
    for event in kb_import_process_graph.stream(init_state):
        for node_name,process_state in event.items():#每个节点执行任务后，都会封装成我们的事件对象，可以获取节点名称和节点
            #print(f"Node:{node_name},Process_state:{process_state}")
            print(f"运行节点：{node_name}")
            final_state = process_state



    return final_state

if __name__ == "__main__":
    input_state = {
        "import_file_path": r"D:\28735\doc\万用表RS-12的使用.pdf",#导入文件路径（原始输入）
        "file_dir":r"D:\28735\temp_dir" ,#解析后去到的路径
        "is_pdf_read_enabled":True
    }

    final_state = run_import_graph(input_state)

    print(json.dumps(final_state,indent=4,ensure_ascii=False))
    # 打印图
    kb_import_process_graph.get_graph().print_ascii()



